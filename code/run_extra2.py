"""Three-path scenario and request-rate sweep.

1) three-path scenario `tri` for all seven schedulers;
2) request-rate sweep from 40 to 6000 requests/s.

Usage: python code/run_extra2.py [--out data/processed/extra2.json]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

SCHEDS = ["minrtt", "rr", "blest", "ecf", "ecf2ts", "thompson", "trident"]
SEEDS = list(range(1000, 1016))
RATES = [40.0, 120.0, 400.0, 1200.0, 2000.0, 3000.0, 4000.0, 6000.0]
RATE_SCENARIOS = ["mmwave", "wifi_int"]
RATE_SCHEDS = ["ecf", "trident"]

FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def rec(scen, sched, seed, lat_rate, r):
    d = {"scenario": scen, "scheduler": sched, "seed": seed,
         "lat_rate": lat_rate}
    for k in FIELDS:
        d[k] = r[k]
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "extra2.json"))
    args = ap.parse_args()
    out = {"tri": [], "rate": []}
    for sched in SCHEDS:
        for seed in SEEDS:
            r = run_one("tri", sched, seed, duration=32.0, warmup=3.0,
                        trace=False)
            out["tri"].append(rec("tri", sched, seed, 40.0, r))
            print(f"TRI {sched:8s} {seed} miss={r['lat_miss_ratio']:.4f} "
                  f"p99={r['lat_p99_ms']:6.1f} red={r['redun_ratio']*100:.2f}%",
                  flush=True)
    for scen in RATE_SCENARIOS:
        for rate in RATES:
            for sched in RATE_SCHEDS:
                for seed in SEEDS:
                    r = run_one(scen, sched, seed, duration=32.0, warmup=3.0,
                                trace=False, lat_rate=rate)
                    out["rate"].append(rec(scen, sched, seed, rate, r))
                    print(f"RATE {scen:8s} {rate:6.0f} {sched:8s} {seed} "
                          f"miss={r['lat_miss_ratio']:.4f} "
                          f"red={r['redun_ratio']*100:5.2f}%", flush=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
