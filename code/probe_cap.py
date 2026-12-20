"""Probe: does a shallow per-path queue for bulk traffic restore request slack?

EcfCopyCap = ECF ranking + unconditional request copy + a bulk in-flight cap
of one BDP plus a small allowance on every path.  The cap is what the
diagnosis points at: on wifi_int the median queue in front of a request is
already 10 ms and the tail is 67 ms out of a 100 ms budget.
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic import sched as _sched  # noqa: E402
from mpquic.detect import HEALTHY  # noqa: E402
from mpquic.sched import EcfCopy  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

MSS = 1200.0


class EcfCopyCap(EcfCopy):
    name = "ECF+copy+cap"

    def __init__(self, q_target: float = 0.010):
        super().__init__()
        self.q_target = q_target

    def _cap(self, ctx, i):
        st_ = ctx.stats[i]
        if st_.rate.slow is None:
            return float("inf")
        rate = max(st_.deliver_rate, 1e3)
        return max(4.0 * MSS, rate * (st_.min_rtt + self.q_target))

    def select(self, ctx, pkt, avail):
        if pkt.flow == "obj":
            roomy = [i for i in avail
                     if ctx.bulk_inflight(i) + pkt.size <= self._cap(ctx, i)]
            avail = roomy or avail
        return super().select(ctx, pkt, avail)


_sched.SCHEDULERS["ecf_copy_cap"] = EcfCopyCap

SCEN = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
        ("recovery", None), ("tri", None), ("asym", None),
        ("wifi_int", 6000.0), ("mmwave", 6000.0)]


def main():
    seeds = [1000, 1001, 1002, 1003]
    print("%-12s %-14s %8s %8s %9s %8s %8s" % (
        "scen", "sched", "miss%", "p99", "objmiss%", "goodput", "qw_p50"))
    for scen, rate in SCEN:
        for sched in ["ecf_copy", "ecf_copy_cap"]:
            ms, qw = [], []
            for seed in seeds:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                m = run_one(scen, sched, seed, **kw)
                ms.append(m)
                qw.append(m["lat_p50_ms"])
            tag = scen + ("" if rate is None else "@%d" % rate)
            print("%-12s %-14s %8.3f %8.1f %9.3f %8.2f %8.1f" % (
                tag, sched,
                100 * st.mean(x["lat_miss_ratio"] for x in ms),
                st.mean(x["lat_p99_ms"] for x in ms),
                100 * st.mean(x["obj_miss_ratio"] for x in ms),
                st.mean(x["goodput_mbps"] for x in ms),
                st.mean(x["lat_p50_ms"] for x in ms)))
        print()


if __name__ == "__main__":
    main()
