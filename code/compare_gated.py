"""Compare unconditional vs gated request duplication (the Wi-Fi trade-off).

Usage: python code/compare_gated.py [--out data/processed/gated.json]
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

SCEN = ["mmwave", "wifi_int", "recovery", "delay_atk"]
VARIANTS = ["trident", "trident_gated"]
SEEDS = list(range(1000, 1016))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "gated.json"))
    args = ap.parse_args()
    rows = []
    for scen in SCEN:
        for v in VARIANTS:
            for seed in SEEDS:
                r = run_one(scen, v, seed, duration=32.0, warmup=3.0,
                            trace=False)
                rows.append({
                    "scenario": scen, "variant": v, "seed": seed,
                    "lat_miss_ratio": r["lat_miss_ratio"],
                    "lat_p99_ms": r["lat_p99_ms"],
                    "redun_ratio": r["redun_ratio"],
                    "goodput_mbps": r["goodput_mbps"],
                    "obj_miss_ratio": r["obj_miss_ratio"],
                })
                print(f"{scen:10s} {v:14s} seed={seed} "
                      f"miss={r['lat_miss_ratio']:.4f} "
                      f"p99={r['lat_p99_ms']:6.1f} red={r['redun_ratio']*100:.2f}%",
                      flush=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"scenarios": SCEN, "variants": VARIANTS, "seeds": SEEDS,
                   "rows": rows}, fh, indent=1)

    # paired summary
    T975 = {5: 2.571}
    print("\n=== paired (gated - unconditional) ===")
    for scen in SCEN:
        a = {r["seed"]: r for r in rows if r["scenario"] == scen and r["variant"] == "trident"}
        b = {r["seed"]: r for r in rows if r["scenario"] == scen and r["variant"] == "trident_gated"}
        for m in ["lat_miss_ratio", "lat_p99_ms", "redun_ratio", "goodput_mbps"]:
            d = [b[s][m] - a[s][m] for s in SEEDS]
            mean = statistics.mean(d)
            sd = statistics.stdev(d)
            lo = mean - T975[5] * sd / len(d) ** 0.5
            hi = mean + T975[5] * sd / len(d) ** 0.5
            print(f"  {scen:10s} {m:16s} {mean:+.4f} [{lo:+.4f},{hi:+.4f}]")
        print(f"  {scen:10s} mean miss: uncond={statistics.mean([a[s]['lat_miss_ratio'] for s in SEEDS])*100:.2f}% "
              f"gated={statistics.mean([b[s]['lat_miss_ratio'] for s in SEEDS])*100:.2f}%  "
              f"red: uncond={statistics.mean([a[s]['redun_ratio'] for s in SEEDS])*100:.2f}% "
              f"gated={statistics.mean([b[s]['redun_ratio'] for s in SEEDS])*100:.2f}%")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
