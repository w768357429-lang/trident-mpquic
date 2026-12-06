"""Extra experiments for the revision:
  1) a light online learner (Thompson bandit) as a learned baseline on the
     seven main scenarios;
  2) the "mixed" scenario (capacity collapse + delay step on complementary
     paths), which is where the delay/capacity taxonomy should matter.

Usage: python run_extra.py --out ../experiments/extra.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

MAIN = ["homog", "asym", "mmwave", "wifi_int", "delay_atk", "recovery", "trace"]
MIXED = ["mixed"]
MIXED_SCHEDS = ["minrtt", "ecf", "ecf2ts", "thompson", "trident"]
SEEDS = list(range(1000, 1016))
FIELDS = ["lat_miss_ratio", "lat_p50_ms", "lat_p95_ms", "lat_p99_ms",
          "obj_miss_ratio", "obj_p99_ms", "goodput_mbps", "util",
          "redun_ratio", "waste_ratio", "retx_ratio"]


def run(scen, sched, seed):
    r = run_one(scen, sched, seed, duration=32.0, warmup=3.0, trace=False)
    rec = {"scenario": scen, "scheduler": sched, "seed": seed}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../experiments/extra.json")
    args = ap.parse_args()
    out = {"thompson_main": [], "mixed": []}
    for scen in MAIN:
        for seed in SEEDS:
            rec = run(scen, "thompson", seed)
            out["thompson_main"].append(rec)
            print(f"TS  {scen:10s} {seed} miss={rec['lat_miss_ratio']:.4f} "
                  f"p99={rec['lat_p99_ms']:6.1f}", flush=True)
    for scen in MIXED:
        for sched in MIXED_SCHEDS:
            for seed in SEEDS:
                rec = run(scen, sched, seed)
                out["mixed"].append(rec)
                print(f"MIX {scen:10s} {sched:14s} {seed} "
                      f"miss={rec['lat_miss_ratio']:.4f} "
                      f"gp={rec['goodput_mbps']:5.2f} "
                      f"objmiss={rec['obj_miss_ratio']:.3f}", flush=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
