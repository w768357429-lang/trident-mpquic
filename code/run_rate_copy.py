"""Rate sweep for the minimal policy (ECF+copy) on the mmWave scenario.

Mirrors code/run_extra2.py's rate block so the figure can plot the minimal
policy next to TRIDENT and ECF on the same rates and seeds.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

RATES = [40.0, 120.0, 400.0, 1200.0, 2000.0, 3000.0, 4000.0, 6000.0]
SEEDS = list(range(1000, 1016))
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "rate_copy.json"))
    args = ap.parse_args()
    done = {}
    if os.path.exists(args.out):
        for r in json.load(open(args.out, encoding="utf-8"))["rows"]:
            done[(r["scenario"], r["lat_rate"], r["scheduler"], r["seed"])] = r
    rows = list(done.values())
    for scen in ("mmwave",):
        for rate in RATES:
            for seed in SEEDS:
                key = (scen, rate, "ecf_copy", seed)
                if key in done:
                    continue
                r = run_one(scen, "ecf_copy", seed, duration=32.0, warmup=3.0,
                            trace=False, lat_rate=rate)
                rec = {"scenario": scen, "scheduler": "ecf_copy",
                       "seed": seed, "lat_rate": rate}
                for k in FIELDS:
                    rec[k] = r[k]
                rows.append(rec)
                print(f"RATE {scen} {rate:6.0f} ecf_copy {seed} "
                      f"miss={r['lat_miss_ratio']*100:.2f}% "
                      f"red={r['redun_ratio']*100:5.2f}%", flush=True)
                json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"),
                          indent=1)
    print("wrote", args.out, len(rows), "rows")


if __name__ == "__main__":
    main()
