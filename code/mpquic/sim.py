"""Packet-level discrete-event simulator for a multi-path MPQUIC connection
with impairment-aware scheduling.

Model summary (mirrors the paper's simulation-assumptions table):

* One connection, one send queue, ``N`` access paths.  Two application
  classes share the connection: *objects* (24 packets / 28.8 kB, deadline
  250 ms) and *requests* (one 300 B packet, deadline 100 ms).  Both arrive as
  Poisson streams, so the offered load is fixed and independent of the
  scheduler.
* The scheduler assigns each packet to a path.  Each path has a
  time-varying bottleneck rate, a propagation delay and a drop-tail buffer
  of 1.5 BDP; serialisation is fluid within a packet.
* Per-path congestion control is CUBIC (RFC 8312 growth function, beta=0.7).
  ACKs are per packet; losses are reported SACK-style within one RTT and the
  sender retransmits path-affinely (MPQUIC without reinjection).  A 3-try cap
  bounds retransmission storms.
* Impairments are functions of time (pre-generated per seed), so every
  scheduler evaluated on a (scenario, seed) pair sees the same realisation.
* The metric window excludes a 3 s warm-up.
"""

from __future__ import annotations

import heapq
import random

from .cc import MSS, PathStats
from .detect import HEALTHY, PathStateMachine
from .model import Scenario, make_impairments
from .sched import build as build_scheduler

# A path that has produced this many consecutive retransmission timeouts
# without a single acknowledgement is declared out (no ACK can inform the
# estimator while the path is silent).
RTO_OUTAGE = 2

PKT = 1200.0
LAT_PKT = 300.0
LAT_RATE = 40.0           # requests per second
LAT_DEADLINE = 0.100      # s
OBJ_PKTS = 24
OBJ_DEADLINE = 0.250      # s
DEMAND_MBPS = 30.0        # offered application load (both classes)
START = 2.0               # traffic start [s]
TICK = 0.001              # control tick [s]


class Pkt:
    __slots__ = ("uid", "flow", "size", "gen", "deadline", "obj", "tries")

    def __init__(self, uid, flow, size, gen, deadline=None, obj=None, tries=0):
        self.uid = uid
        self.flow = flow
        self.size = size
        self.gen = gen
        self.deadline = deadline
        self.obj = obj
        self.tries = tries


class Obj:
    __slots__ = ("oid", "gen", "deadline", "remaining", "done", "failed")

    def __init__(self, oid, gen, deadline, npkts):
        self.oid = oid
        self.gen = gen
        self.deadline = deadline
        self.remaining = npkts
        self.done = False
        self.failed = False


class Engine:
    def __init__(self, scenario: Scenario, seed: int, sched_name: str,
                 duration: float = None, warmup: float = None,
                 redun_cap: float = 0.15, trace: bool = True,
                 detector_kwargs: dict = None, demand_mbps: float = None,
                 lat_rate: float = None):
        self.sc = scenario
        self.seed = seed
        self.duration = duration if duration is not None else scenario.duration
        self.warmup = warmup if warmup is not None else scenario.warmup
        self.end = START + self.duration
        self.meas_start = START + self.warmup
        self.demand = (demand_mbps if demand_mbps
                       else (getattr(scenario, 'demand_mbps', None) or DEMAND_MBPS))
        self.lat_rate = lat_rate if lat_rate else LAT_RATE

        self.imp = make_impairments(scenario, seed)
        self.specs = scenario.paths
        self.stats = [PathStats(s, i) for i, s in enumerate(self.specs)]
        self.sched = build_scheduler(sched_name)
        self.redun_cap = redun_cap
        self.detectors = []
        if getattr(self.sched, "needs_detector", False):
            kw = dict(detector_kwargs or {})
            self.detectors = [PathStateMachine(**kw) for _ in self.specs]
            if hasattr(self.sched, "redun_cap"):
                self.sched.redun_cap = redun_cap

        self.nb = len(self.specs)
        # consecutive retransmission timeouts per path: a path that stops
        # acknowledging produces no estimator sample at all, so silence has to
        # be detected from the timer, not from the evidence.
        self._rto_streak = [0] * self.nb
        self.inflight = [dict() for _ in range(self.nb)]
        self.inflight_bytes = [0.0] * self.nb
        self.bulk_ifb = [0.0] * self.nb
        self._last_sent = [0.0] * self.nb
        self.next_free = [0.0] * self.nb
        self.credit = [3.0 * MSS] * self.nb
        self.last_pump = 0.0

        self.now = 0.0
        self._seq = 0
        self._tick_count = 0
        self._heap = []
        self._uid = 0
        self.lat_pending = []
        self.obj_pending = []
        self.objs = {}
        self.lat_delivered = set()

        # applications: Poisson arrivals with fixed rates
        self._rng = random.Random(seed * 2654435761 % (2 ** 32) + 17)
        obj_bytes = OBJ_PKTS * PKT
        # keep the offered load fixed: the request share follows the request rate
        self.lat_share = min(0.5, self.lat_rate * LAT_PKT * 8.0 / (self.demand * 1e6))
        self.obj_rate = (self.demand * 1e6 * (1.0 - self.lat_share)) / (obj_bytes * 8.0)
        self._next_obj = START
        self._next_lat = START

        # metrics
        self.delivered_bytes = 0
        self.lat_latencies = []
        self.lat_drops = 0
        self.lat_misses = 0
        self.obj_latencies = []
        self.obj_drops = 0
        self.obj_misses = 0
        self.obj_done = 0
        self.sent_bytes = [0] * self.nb
        self.sent_pkts = [0] * self.nb
        self.wasted_bytes = [0] * self.nb
        self.redun_bytes = 0
        self.redun_pkts = 0
        self.total_bytes = 0
        self.dropped_queue = 0
        self.retx_bytes = 0
        self.dbg_avail = [0, 0, 0]
        self.dbg_choice = [0, 0, 0]
        self._bin = 0.100
        self._nbins = int(self.end / self._bin) + 2
        self.deliv_bins = [[0.0] * self._nbins for _ in range(self.nb)]
        self.sent_bins = [[0.0] * self._nbins for _ in range(self.nb)]

        self.trace = trace
        self.tseries = []
        self.dup_sent = 0

        self._push(0.0, "tick")
        self._push(START, "lat_arr")
        self._push(START, "obj_arr")

    # ------------------------------------------------------------- events
    def _push(self, t, kind, a=None, b=None):
        self._seq += 1
        heapq.heappush(self._heap, (t, self._seq, kind, a, b))

    def run(self):
        while self._heap:
            t, _, kind, a, b = self._heap[0]
            if t > self.end:
                break
            heapq.heappop(self._heap)
            if t > self.now:
                self.now = t
            if kind == "tick":
                self._on_tick()
            elif kind == "lat_arr":
                self._on_lat_arrival()
            elif kind == "obj_arr":
                self._on_obj_arrival()
            elif kind == "ack":
                self._on_ack(a, b)
            elif kind == "sack":
                self._on_sack(a, b)
            self._pump()
        return self.metrics()

    # ------------------------------------------------------------- app
    def _on_lat_arrival(self):
        self.lat_pending.append(
            Pkt(self._uid, "lat", LAT_PKT, self.now,
                deadline=self.now + LAT_DEADLINE))
        self._uid += 1
        self._push(self.now + self._rng.expovariate(self.lat_rate), "lat_arr")

    def _on_obj_arrival(self):
        obj = Obj(self._uid, self.now, self.now + OBJ_DEADLINE, OBJ_PKTS)
        self.objs[obj.oid] = obj
        self._uid += 1
        for _ in range(OBJ_PKTS):
            self.obj_pending.append(
                Pkt(self._uid, "obj", PKT, obj.gen, deadline=obj.deadline,
                    obj=obj.oid))
            self._uid += 1
        gap = self._rng.expovariate(self.obj_rate)
        self._push(self.now + gap, "obj_arr")

    def _next_pkt(self):
        while self.lat_pending:
            pkt = self.lat_pending.pop(0)
            if self.now > pkt.deadline:
                self._drop_stale(pkt)
                continue
            return pkt
        while self.obj_pending:
            pkt = self.obj_pending.pop(0)
            if self.now > pkt.deadline:
                self._drop_stale(pkt)
                continue
            return pkt
        return None

    def _drop_stale(self, pkt):
        if pkt.flow == "lat":
            self.lat_drops += 1
            if pkt.gen >= self.meas_start:
                self.lat_misses += 1
            return
        obj = self.objs.get(pkt.obj)
        if obj is not None and not obj.done:
            obj.done = True
            obj.failed = True
            if obj.gen >= self.meas_start:
                self.obj_drops += 1
                self.obj_misses += 1

    # ------------------------------------------------------------- pacing
    def _update_credit(self):
        dt = self.now - self.last_pump
        if dt <= 0:
            return
        self.last_pump = self.now
        for i, st in enumerate(self.stats):
            rate = st.cwnd / max(st.srtt, 0.004)
            self.credit[i] = max(0.0, min(max(2.0 * MSS, 2.0 * st.cwnd),
                                        self.credit[i] + rate * dt))

    def _avail(self, pkt):
        out = []
        for i in range(self.nb):
            if self.inflight_bytes[i] + pkt.size > self.stats[i].cwnd:
                continue
            if self.credit[i] < pkt.size:
                continue
            out.append(i)
        return out

    def _pump(self):
        self._update_credit()
        guard = 0
        while guard < 20000:
            guard += 1
            pkt = self._next_pkt()
            if pkt is None:
                break
            avail = self._avail(pkt)
            if not avail:
                self._requeue(pkt)
                break
            chosen = self.sched.select(self, pkt, avail)
            self.dbg_avail[min(2, len(avail))] += 1
            if not chosen:
                self._requeue(pkt)
                break
            self.dbg_choice[chosen[0]] += 1
            for idx, i in enumerate(chosen):
                self._send(pkt, i, dup=(len(chosen) > 1 and idx > 0))

    def _requeue(self, pkt):
        if pkt.flow == "lat":
            self.lat_pending.insert(0, pkt)
        else:
            self.obj_pending.insert(0, pkt)

    # ------------------------------------------------------------- send
    def _send(self, pkt, i, dup=False):
        if dup:
            self.dup_sent += 1
        spec = self.specs[i]
        ts = self.imp[spec.name]
        size = pkt.size
        start = max(self.now, self.next_free[i])
        bw = max(ts.bw(start), 1.0)
        finish = start + size * 8.0 / bw
        bw2 = max(ts.bw(finish), 1.0)
        finish = start + size * 8.0 / bw2

        key = (pkt.uid, i)
        self.inflight[i][key] = (pkt.uid, pkt.flow, size, pkt.gen, pkt.deadline,
                                 pkt.obj, dup, self.now, pkt.tries + 1)
        self._last_sent[i] = self.now
        self.inflight_bytes[i] += size
        if pkt.flow == 'obj':
            self.bulk_ifb[i] += size
        self.credit[i] -= size

        self.sent_bytes[i] += size
        self.sent_pkts[i] += 1
        self.total_bytes += size
        bi = min(self._nbins - 1, int(self.now / self._bin))
        self.sent_bins[i][bi] += size
        if dup:
            self.redun_bytes += size
            self.redun_pkts += 1

        buffer_bits = spec.buffer_bdp * spec.bw * spec.rtt
        queued_bits = max(0.0, self.next_free[i] - self.now) * max(ts.bw(self.now), 1.0)
        if queued_bits + size * 8.0 > buffer_bits:
            self.dropped_queue += 1
            self.wasted_bytes[i] += size
            self._push(self.now + max(0.002, 0.5 * self.stats[i].srtt),
                       "sack", i, key)
            return

        self.next_free[i] = finish
        arrival = finish + ts.owd(finish)
        back = ts.owd(arrival)
        ev_time = arrival + back

        if ts.in_impairment(arrival) or ts.bw(arrival) < 0.5 * spec.bw:
            self.wasted_bytes[i] += size

        if self._lost(i, pkt.uid, arrival):
            self._push(ev_time, "sack", i, key)
        else:
            self._push(ev_time, "ack", i, key)

    def _lost(self, i, uid, t):
        spec = self.specs[i]
        ts = self.imp[spec.name]
        if ts.is_bad(t):
            return True
        z = (uid * 2654435761 + i * 97 + self.seed * 7919) & 0xFFFFFFFF
        return (z / 4294967296.0) < spec.iid_loss

    # ------------------------------------------------------------- acks
    def _on_ack(self, i, key):
        entry = self.inflight[i].pop(key, None)
        if entry is None:
            return
        uid, flow, size, gen, deadline, obj_id, dup, t_send, tries = entry
        self.inflight_bytes[i] -= size
        if flow == 'obj':
            self.bulk_ifb[i] -= size
        st = self.stats[i]
        rtt = max(1e-4, self.now - t_send)
        st.rtt.update(self.now, rtt)
        st.rate.on_ack(self.now, size)
        st.cc.on_ack(self.now, size, st.srtt)
        st.acked_bytes += size
        st.loss_ewma = 0.98 * st.loss_ewma
        st.last_ack_time = self.now
        if self.detectors:
            self._rto_streak[i] = 0
            self.detectors[i].on_ack(self.now, rtt, 1, 0,
                                     st.rate.fast or st.rate.value,
                                     st.rate.slow or st.rate.value,
                                     st.min_rtt)

        bi = min(self._nbins - 1, int(self.now / self._bin))
        self.deliv_bins[i][bi] += size
        if self.now >= self.meas_start:
            self.delivered_bytes += size

        if flow == "lat":
            if uid not in self.lat_delivered:
                self.lat_delivered.add(uid)
                lat = self.now - gen
                self._feedback(i, flow, lat <= LAT_DEADLINE)
                if gen >= self.meas_start:
                    self.lat_latencies.append(lat)
                    if lat > LAT_DEADLINE:
                        self.lat_misses += 1
            return

        obj = self.objs.get(obj_id)
        if obj is None or obj.done:
            return
        obj.remaining -= 1
        if obj.remaining <= 0:
            obj.done = True
            lat = self.now - obj.gen
            if obj.gen >= self.meas_start:
                self.obj_done += 1
                self.obj_latencies.append(lat)
                if lat > OBJ_DEADLINE:
                    self.obj_misses += 1

    def _feedback(self, i, flow, ok):
        """Tell a learning scheduler whether the packet met its deadline."""
        fn = getattr(self.sched, "on_feedback", None)
        if fn is not None:
            fn(i, flow, ok)

    def _on_sack(self, i, key):
        entry = self.inflight[i].pop(key, None)
        if entry is None:
            return
        uid, flow, size, gen, deadline, obj_id, dup, t_send, tries = entry
        self.inflight_bytes[i] -= size
        if flow == 'obj':
            self.bulk_ifb[i] -= size
        st = self.stats[i]
        st.cc.on_loss(self.now)
        st.lost_pkts += 1
        st.loss_ewma = 0.98 * st.loss_ewma + 0.02
        if self.detectors:
            self.detectors[i].on_ack(self.now, st.srtt, 0, 1,
                                     st.rate.fast or st.rate.value,
                                     st.rate.slow or st.rate.value,
                                     st.min_rtt)
        self._feedback(i, flow, False)
        if self.now > (deadline or 0):
            return
        if tries >= 3:
            return
        pkt = Pkt(uid, flow, size, gen, deadline, obj_id, tries=tries)
        self.retx_bytes += size
        self._send(pkt, i, dup=dup)

    # ------------------------------------------------------------- timer
    def _on_tick(self):
        for i, st in enumerate(self.stats):
            if not self.inflight[i]:
                continue
            oldest = min(e[7] for e in self.inflight[i].values())
            if self.now - oldest > 2.0 * st.srtt + 0.25:
                self._rto_streak[i] += 1
                if self.detectors and self._rto_streak[i] >= RTO_OUTAGE:
                    # Two timeouts without a single acknowledgement: the path is
                    # out.  No estimator sample can arrive while it is silent, so
                    # the timer, not the evidence, has to make the call.
                    self.detectors[i].force_outage(self.now)
                keys = sorted(self.inflight[i].keys())
                for key in keys:
                    entry = self.inflight[i].pop(key, None)
                    if entry is None:
                        continue
                    uid, flow, size, gen, deadline, obj_id, dup, _, tries = entry
                    self.inflight_bytes[i] -= size
                    if flow == 'obj':
                        self.bulk_ifb[i] -= size
                    st.cc.on_rto()
                    st.lost_pkts += 1
                    if self.now > (deadline or 0) or tries >= 3:
                        continue
                    self.retx_bytes += size
                    self._send(Pkt(uid, flow, size, gen, deadline, obj_id,
                                   tries=tries), i, dup=dup)
        self._tick_count += 1
        if self.trace and self._tick_count % 4 == 0:
            self._sample()
        self._push(self.now + TICK, "tick")

    def _sample(self):
        row = [self.now]
        for i, st in enumerate(self.stats):
            det = self.detectors[i] if self.detectors else None
            row.extend([
                st.rtt.srtt or 0.0,
                (det.fast if det and det.fast else 0.0),
                (det.slow if det and det.slow else 0.0),
                (det.state if det else HEALTHY),
                self.imp[self.specs[i].name].bw(self.now) / 1e6,
                self.inflight_bytes[i] / 1e3,
                st.cwnd / 1e3,
                self.credit[i] / 1e3,
                self.dup_sent,
                (det.s_plus if det else 0.0),
            ])
        self.tseries.append(row)

    # ------------------------------------------------------------- sched API
    def state(self, i):
        return self.detectors[i].state if self.detectors else HEALTHY

    def health(self, i):
        return self.detectors[i].health if self.detectors else 1.0

    def in_probe_guard(self, i):
        if not self.detectors:
            return False
        rec = self.detectors[i].recovered_at
        return rec is not None and (self.now - rec) < getattr(self.sched, "probe_guard", 0.25)

    def kind(self, i):
        return self.detectors[i].kind if self.detectors else "none"

    def suspect(self, i):
        if not self.detectors:
            return False
        d = self.detectors[i]
        rec = d.recovered_at
        return d.evidence > 0.05 or (rec is not None and self.now - rec < 1.0)

    def last_sent(self, i):
        return self._last_sent[i]

    def bulk_inflight(self, i):
        return self.bulk_ifb[i]

    def redun_ratio(self):
        return self.redun_bytes / max(1.0, self.total_bytes)

    # ------------------------------------------------------------- metrics
    def metrics(self):
        window = self.end - self.meas_start

        def q(vals, p):
            if not vals:
                return None
            k = min(len(vals) - 1, int(p * len(vals)))
            return vals[k] * 1000.0

        lat = sorted(self.lat_latencies)
        objs = sorted(self.obj_latencies)
        lat_total = len(lat) + self.lat_drops
        obj_total = len(objs) + self.obj_drops
        util = []
        for i, spec in enumerate(self.specs):
            bits = sum(self.deliv_bins[i][int(self.meas_start / self._bin):
                                          int(self.end / self._bin)]) * 8.0
            util.append(bits / window / spec.bw)
        return {
            "scenario": self.sc.name,
            "scheduler": self.sched.name,
            "seed": self.seed,
            "redun_cap": self.redun_cap,
            "demand_mbps": self.demand,
            "goodput_mbps": self.delivered_bytes * 8.0 / window / 1e6,
            "util": util,
            "util_mean": sum(util) / len(util),
            "lat_n": len(lat),
            "lat_total": lat_total,
            "lat_miss_ratio": self.lat_misses / max(1, lat_total),
            "lat_p50_ms": q(lat, 0.50),
            "lat_p95_ms": q(lat, 0.95),
            "lat_p99_ms": q(lat, 0.99),
            "obj_n": len(objs),
            "obj_total": obj_total,
            "obj_miss_ratio": self.obj_misses / max(1, obj_total),
            "obj_p50_ms": q(objs, 0.50),
            "obj_p95_ms": q(objs, 0.95),
            "obj_p99_ms": q(objs, 0.99),
            "redun_ratio": self.redun_ratio(),
            "waste_ratio": sum(self.wasted_bytes) / max(1.0, self.total_bytes),
            "retx_ratio": self.retx_bytes / max(1.0, self.total_bytes),
            "dropped_queue": self.dropped_queue,
            "detector_entries": [d.entries for d in self.detectors] if self.detectors else [],
            "state_flips": [d.flips for d in self.detectors] if self.detectors else [],
            "guard_entries": getattr(self, "guard_entries", 0),
            "dbg_avail": self.dbg_avail,
            "dbg_choice": self.dbg_choice,
            "deliv_bins": {"bin": self._bin, "data": self.deliv_bins},
            "sent_bins": {"bin": self._bin, "data": self.sent_bins},
            "tseries": self.tseries if self.trace else None,
            "meta": {"duration": self.duration, "warmup": self.warmup,
                     "paths": [{"name": s.name, "rtt": s.rtt, "bw": s.bw}
                               for s in self.specs]},
        }


def run_one(scenario_name, sched_name, seed, scenario=None, **kw):
    from .model import SCENARIOS
    sc = scenario if scenario is not None else SCENARIOS[scenario_name]
    eng = Engine(sc, seed=seed, sched_name=sched_name, **kw)
    return eng.run()
