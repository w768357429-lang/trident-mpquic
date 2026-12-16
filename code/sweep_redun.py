"""Redundancy-cap sweep: miss ratio and overhead as the cap moves from 0
(no duplication, == TRIDENT-noRed) to 1 (duplicate every request).

Usage: python code/sweep_redun.py [--out data/processed/sweep_redun.json]
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

CAPS = [0.0, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.15, 1.0]
SEEDS = list(range(1000, 1016))
SCEN = ["mmwave", "wifi_int"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "sweep_redun.json"))
    args = ap.parse_args()
    rows = []
    for scen in SCEN:
        for cap in CAPS:
            got = []
            for seed in SEEDS:
                r = run_one(scen, "trident", seed, duration=32.0, warmup=3.0,
                            trace=False, redun_cap=cap)
                got.append(r)
                rows.append({"scenario": scen, "cap": cap, "seed": seed,
                             "lat_miss_ratio": r["lat_miss_ratio"],
                             "lat_p99_ms": r["lat_p99_ms"],
                             "redun_ratio": r["redun_ratio"],
                             "waste_ratio": r["waste_ratio"]})
            m = st.mean([g["lat_miss_ratio"] for g in got]) * 100
            o = st.mean([g["redun_ratio"] for g in got]) * 100
            p = st.mean([g["lat_p99_ms"] for g in got])
            print(f"{scen:8s} cap={cap*100:6.2f}%  miss={m:5.2f}%  "
                  f"p99={p:6.1f}ms  overhead={o:5.2f}%", flush=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=1)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
