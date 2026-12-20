"""Held-out check on the blocked scenario (mmWave blockages).

Runs the eight arms of the blocked-scenario comparison on sixteen seeds
(2000-2015) that are disjoint from the development/main seeds (1000-1015).
All scheduler and detector defaults are left at their shipped values.

Run from the repository root:

    python code/run_heldout_blocked.py --out data/processed/heldout_blocked.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SCENARIO = "mmwave"
SCHEDULERS = ["minrtt", "rr", "blest", "ecf", "ecf2ts", "ucb", "ecf_copy", "trident"]
SEEDS = list(range(2000, 2016))
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def run_job(job):
    sched, seed = job
    from mpquic.sim import run_one
    r = run_one(SCENARIO, sched, seed, duration=32.0, warmup=3.0)
    rec = {"scenario": SCENARIO, "scheduler": sched, "seed": seed}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "heldout_blocked.json"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    jobs = [(s, seed) for s in SCHEDULERS for seed in SEEDS]
    t0 = time.time()
    with Pool(args.workers) as pool:
        rows = pool.map(run_job, jobs)
    rows.sort(key=lambda r: (SCHEDULERS.index(r["scheduler"]), r["seed"]))
    meta = dict(scenario=SCENARIO, schedulers=SCHEDULERS, seeds=SEEDS,
                duration=32.0, warmup=3.0, wall_total=round(time.time() - t0, 1),
                purpose="held-out blocked-scenario check; seeds disjoint from 1000-1015",
                defaults="shipped defaults, not re-tuned on held-out seeds")
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "rows": rows}, fh, indent=1)
    print(f"wrote {args.out}: {len(rows)} runs in {meta['wall_total']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())