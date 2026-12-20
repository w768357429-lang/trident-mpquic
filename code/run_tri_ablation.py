"""Three-path state-machine diagnostic at 40 requests/s (16 seeds 1000-1015).

Runs TRIDENT, TRIDENT-noStateMachine and ECF+copy on the 'tri' topology
(Wi-Fi + LTE + mmWave) to isolate the source of the gate-versus-minimal gap.

Run from the repository root:

    python code/run_tri_ablation.py --out data/processed/tri_ablation.json
"""
from __future__ import annotations

import argparse, json, os, statistics as st, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SCHEDS = ["trident", "trident_nostate", "ecf_copy"]
SEEDS = list(range(1000, 1016))
RATE = 40.0
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "redun_ratio"]


def run_job(job):
    sched, seed = job
    from mpquic.sim import run_one
    r = run_one("tri", sched, seed, duration=32.0, warmup=3.0, trace=False,
                lat_rate=RATE)
    rec = {"scenario": "tri", "scheduler": sched, "seed": seed,
           "lat_rate": RATE}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "tri_ablation.json"))
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    t0 = time.time()
    jobs = [(s, seed) for s in SCHEDS for seed in SEEDS]
    with Pool(a.workers) as p:
        rows = p.map(run_job, jobs)
    rows.sort(key=lambda r: (SCHEDS.index(r["scheduler"]), r["seed"]))
    meta = {"scenario": "tri", "schedulers": SCHEDS, "seeds": SEEDS,
            "lat_rate": RATE, "purpose": "state-machine diagnostic for three-path deployment",
            "wall_seconds": round(time.time() - t0, 1)}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "rows": rows}, fh, indent=1)
    for s in SCHEDS:
        rr = [r for r in rows if r["scheduler"] == s]
        print(s, "miss %.3f%%  p99 %.1f ms  redun %.3f%%" % (
            100 * st.mean(r["lat_miss_ratio"] for r in rr),
            st.mean(r["lat_p99_ms"] for r in rr),
            100 * st.mean(r["redun_ratio"] for r in rr)))
    print("wrote", a.out, len(rows), "runs in", meta["wall_seconds"], "s")


if __name__ == "__main__":
    main()
