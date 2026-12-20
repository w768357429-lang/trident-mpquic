"""Probe 2b: 16-seed paired evaluation of the cwnd head-room variants."""
from __future__ import annotations

import json
import os
import statistics as st
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic import sched as _sched  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

from probe_headroom import EcfCopyHeadroom, EcfCopyHeadroom3  # noqa: E402,F401

T975 = {15: 2.131, 7: 2.365}

CELLS = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
         ("recovery", None), ("tri", None), ("asym", None),
         ("wifi_int", 6000.0), ("mmwave", 6000.0)]

SCHEDS = ["ecf", "ecf_copy", "ecf_copy_headroom", "ecf_copy_headroom3"]


def main():
    seeds = list(range(1000, 1016))
    rows = []
    for scen, rate in CELLS:
        for sched in SCHEDS:
            for seed in seeds:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                m = run_one(scen, sched, seed, **kw)
                m["scenario"] = scen
                m["rate"] = rate
                m["scheduler"] = sched
                m["seed"] = seed
                rows.append(m)
        tag = scen + ("" if rate is None else "@%d" % rate)
        print("done", tag, flush=True)

    out = Path(ROOT) / "data" / "processed" / "probe_headroom.json"
    out.write_text(json.dumps(rows), encoding="utf-8")
    print("wrote", out, len(rows), "rows")

    def vals(scen, rate, sched, key):
        return [r[key] for r in rows
                if r["scenario"] == scen and r["rate"] == rate
                and r["scheduler"] == sched]

    print("\n%-14s %-22s %8s %8s %9s %8s" % (
        "scen", "sched", "miss%", "p99", "objmiss%", "redun%"))
    for scen, rate in CELLS:
        tag = scen + ("" if rate is None else "@%d" % rate)
        for sched in SCHEDS:
            print("%-14s %-22s %8.3f %8.1f %9.3f %8.3f" % (
                tag, sched,
                100 * st.mean(vals(scen, rate, sched, "lat_miss_ratio")),
                st.mean(vals(scen, rate, sched, "lat_p99_ms")),
                100 * st.mean(vals(scen, rate, sched, "obj_miss_ratio")),
                100 * st.mean(vals(scen, rate, sched, "redun_ratio"))))
        print()

    def paired(a, b, key):
        xa, xb = vals(*a, key), vals(*b, key)
        d = [x - y for x, y in zip(xa, xb)]
        m = st.mean(d)
        sd = st.stdev(d)
        hw = T975[len(d) - 1] * sd / len(d) ** 0.5
        return m, hw

    print("paired copy+headroom3 vs copy (negative = better), 16 seeds")
    for scen, rate in CELLS:
        tag = scen + ("" if rate is None else "@%d" % rate)
        for key, unit in (("lat_miss_ratio", 100), ("lat_p99_ms", 1)):
            m, hw = paired((scen, rate, "ecf_copy_headroom3"),
                           (scen, rate, "ecf_copy"), key)
            sep = "SEP" if abs(m) > hw else "   "
            print("%-14s %-10s %+8.2f  [%+8.2f,%+8.2f]  %s" % (
                tag, key[:10], m * unit, (m - hw) * unit, (m + hw) * unit, sep))


if __name__ == "__main__":
    main()
