"""Ground-truth copy gate arm on the seven main scenarios.

ECF ranks the path; the copy is sent only when a zero-latency ground-truth
detector reports the chosen path impaired at the sending instant.  A request
sent while the chosen path is healthy is not copied.  This is the clean test
of the gate itself, with no TRIDENT state, class routing or probe logic.

Run from the repository root:

    python code/run_oracle_gate.py --out data/processed/oracle_gate.json --seeds 16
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

SCENARIOS = ["homog", "asym", "mmwave", "wifi_int", "delay_atk", "recovery", "trace"]
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def run_job(job):
    scen, seed = job
    from mpquic.sim import run_one
    r = run_one(scen, "ecf_oracle", seed, oracle_detector=True)
    rec = {"scenario": scen, "scheduler": "ecf_oracle", "seed": seed}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "oracle_gate.json"))
    ap.add_argument("--seeds", type=int, default=16)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    seeds = list(range(1000, 1000 + args.seeds))
    jobs = [(s, seed) for s in SCENARIOS for seed in seeds]
    t0 = time.time()
    with Pool(args.workers) as pool:
        rows = pool.map(run_job, jobs)
    rows.sort(key=lambda r: (SCENARIOS.index(r["scenario"]), r["seed"]))
    meta = dict(scenarios=SCENARIOS, seeds=seeds, duration=32.0, warmup=3.0,
                wall_total=round(time.time() - t0, 1),
                detector="ground-truth state, zero latency, copy gate only",
                state_rule="outage <=10% true rate; degraded <60% or added delay >50ms")
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "rows": rows}, fh, indent=1)
    print(f"wrote {args.out}: {len(rows)} runs in {meta['wall_total']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())