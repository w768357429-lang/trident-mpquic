"""Probe 2: reserve congestion-window head-room for the request copy.

The diagnosis says 88-96 % of misses happen on the requests that saw only one
usable path; on wifi_int that is 41 % of all requests, because bulk has filled
the second path's congestion window.  bulk_inflight < cap never bound, so the
cap was measuring the wrong thing: what blocks the copy is cwnd, not BDP.

This variant keeps ``reserve`` bytes of cwnd free on every path for the
deadline class by refusing bulk beyond ``cwnd - reserve``.
"""
from __future__ import annotations

import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic import sched as _sched  # noqa: E402
from mpquic.sched import EcfCopy  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

MSS = 1200.0


class EcfCopyHeadroom(EcfCopy):
    name = "ECF+copy+headroom"

    def __init__(self, reserve_mss: float = 2.0):
        super().__init__()
        self.reserve_mss = reserve_mss

    def select(self, ctx, pkt, avail):
        if pkt.flow == "obj":
            reserve = self.reserve_mss * MSS
            roomy = [i for i in avail
                     if ctx.inflight_bytes[i] + pkt.size
                     <= max(4.0 * MSS, ctx.stats[i].cwnd - reserve)]
            avail = roomy or avail
        return super().select(ctx, pkt, avail)


class EcfCopyHeadroom3(EcfCopyHeadroom):
    name = "ECF+copy+headroom3"

    def __init__(self):
        super().__init__(reserve_mss=3.0)


_sched.SCHEDULERS["ecf_copy_headroom"] = EcfCopyHeadroom
_sched.SCHEDULERS["ecf_copy_headroom3"] = EcfCopyHeadroom3

CELLS = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
         ("recovery", None), ("tri", None), ("asym", None),
         ("wifi_int", 6000.0)]


def main():
    seeds = [1000, 1001, 1002, 1003]
    print("%-12s %-22s %8s %8s %9s %8s" % (
        "scen", "sched", "miss%", "p99", "objmiss%", "goodput"))
    for scen, rate in CELLS:
        for sched in ["ecf", "ecf_copy", "ecf_copy_headroom",
                      "ecf_copy_headroom3"]:
            ms = []
            for seed in seeds:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                ms.append(run_one(scen, sched, seed, **kw))
            tag = scen + ("" if rate is None else "@%d" % rate)
            print("%-12s %-22s %8.3f %8.1f %9.3f %8.2f" % (
                tag, sched,
                100 * st.mean(x["lat_miss_ratio"] for x in ms),
                st.mean(x["lat_p99_ms"] for x in ms),
                100 * st.mean(x["obj_miss_ratio"] for x in ms),
                st.mean(x["goodput_mbps"] for x in ms)))
        print()


if __name__ == "__main__":
    main()
