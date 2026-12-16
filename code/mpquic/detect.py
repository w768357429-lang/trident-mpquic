"""Two-timescale decomposition and a CUSUM-based path-state machine.

The detector answers one question per path and instant: *is this path
transiently impaired, and if so how badly?*  It answers it from the same
signals MPQUIC already observes (per-ACK RTT samples and delivery rates) but
separates the signals by timescale, so that a persistent queue (benign,
steady state) does not look like a transient step, and a 150 ms delay step
does not get averaged away.

Evidence score (all terms in [0, 1]):

    e = 0.5 * clamp(excess_rtt / 0.12)        # fast-vs-slow RTT innovation
      + 0.3 * clamp(1 - rate_fast/rate_slow)  # capacity-collapse signal
      + 0.2 * burst_loss_indicator            # loss bursts

``excess_rtt = max(0, fast - slow - jitter_margin)`` is the RTT innovation;
because ``slow`` tracks steady queueing delay, the term is zero under a
persistent queue and non-zero only for *transient* steps.

Page's CUSUM on the innovation gives a trigger that is insensitive to single
spurious samples:

    S+ <- max(0, S+ + eps - k),   alarm when S+ > h
    S- <- max(0, S- - eps - k),   recovery evidence when S- > h

The state machine adds dwell timers (hysteresis) and a probe-confirmed
re-entry rule to avoid oscillation.
"""

from __future__ import annotations

HEALTHY = 0
DEGRADED = 1
OUTAGE = 2

STATE_NAMES = ("HEALTHY", "DEGRADED", "OUTAGE")


def _log2(x: float) -> float:
    import math
    return math.log2(x)
HEALTH_FACTOR = (1.0, 0.55, 0.08)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


class PathStateMachine:
    """Per-path anomaly detector + hysteresis state machine."""

    def __init__(
        self,
        jitter_margin: float = 0.004,
        k_cusum: float = 0.002,
        h_cusum: float = 0.035,
        theta_deg: float = 0.25,
        theta_out: float = 0.45,
        dwell_up: float = 0.100,
        dwell_down: float = 0.350,
        smooth: float = 0.15,
        rate_collapse: float = 0.5,
    ):
        self.jitter_margin = jitter_margin
        self.k = k_cusum
        self.h = h_cusum
        self.theta_deg = theta_deg
        self.theta_out = theta_out
        self.dwell_up = dwell_up
        self.dwell_down = dwell_down
        self.alpha = smooth
        self.rate_collapse = rate_collapse

        self.state = HEALTHY
        self.evidence = 0.0
        self.s_plus = 0.0
        self.s_minus = 0.0
        self.fast = None
        self.slow = None
        self._cand = HEALTHY
        self._cand_since = 0.0
        self._clean_since = None
        self._last_probe_ok = None
        self._inited = False
        self.alarms = 0
        self.entries = 0
        self.flips = 0
        self.recovered_at = None  # set by the engine on HEALTHY re-entry
        self.k_rtt = 0.0
        self.k_rate = 0.0
        self.k_loss = 0.0
        self.kind = "none"

    # ------------------------------------------------------------------
    def on_ack(self, now: float, sample: float, acked: int, lost: int,
               rate_fast: float, rate_slow: float, min_rtt: float) -> None:
        if not rate_slow or rate_slow <= 0:
            return
        if not self._inited:
            self._inited = True
            self.fast = self.slow = sample
            return

        self.fast = 0.75 * self.fast + 0.25 * sample
        self.slow = 0.98 * self.slow + 0.02 * sample

        excess = max(0.0, (self.fast - self.slow) - self.jitter_margin)
        # Capacity term: log of the slow/fast rate ratio, normalised so that a
        # 20x collapse saturates it.  The linear "1 - ratio/0.5" form could not
        # exceed 0.30 and therefore could never cross theta_out on its own,
        # which is exactly the pure-capacity collapse the paper is about.
        ratio = (rate_slow / rate_fast) if (rate_fast and rate_slow > 0) else 1.0
        collapse = _clamp(_log2(max(1.0, ratio)) / _log2(20.0))
        t_rtt = 0.35 * _clamp(excess / 0.120)
        t_rate = 0.50 * collapse
        t_loss = 0.15 * (1.0 if lost else 0.0)
        e = t_rtt + t_rate + t_loss
        a = self.alpha
        self.k_rtt = (1 - a) * self.k_rtt + a * t_rtt
        self.k_rate = (1 - a) * self.k_rate + a * t_rate
        self.k_loss = (1 - a) * self.k_loss + a * t_loss
        self.evidence = (1.0 - a) * self.evidence + a * e
        # impairment taxonomy: a pure delay step leaves the capacity intact,
        # so delay-tolerant traffic may keep using the path
        if self.k_rtt >= max(self.k_rate, self.k_loss):
            self.kind = "delay"
        else:
            self.kind = "capacity"

        self.s_plus = max(0.0, self.s_plus + excess - self.k)
        if self.s_plus > self.h:
            self.alarms += 1
            self.s_plus = 0.5 * self.h
        if self.state != HEALTHY:
            self._last_probe_ok = now
        self._update_state(now)

    # ------------------------------------------------------------------
    def _update_state(self, now: float) -> None:
        e = self.evidence
        if e >= self.theta_out:
            target = OUTAGE
        elif e >= self.theta_deg or self.s_plus > 0.8 * self.h:
            target = DEGRADED
        else:
            target = HEALTHY

        if target == self.state:
            self._cand = target
            self._cand_since = now
            if target == HEALTHY:
                self.s_plus *= 0.5
                self._clean_since = None
            return

        if self._cand != target:
            self._cand = target
            self._cand_since = now
            return
        if now - self._cand_since < (self.dwell_up if target > self.state
                                     else self.dwell_down):
            return

        if target != HEALTHY:
            self.state = target
            self.entries += 1
            self.flips += 1
            self._clean_since = None
            return

        # HEALTHY re-entry: clean window + a probe-confirmed ACK
        if self._clean_since is None:
            self._clean_since = now
        probe_ok = (self._last_probe_ok is not None
                    and self._last_probe_ok > now - 0.50)
        if now - self._clean_since >= 0.15 and probe_ok:
            self.state = HEALTHY
            self.flips += 1
            self.recovered_at = now
            self.s_plus = 0.0
            self._clean_since = None

    def force_outage(self, now: float) -> None:
        """Declare the path out because it has stopped acknowledging.

        While a path is silent no acknowledgement and no loss report can reach
        the detector, so the evidence would stay frozen and the path would keep
        receiving traffic forever.  The retransmission timer is the only
        signal left, and the simulator calls this on consecutive timeouts.
        """
        if self.state != OUTAGE:
            self.state = OUTAGE
            self.entries += 1
            self.flips += 1
        self.kind = "capacity"
        self.evidence = 1.0
        self.s_plus = self.h
        self._cand = OUTAGE
        self._cand_since = now
        self._clean_since = None
        self.recovered_at = None

    # -- convenience -----------------------------------------------------
    @property
    def health(self) -> float:
        return HEALTH_FACTOR[self.state]

    def is_healthy(self) -> bool:
        return self.state == HEALTHY

    def label(self) -> str:
        return STATE_NAMES[self.state]


class OracleStateMachine(PathStateMachine):
    """Zero-latency detector with ground-truth path state.

    This is an upper bound, not a deployable detector: it reads the
    impairment realisation at the current simulation time, so there is no
    feedback delay and no CUSUM/dwell.  It is used to answer whether even a
    perfect detector could make the gate useful, and it deliberately keeps
    the state mapping simple: a true rate below 10 % is an outage, a true
    rate below 60 % is a capacity degradation, and added one-way delay above
    50 ms is a delay degradation.
    """

    def __init__(self, spec, ts, outage_ratio: float = 0.10,
                 degraded_ratio: float = 0.60):
        super().__init__()
        self.spec = spec
        self.ts = ts
        self.outage_ratio = outage_ratio
        self.degraded_ratio = degraded_ratio

    def on_ack(self, *args, **kwargs) -> None:
        return

    def sync(self, now: float) -> None:
        ratio = self.ts.bw(now) / max(1.0, self.spec.bw)
        added_delay = self.ts.delay_add_at(now)
        if ratio <= self.outage_ratio:
            target, kind, evidence = OUTAGE, "capacity", 1.0
        elif ratio < self.degraded_ratio:
            target, kind, evidence = DEGRADED, "capacity", 0.25
        elif added_delay > 0.05:
            target, kind, evidence = DEGRADED, "delay", 0.25
        else:
            target, kind, evidence = HEALTHY, "none", 0.0

        if target != self.state:
            self.flips += 1
            if target != HEALTHY:
                self.entries += 1
                self.recovered_at = None
            else:
                self.recovered_at = now
        self.state = target
        self.kind = kind
        self.evidence = evidence
        self.s_plus = 0.0
