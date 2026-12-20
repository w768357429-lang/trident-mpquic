"""Held-out detector-threshold check on the blocked scenario (mmWave).

Repeats the five theta settings of the detector table at the default
h=35 ms, and the h sweep (15 and 70 ms) at the default theta pair, on
eight held-out seeds (2000-2007), matching the size of the original
exploratory sweep.  Shipped detector defaults (h=35 ms,
theta_deg/theta_out=0.25/0.45) are unchanged.

Run from the repository root:

    python code/run_heldout_detector_sweep.py --out data/processed/heldout_detector_sweep.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SCENARIO = "mmwave"
SEEDS = list(range(2000, 2008))
H_GRID = [0.015, 0.035, 0.070]
THETA_GRID = {
    "0.20/0.40": dict(theta_deg=0.20, theta_out=0.40),
    "0.25/0.45": dict(theta_deg=0.25, theta_out=0.45),
    "0.30/0.50": dict(theta_deg=0.30, theta_out=0.50),
    "0.40/0.60": dict(theta_deg=0.40, theta_out=0.60),
    "0.60/0.80": dict(theta_deg=0.60, theta_out=0.80),
}
FIELDS = ["lat_miss_ratio", "lat_p99_ms", "redun_ratio"]


def run_job(job):
    kind, sched, seed, h, theta_name, theta = job
    from mpquic.sim import run_one
    kw = {} if not theta else {"detector_kwargs": dict(h_cusum=h, **theta)}
    r = run_one(SCENARIO, sched, seed, **kw)
    rec = {"kind": kind, "scheduler": sched, "seed": seed, "h": h,
           "theta": theta_name}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "heldout_detector_sweep.json"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    jobs = []
    for sched in ("ecf", "ecf_copy", "trident"):
        for seed in SEEDS:
            jobs.append(("reference", sched, seed, None, None, None))
    for name, th in THETA_GRID.items():
        for seed in SEEDS:
            jobs.append(("sweep", "trident", seed, 0.035, name, th))
    for h in (0.015, 0.070):
        for seed in SEEDS:
            jobs.append(("sweep", "trident", seed, h, "0.25/0.45",
                         THETA_GRID["0.25/0.45"]))
    t0 = time.time()
    with Pool(args.workers) as pool:
        rows = pool.map(run_job, jobs)
    meta = {"scenario": SCENARIO, "seeds": SEEDS, "h_grid": H_GRID,
            "theta_grid": list(THETA_GRID), "duration": 32.0, "warmup": 3.0,
            "purpose": "held-out detector-threshold check; seeds disjoint from 1000-1015",
            "wall_total": round(time.time() - t0, 1)}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "rows": rows}, fh, indent=1)

    def agg(sel):
        v = [r for r in rows if sel(r)]
        return (100 * st.mean(r["lat_miss_ratio"] for r in v),
                st.mean(r["lat_p99_ms"] for r in v), len(v))

    print("=== held-out threshold check (mmwave, seeds 2000-2007) ===")
    for sched in ("ecf", "ecf_copy", "trident"):
        m, p, n = agg(lambda r, s=sched: r["kind"] == "reference" and r["scheduler"] == s)
        print(f"{sched:9s} miss {m:5.2f}%  p99 {p:6.1f} ms  n={n}")
    for name in THETA_GRID:
        m, p, n = agg(lambda r, nm=name: r["kind"] == "sweep" and r["h"] == 0.035 and r["theta"] == nm)
        print(f"theta={name:9s} h=35ms  miss {m:5.2f}%  p99 {p:6.1f} ms  n={n}")
    for h in (0.015, 0.070):
        m, p, n = agg(lambda r, hh=h: r["kind"] == "sweep" and r["h"] == hh and r["theta"] == "0.25/0.45")
        print(f"theta=0.25/0.45 h={h*1000:3.0f}ms  miss {m:5.2f}%  p99 {p:6.1f} ms  n={n}")
    print(f"wrote {args.out}: {len(rows)} runs in {meta['wall_total']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())