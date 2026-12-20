"""Probe 4: bounded borrowing — over-commit cwnd by a few MSS, only when short.

The unbounded oracle buys back every request miss at the cost of the bulk
class.  This variant borrows a *fixed* number of MSS past the congestion
window when — and only when — fewer than two paths report room, so the
excess is bounded per path.
"""
from __future__ import annotations

import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic import sched as _sched  # noqa: E402
from mpquic.sched import EcfCopy  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

MSS = 1200.0


class _Borrow(EcfCopy):
    borrow_mss = 2.0
    trigger = 0.0

    def select(self, ctx, pkt, avail):
        if pkt.flow != "obj":
            return super().select(ctx, pkt, avail)
        if len(avail) >= 2:
            return super().select(ctx, pkt, avail)
        ranked = sorted(range(ctx.nb),
                        key=lambda i: (self.predicted_delivery(ctx, i, pkt), i))
        if self.trigger > 0.0:
            if not ranked:
                return super().select(ctx, pkt, avail)
            pred = self.predicted_delivery(ctx, ranked[0], pkt)
            left = pkt.deadline - ctx.now
            if pred <= self.trigger * max(left, 1e-6):
                return super().select(ctx, pkt, avail)
        keep = [i for i in ranked
                if ctx.inflight_bytes[i] + pkt.size
                <= ctx.stats[i].cwnd + self.borrow_mss * MSS
                and ctx.credit[i] >= pkt.size]
        if len(keep) >= 2:
            return keep[:2]
        return super().select(ctx, pkt, avail)


class Borrow2(_Borrow):
    name = "ECF+copy+borrow2"
    borrow_mss = 2.0


class Borrow4(_Borrow):
    name = "ECF+copy+borrow4"
    borrow_mss = 4.0


class Borrow2T(_Borrow):
    name = "ECF+copy+borrow2t"
    borrow_mss = 2.0
    trigger = 0.5


_sched.SCHEDULERS["ecf_copy_b2"] = Borrow2
_sched.SCHEDULERS["ecf_copy_b4"] = Borrow4
_sched.SCHEDULERS["ecf_copy_b2t"] = Borrow2T

CELLS = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
         ("recovery", None), ("tri", None), ("asym", None),
         ("wifi_int", 6000.0)]

SCHEDS = ["ecf_copy", "ecf_copy_b2", "ecf_copy_b4", "ecf_copy_b2t"]


def main():
    seeds = list(range(1000, 1008))
    print("%-14s %-20s %8s %8s %9s %8s %7s" % (
        "scen", "sched", "miss%", "p99", "objmiss%", "redun%", "waste%"))
    for scen, rate in CELLS:
        for sched in SCHEDS:
            ms = []
            for seed in seeds:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                ms.append(run_one(scen, sched, seed, **kw))
            tag = scen + ("" if rate is None else "@%d" % rate)
            print("%-14s %-20s %8.3f %8.1f %9.3f %8.3f %7.3f" % (
                tag, sched,
                100 * st.mean(x["lat_miss_ratio"] for x in ms),
                st.mean(x["lat_p99_ms"] for x in ms),
                100 * st.mean(x["obj_miss_ratio"] for x in ms),
                100 * st.mean(x["redun_ratio"] for x in ms),
                100 * st.mean(x["waste_ratio"] for x in ms)))
        print()


if __name__ == "__main__":
    main()
