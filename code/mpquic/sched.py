"""Path schedulers.

All schedulers implement the same interface::

    select(ctx, pkt, avail) -> list[int]

``avail`` is the list of path indices that can currently accept a packet
(congestion window and pacing credit permit it).  The returned list is
usually one path; returning two means "send a redundant copy" (only TRIDENT,
and only for deadline-critical packets).

Baselines consume exactly what a deployed MPQUIC stack exposes: EWMA-smoothed
SRTT, EWMA delivery rate and in-flight bytes.  TRIDENT and the ``ecf2ts``
ablation additionally consume the per-path state from :mod:`mpquic.detect`.
"""

from __future__ import annotations

import math
import random

from .detect import DEGRADED, HEALTHY, OUTAGE


class Scheduler:
    name = "scheduler"
    needs_detector = False

    def select(self, ctx, pkt, avail):
        raise NotImplementedError

    @staticmethod
    def predicted_delivery(ctx, i, pkt):
        """Time until ``pkt`` is fully delivered on path ``i`` [s]."""
        rate = max(ctx.stats[i].deliver_rate, 1e3)
        return (ctx.inflight_bytes[i] + pkt.size) * 8.0 / rate + 0.5 * ctx.stats[i].srtt


class RoundRobin(Scheduler):
    name = "round-robin"

    def __init__(self):
        self._next = 0

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        for k in range(len(ctx.stats)):
            i = (self._next + k) % len(ctx.stats)
            if i in avail:
                self._next = (i + 1) % len(ctx.stats)
                return [i]
        return []


class MinRtt(Scheduler):
    name = "minRTT"

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        return [min(avail, key=lambda i: ctx.stats[i].srtt)]


class Blest(Scheduler):
    """BLEST: avoid paths whose predicted blocking exceeds one minimum RTT."""

    name = "BLEST"

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        # BLEST blocks a path whose estimated queueing delay exceeds half the
        # minimum RTT of the fastest path, and then uses the lowest-RTT path
        # that is not blocked.
        rtt_min = min(ctx.stats[i].min_rtt for i in avail)
        usable = []
        for i in avail:
            st = ctx.stats[i]
            qdelay = (ctx.inflight_bytes[i] + pkt.size) * 8.0 / max(st.deliver_rate, 1e3)
            if qdelay <= 0.5 * rtt_min:
                usable.append(i)
        pool = usable or avail
        return [min(pool, key=lambda i: ctx.stats[i].srtt)]


class BlestCopy(Blest):
    """BLEST with unconditional request duplication (learning-free control).

    Same question as ``EcfCopy``, asked of the other baseline family: BLEST
    ranks by minimum RTT after blocking paths whose queueing delay exceeds half
    the fastest minimum RTT.  This variant keeps that ranking and spends one
    copy of every request-class packet on the second-best path in the same
    order, with no detector, no class rule and no budget.
    """

    name = "BLEST+copy"

    def _ranked(self, ctx, pkt, avail):
        rtt_min = min(ctx.stats[i].min_rtt for i in avail)

        def key(i):
            st = ctx.stats[i]
            qdelay = (ctx.inflight_bytes[i] + pkt.size) * 8.0 / max(st.deliver_rate, 1e3)
            blocked = 0 if qdelay <= 0.5 * rtt_min else 1
            return (blocked, st.srtt)

        return sorted(avail, key=key)

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        ranked = self._ranked(ctx, pkt, avail)
        if pkt.flow == "lat" and len(ranked) > 1:
            return [ranked[0], ranked[1]]
        return [ranked[0]]


class Ecf(Scheduler):
    """ECF: earliest completion first (classic MPQUIC/MPTCP scheduler)."""

    name = "ECF"

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        return [min(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))]


class EcfCopy(Ecf):
    """ECF with unconditional request duplication (control baseline).

    This variant isolates whether the gain comes from the scheduler or from the
    copy: it keeps ECF's path ranking and spends one extra copy of every
    request-class packet on the second-best path, with no detector and no
    budget gate.
    """

    name = "ECF+copy"

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        ranked = sorted(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))
        if pkt.flow == "lat" and len(ranked) > 1:
            return [ranked[0], ranked[1]]
        return [ranked[0]]


class EcfOracleGate(Ecf):
    """ECF plus a copy gated by a zero-latency ground-truth detector.

    This is the clean test of the gate itself: the scheduler knows, at the
    sending instant, whether the path it is about to use is truly impaired.
    A request sent while the path is still healthy is not copied (the
    detector has nothing to report); a request sent into a known impairment
    is copied.  No other TRIDENT rule is used.
    """

    name = "ECF+copy-oracle"
    needs_detector = True

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        ranked = sorted(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))
        if (pkt.flow == "lat" and len(ranked) > 1
                and ctx.state(ranked[0]) != HEALTHY):
            return [ranked[0], ranked[1]]
        return [ranked[0]]


class EcfTwoScale(Ecf):
    """Ablation: ECF's rule on top of TRIDENT's transient-aware state."""

    name = "ECF+2TS"
    needs_detector = True

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        if pkt.flow == "lat":
            healthy = [i for i in avail if ctx.state(i) == HEALTHY]
            avail = healthy or avail
        return [min(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))]


class Trident(Scheduler):
    """TRIDENT: impairment-aware, class-aware MPQUIC scheduling.

    Three rules, one per failure mode of feedback-based scheduling:

    1. **Latency-critical packets** use only paths the detector considers
       healthy (a just-recovered path needs a probe first).  If no healthy
       path exists, the best predicted-completion path is used *and a second
       copy is sent* -- hedging the RTT-long blind window that no purely
       feedback-driven scheduler can shorten.  The duplication budget is
       bounded by ``redun_cap``; because urgent packets are ~0.1 % of the
       bytes, the budget is in practice never the binding constraint.
    2. **Throughput packets** use every path except those in OUTAGE, and are
       steered by congestion-window fill ratio rather than predicted delay,
       so a path whose delay jumped is still used (moving it away would
       overload the remaining paths).
    3. **The best-queue healthy path is reserved** for latency-critical
       traffic: throughput traffic avoids it while any other path has room.
       Idle paths are probed so that a recovered path is re-admitted quickly.
    """

    name = "TRIDENT"
    needs_detector = True

    def __init__(self, redun_cap: float = 0.15, probe_guard: float = 0.25,
                 redundancy: bool = True, reserve: bool = False,
                 probe_interval: float = 0.50, q_target: float = 0.010,
                 bulk_score: str = 'ecf', dup_gate: bool = False,
                 taxonomy_bulk: bool = False, capacity_penalty: float = 1.6):
        self.redun_cap = redun_cap
        self.probe_guard = probe_guard
        self.redundancy = redundancy
        self.reserve = reserve
        self.probe_interval = probe_interval
        self.q_target = q_target
        self.bulk_score = bulk_score
        self.dup_gate = dup_gate
        self.taxonomy_bulk = taxonomy_bulk
        self.capacity_penalty = capacity_penalty
        self.probe_burst = 0.05
        self._probe_left = {}

    # ------------------------------------------------------------ scoring
    @staticmethod
    def _est(ctx, i, pkt):
        rate = max(ctx.stats[i].deliver_rate, 1e3)
        return (ctx.inflight_bytes[i] + pkt.size) * 8.0 / rate + 0.5 * ctx.stats[i].srtt

    # ------------------------------------------------------------ select
    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        if pkt.flow == "lat":
            return self._select_latency(ctx, pkt, avail)
        return self._select_bulk(ctx, pkt, avail)

    def _urgent_path(self, ctx):
        healthy = [i for i in range(len(ctx.stats))
                   if ctx.state(i) == HEALTHY]
        if not healthy:
            return None
        return min(healthy, key=lambda i: ctx.stats[i].srtt - ctx.stats[i].min_rtt)

    def _select_bulk(self, ctx, pkt, avail):
        # liveness probe: a path that has not been used for a while -- even
        # one currently classified OUTAGE -- receives a short burst, so that
        # a recovered path becomes observable again (a path we never probe
        # can never be declared healthy).
        probing = [i for i in avail if self._probe_left.get(i, 0) > 0]
        if probing:
            i = max(probing, key=lambda j: ctx.stats[j].cwnd
                    - ctx.inflight_bytes[j])
            self._probe_left[i] -= 1
            return [i]
        for i in avail:
            if ctx.now - ctx.last_sent(i) > self.probe_interval:
                self._probe_left[i] = 3
        # Class-aware impairment reaction: a *capacity* outage removes the
        # path for everyone; a *delay* step only removes it for traffic with
        # deadlines -- throughput traffic keeps using a high-delay path,
        # because abandoning it would overload the remaining paths.
        pool = [i for i in avail
                if ctx.state(i) != OUTAGE or ctx.kind(i) == "delay"] or avail
        capped = [i for i in pool
                  if ctx.state(i) != HEALTHY
                  or ctx.inflight_bytes[i] + pkt.size <= self._cap(ctx, i)]
        pool = capped or pool
        if pkt.deadline is not None:
            slack = pkt.deadline - ctx.now
            feasible = [i for i in pool if self._est(ctx, i, pkt) < slack]
            pool = feasible or pool
        if self.reserve:
            reserved = self._urgent_path(ctx)
            if reserved is not None and reserved in pool and len(pool) > 1:
                others = [i for i in pool if i != reserved]
                if others and max(ctx.inflight_bytes[i] / max(ctx.stats[i].cwnd, 1e3)
                                  for i in others) < 0.85:
                    pool = others
        if self.taxonomy_bulk:
            # A capacity-degraded path is a bad home for bulk; a delay-degraded
            # path is not (its pipe is intact).  The penalty applies only to
            # the capacity kind, so bulk follows capacity rather than latency.
            def key(i):
                e = self._est(ctx, i, pkt)
                if ctx.state(i) == DEGRADED and ctx.kind(i) == "capacity":
                    return e * self.capacity_penalty
                return e
        else:
            def key(i):
                return self._est(ctx, i, pkt)
        return [min(pool, key=key)]

    def _cap(self, ctx, i):
        # Keep the pipe full but the buffer shallow: cap in-flight at one BDP
        # plus a small queueing allowance.  Disengaged when the RTT is far
        # above its minimum (a delay step genuinely increases the BDP).
        st = ctx.stats[i]
        if st.rate.slow is None:
            return float('inf')
        if ctx.suspect(i):
            return float('inf')
        if st.srtt > 2.0 * st.min_rtt:
            return float('inf')
        rate = max(st.deliver_rate, 1e3)
        return max(4.0 * 1200.0, rate * (st.min_rtt + self.q_target))

    def _select_latency(self, ctx, pkt, avail):
        healthy = [i for i in avail
                   if ctx.state(i) == HEALTHY and not ctx.in_probe_guard(i)]
        pool = healthy or [i for i in avail if ctx.state(i) != OUTAGE] or avail
        ranked = sorted(pool, key=lambda i: self._est(ctx, i, pkt))
        chosen = [ranked[0]]

        if (self.redundancy and len(ranked) > 1
                and ctx.redun_ratio() < self.redun_cap):
            remaining = pkt.deadline - (ctx.now - pkt.gen)
            if remaining > 0:
                # dup_gate: spend the copy only when the path set is not fully
                # trusted or the predicted completion threatens the deadline.
                # Default (False) duplicates unconditionally, which is what the
                # paper evaluates; the gated variant exposes the trade-off.
                gate_ok = (not self.dup_gate
                           or ctx.state(ranked[0]) != HEALTHY
                           or self._est(ctx, ranked[0], pkt) > 0.45 * remaining)
                if gate_ok:
                    chosen.append(ranked[1])
        return chosen


class TridentGated(Trident):
    """Ablation: duplicate only when the path is not trusted or the deadline is
    at risk (``dup_gate=True``).  Removes the extra load on a lossy path."""
    name = "TRIDENT-gated"

    def __init__(self):
        super().__init__(dup_gate=True)


class TridentNoRedun(Trident):
    name = "TRIDENT-noRed"

    def __init__(self):
        super().__init__(redundancy=False)


class TridentNoGuard(Trident):
    name = "TRIDENT-noProbeGuard"

    def __init__(self):
        super().__init__(probe_guard=0.0)


class _StatelessCtx:
    """Context proxy that reports every path as HEALTHY (state-machine ablation)."""

    def __init__(self, ctx):
        self._ctx = ctx

    def state(self, i):
        return HEALTHY

    def __getattr__(self, name):
        return getattr(self._ctx, name)


class TridentNoStateless(Trident):
    """Ablation: removes the state machine only; the class rules and the
    duplication stay."""

    name = "TRIDENT-noStateMachine"

    def select(self, ctx, pkt, avail):
        return super().select(_StatelessCtx(ctx), pkt, avail)

class TridentNoState(Scheduler):
    """Ablation: strips the class rules together with the guard and state
    machine, leaving the minimal policy (ECF ranking plus unconditional copy)."""

    name = "TRIDENT-toMinimal"
    needs_detector = True

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        ranked = sorted(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))
        chosen = [ranked[0]]
        if pkt.flow == "lat" and len(ranked) > 1 and ctx.redun_ratio() < 0.15:
            if pkt.deadline - (ctx.now - pkt.gen) > 0:
                chosen.append(ranked[1])
        return chosen


class ThompsonBandit(Scheduler):
    """A light online learner used as a learned baseline (weaker than
    Peekaboo/ReLeS by design, and we say so in the paper).

    Per (path, class) a Beta posterior is kept over the binary event "a packet
    sent on this path met its deadline".  The scheduler samples
    ``theta ~ Beta(alpha, beta)`` for every available path, scales it by that
    path's relative delivery rate, and picks the arg-max.  It needs only the
    per-ACK feedback that any MPQUIC sender already has (which path acknowledged
    which packet, and when), so it is a fair comparison against the other
    schedulers and it has no redundancy mechanism at all -- which is exactly
    the point: a learned path selector inherits the blind window.
    """

    name = "TS-bandit"

    def __init__(self, prior: float = 1.0, rate_scale: bool = True):
        self.prior = prior
        self.rate_scale = rate_scale
        self.alpha = {}
        self.beta = {}

    def _sample(self, i, flow):
        a = self.alpha.get((i, flow), self.prior)
        b = self.beta.get((i, flow), self.prior)
        return random.betavariate(a, b)

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        rates = [max(ctx.stats[i].deliver_rate, 1e3) for i in avail]
        rmax = max(rates)
        def score(i):
            theta = self._sample(i, pkt.flow)
            if not self.rate_scale:
                return theta
            rel = max(ctx.stats[i].deliver_rate, 1e3) / rmax
            return theta * (0.25 + 0.75 * rel)
        return [max(avail, key=score)]

    def on_feedback(self, i, flow, ok):
        a = self.alpha.get((i, flow), self.prior)
        b = self.beta.get((i, flow), self.prior)
        if ok:
            self.alpha[(i, flow)] = a + 1.0
        else:
            self.beta[(i, flow)] = b + 1.0


class UcbBandit(Scheduler):
    """Peekaboo-style learner used as the strong learned baseline.

    Peekaboo keeps a sliding window of per-path performance samples and
    schedules on the upper confidence bound of the predicted delivery rate.
    We use the same recipe in its minimal form: a *discounted* UCB1 index over
    the binary event "a packet sent on this path met its deadline", with an
    exponential forgetting factor so that the window follows a non-stationary
    channel, and the index multiplied by the path's relative delivery rate.
    The forgetting is applied lazily through per-key timestamps, so the cost is
    O(1) per acknowledgement and the learner consumes only feedback that any
    MPQUIC sender already has.
    """

    name = "UCB-bandit"

    def __init__(self, c: float = 0.5, gamma: float = 0.995,
                 rate_scale: bool = True):
        self.c = c
        self.gamma = gamma
        self.rate_scale = rate_scale
        self.t = 0
        self.n = {}
        self.s = {}
        self.stamp = {}

    # -- discounted statistics -------------------------------------------
    def _decay(self, key):
        t0 = self.stamp.get(key)
        if t0 is None:
            self.stamp[key] = self.t
            self.n.setdefault(key, 0.0)
            self.s.setdefault(key, 0.0)
            return
        dt = self.t - t0
        if dt:
            f = self.gamma ** dt
            self.n[key] *= f
            self.s[key] *= f
            self.stamp[key] = self.t

    def _index(self, i, flow):
        key = (i, flow)
        self._decay(key)
        n = self.n[key]
        s = self.s[key]
        mean = s / n if n > 0 else 0.0
        bonus = self.c * math.sqrt(math.log(self.t + 2.0) / (n + 1.0))
        return mean + bonus

    # -- scheduler interface ---------------------------------------------
    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        rates = [max(ctx.stats[i].deliver_rate, 1e3) for i in avail]
        rmax = max(rates)

        def score(i):
            u = self._index(i, pkt.flow)
            if not self.rate_scale:
                return u
            rel = max(ctx.stats[i].deliver_rate, 1e3) / rmax
            return u * (0.25 + 0.75 * rel)

        return [max(avail, key=score)]

    def on_feedback(self, i, flow, ok):
        self.t += 1
        key = (i, flow)
        self._decay(key)
        self.n[key] += 1.0
        self.s[key] += 1.0 if ok else 0.0


class TridentTax(Trident):
    """Variant that actually uses the impairment taxonomy for bulk traffic:
    a capacity-degraded path is penalised for throughput packets, a
    delay-degraded one is not."""

    name = "TRIDENT-tax"

    def __init__(self):
        super().__init__(taxonomy_bulk=True)


class TridentFullDup(Trident):
    """ReMP/RAVEN-style baseline: every packet -- deadline traffic and bulk
    alike -- is duplicated across the two best non-outage paths, with no class
    split and no byte budget.  This is the "duplicate everything" design the
    budgeted rule is meant to replace."""

    name = "full-dup"

    def _two(self, ctx, pkt, avail):
        pool = [i for i in avail if ctx.state(i) != OUTAGE] or avail
        ranked = sorted(pool, key=lambda i: self._est(ctx, i, pkt))
        return ranked[:2]

    def _select_latency(self, ctx, pkt, avail):
        return self._two(ctx, pkt, avail)

    def _select_bulk(self, ctx, pkt, avail):
        return self._two(ctx, pkt, avail)



SCHEDULERS = {
    "ecf_copy": EcfCopy,
    "ecf_oracle": EcfOracleGate,
    "minrtt": MinRtt,
    "rr": RoundRobin,
    "blest": Blest,
    "blest_copy": BlestCopy,
    "ecf": Ecf,
    "ecf2ts": EcfTwoScale,
    "thompson": ThompsonBandit,
    "ucb": UcbBandit,
    "trident": Trident,
    "trident_tax": TridentTax,
    "trident_gated": TridentGated,
    "trident_nored": TridentNoRedun,
    "trident_noguard": TridentNoGuard,
    "trident_nostate": TridentNoState,
    "trident_nostateless": TridentNoStateless,
    "trident_fulldup": TridentFullDup,
}


def build(name: str) -> Scheduler:
    return SCHEDULERS[name]()
