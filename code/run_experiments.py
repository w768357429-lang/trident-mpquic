"""Experiment driver: scenarios x schedulers x seeds.

Usage::

    python code/run_experiments.py --out data/processed/results.json --seeds 16

Every run is a fresh deterministic simulation; the (scenario, seed) pair
determines the impairment realisation, so all schedulers see identical
channel conditions.  Results are written as one JSON document with a flat
list of per-run records.  It is formatted as indented multi-line JSON;
``sent_bins`` arrays are omitted unless ``--keep-sent-bins`` is passed, and
``deliv_bins`` is kept because ``analysis.py`` uses it for recovery time.
A scalar-only CSV summary is written alongside as ``<name>_runs_summary.csv``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic.sim import run_one  # noqa: E402
from json_io import compact_deliv_bins, write_results_json, write_runs_summary_csv  # noqa: E402

MAIN_SCENARIOS = ["homog", "asym", "mmwave", "wifi_int", "delay_atk", "recovery", "trace"]
MAIN_SCHEDULERS = ["minrtt", "rr", "blest", "ecf", "ecf2ts", "trident"]
ABL_SCENARIOS = ["mmwave", "wifi_int", "recovery"]
ABL_SCHEDULERS = ["trident_nored", "trident_noguard", "trident_nostate", "trident_nostateless"]

DURATION = 32.0
WARMUP = 3.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "results.json"))
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--duration", type=float, default=DURATION)
    ap.add_argument("--warmup", type=float, default=WARMUP)
    ap.add_argument("--keep-trace", action="store_true")
    ap.add_argument("--keep-sent-bins", action="store_true",
                    help="also store per-bin sent-byte arrays (not read by analysis scripts)")
    ap.add_argument("--csv-out", default=None,
                    help="path for the scalar summary CSV (default: alongside --out)")
    args = ap.parse_args()

    seeds = list(range(1000, 1000 + args.seeds))
    runs = []
    t_start = time.time()

    jobs = [(s, sch) for s in MAIN_SCENARIOS for sch in MAIN_SCHEDULERS]
    jobs += [(s, sch) for s in ABL_SCENARIOS for sch in ABL_SCHEDULERS]

    for scen, sched in jobs:
        for seed in seeds:
            trace = args.keep_trace and seed == seeds[0] and sched in (
                "trident", "ecf", "minrtt")
            t0 = time.time()
            r = run_one(scen, sched, seed, duration=args.duration,
                        warmup=args.warmup, trace=trace)
            rec = dict(r)
            if not trace:
                rec.pop("tseries", None)
            if not args.keep_sent_bins:
                rec.pop("sent_bins", None)
            rec = compact_deliv_bins(rec)
            rec["wall"] = round(time.time() - t0, 3)
            runs.append(rec)
            print(f"{scen:10s} {sched:16s} seed={seed} "
                  f"gp={r['goodput_mbps']:6.2f} latmiss={r['lat_miss_ratio']:.3f} "
                  f"objmiss={r['obj_miss_ratio']:.3f} "
                  f"p99={r['lat_p99_ms'] and round(r['lat_p99_ms'], 1)} "
                  f"waste={r['waste_ratio']:.3f} ({rec['wall']:.2f}s)",
                  flush=True)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    meta = {
        "duration": args.duration,
        "warmup": args.warmup,
        "seeds": seeds,
        "scenarios": MAIN_SCENARIOS,
        "schedulers": MAIN_SCHEDULERS,
        "ablations": {"scenarios": ABL_SCENARIOS,
                      "schedulers": ABL_SCHEDULERS},
        "wall_total": round(time.time() - t_start, 1),
    }
    write_results_json(args.out, {"meta": meta, "runs": runs})
    csv_out = args.csv_out or os.path.splitext(args.out)[0] + "_runs_summary.csv"
    write_runs_summary_csv(csv_out, runs)
    print(f"wrote {args.out} and {csv_out}: {len(runs)} runs in {meta['wall_total']}s")


if __name__ == "__main__":
    main()
