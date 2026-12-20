"""S1 improvement variants.

Two structural changes to the detector-gated design, neither a parameter tune:

A. ``reserve`` -- keep the path with the emptiest queue for the request class
   and steer bulk away from it.  ``Trident.reserve`` is off by default;
   ``TridentReserve`` enables it and ``run_s1.py`` / ``run_s1b.py`` evaluate it
   (archived in ``data/processed/s1_variants.json`` and ``s1b_tri.json``).

B. spare-capacity copy placement -- the copy goes to the path with the most
   free congestion window among those that can still deliver before the
   deadline, instead of to the second-best path by delivery time.  A receiver
   takes the first arrival, so the copy's destination cannot delay its own
   request; it only decides whose queue the duplicate bytes land in.
"""

from __future__ import annotations

from .detect import HEALTHY, OUTAGE
from .sched import Ecf, Trident


def _spare(ctx, i):
    return ctx.stats[i].cwnd - ctx.inflight_bytes[i]


def _feasible(ctx, sched, paths, pkt):
    """Paths that can still deliver ``pkt`` before its deadline."""
    if pkt.deadline is None:
        return list(paths)
    slack = pkt.deadline - ctx.now
    if slack <= 0:
        return []
    return [i for i in paths if sched._est(ctx, i, pkt) < slack]


class EcfCopySpare(Ecf):
    """Minimal policy with the copy placed by spare capacity (B alone)."""

    name = "ECF+copy-spare"

    def select(self, ctx, pkt, avail):
        if not avail:
            return []
        ranked = sorted(avail, key=lambda i: self.predicted_delivery(ctx, i, pkt))
        primary = ranked[0]
        if pkt.flow != "lat" or len(ranked) < 2:
            return [primary]
        rest = ranked[1:]
        useful = [i for i in rest
                  if self.predicted_delivery(ctx, i, pkt) < pkt.deadline - ctx.now]
        pool = useful or rest[:1]
        copy = max(pool, key=lambda i: (_spare(ctx, i),
                                        -self.predicted_delivery(ctx, i, pkt)))
        return [primary, copy]


class TridentReserve(Trident):
    """TRIDENT with the reserve rule switched on (A alone)."""

    name = "TRIDENT-reserve"

    def __init__(self):
        super().__init__(reserve=True)


class TridentReserveSpare(TridentReserve):
    """TRIDENT with reserve on and spare-capacity copy placement (A+B)."""

    name = "TRIDENT-reserve-spare"

    def _select_latency(self, ctx, pkt, avail):
        healthy = [i for i in avail
                   if ctx.state(i) == HEALTHY and not ctx.in_probe_guard(i)]
        pool = healthy or [i for i in avail if ctx.state(i) != OUTAGE] or avail
        ranked = sorted(pool, key=lambda i: self._est(ctx, i, pkt))
        chosen = [ranked[0]]

        if (self.redundancy and len(ranked) > 1
                and ctx.redun_ratio() < self.redun_cap):
            slack = pkt.deadline - ctx.now if pkt.deadline is not None else None
            if slack is None or slack > 0:
                rest = ranked[1:]
                useful = _feasible(ctx, self, rest, pkt)
                rest = useful or rest[:1]
                chosen.append(max(rest, key=lambda i: (_spare(ctx, i),
                                                       -self._est(ctx, i, pkt))))
        return chosen
