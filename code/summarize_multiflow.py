"""Summarise multi-flow runs with paired 95% intervals."""
from __future__ import annotations

import json
import math
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data", "processed")
T = 2.131449545559323  # t(15, 0.975)


def load(*files):
    rows = []
    for f in files:
        rows += json.load(open(os.path.join(DATA, f), encoding="utf-8"))["rows"]
    return rows


def main():
    rows = load("multiflow_oneflow.json", "multiflow_results.json")
    extra = load("multiflow_ablation.json")
    out = {"groups": {}, "paired": {}}

    def group(cfg, sched):
        return [r for r in rows
                if r["config"] == cfg and r["scheduler"].lower() == sched]

    for cfg in ["mf1_load40", "mf2_load50", "mf4_load50", "mf4_load100"]:
        for sched in ["minrtt", "ecf", "ecf+copy", "trident"]:
            rs = group(cfg, sched)
            if not rs:
                continue
            out["groups"][f"{cfg}|{sched}"] = {
                "n": len(rs),
                "miss": st.mean(r["lat_miss_ratio"] for r in rs),
                "miss_ci": T * st.stdev(r["lat_miss_ratio"] for r in rs) / math.sqrt(len(rs)),
                "p99": st.mean(r["lat_p99_ms"] for r in rs),
                "p99_ci": T * st.stdev(r["lat_p99_ms"] for r in rs) / math.sqrt(len(rs)),
                "redun": st.mean(r["redun_ratio"] for r in rs),
                "flow_miss": [st.mean(r["flow_miss"][i] for r in rs)
                              for i in range(len(rs[0]["flow_miss"]))],
            }
        for a, b in [("ecf+copy", "ecf"), ("trident", "ecf"),
                     ("ecf+copy", "trident")]:
            A, B = group(cfg, a), group(cfg, b)
            if not A or not B:
                continue
            for fld, scale in [("lat_miss_ratio", 100.0), ("lat_p99_ms", 1.0)]:
                dif = [x[fld] - y[fld] for x, y in zip(A, B)]
                m = st.mean(dif)
                h = T * st.stdev(dif) / math.sqrt(len(dif))
                out["paired"][f"{cfg}|{a}-{b}|{fld}"] = {
                    "mean": m * scale, "lo": (m - h) * scale,
                    "hi": (m + h) * scale,
                }
    for cfg in ["mf4_load50", "mf4_load100"]:
        for sched in ["trident-tominimal", "trident-nostatemachine"]:
            rs = [r for r in extra
                  if r["config"] == cfg and r["scheduler"].lower() == sched]
            out["groups"][f"{cfg}|{sched}"] = {
                "n": len(rs),
                "miss": st.mean(r["lat_miss_ratio"] for r in rs),
                "miss_ci": T * st.stdev(r["lat_miss_ratio"] for r in rs) / math.sqrt(len(rs)),
                "p99": st.mean(r["lat_p99_ms"] for r in rs),
                "p99_ci": T * st.stdev(r["lat_p99_ms"] for r in rs) / math.sqrt(len(rs)),
                "redun": st.mean(r["redun_ratio"] for r in rs),
            }
    json.dump(out, open(os.path.join(DATA, "multiflow_summary.json"), "w",
                        encoding="utf-8"), indent=1)
    for k, v in out["groups"].items():
        print(f"{k:28s} n={v['n']:2d} miss={100*v['miss']:5.2f}+/-{100*v['miss_ci']:4.2f} "
              f"p99={v['p99']:6.1f}+/-{v['p99_ci']:4.1f} red={100*v['redun']:4.2f}")
    print()
    for k, v in out["paired"].items():
        print(f"{k:50s} {v['mean']:+.2f} [{v['lo']:+.2f},{v['hi']:+.2f}]")


if __name__ == "__main__":
    main()
