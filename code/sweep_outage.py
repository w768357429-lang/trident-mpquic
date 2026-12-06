"""A) Symptom-curve sweep on the paper simulator: single outage, varying duration.

Same topology and impairment schedule as the ns-3 run
(experiments/ns3_outage_sweep.jsonl): Wi-Fi 20 Mb/s / 15 ms + mmWave 60 Mb/s /
8 ms, one outage of the mmWave path at t0 = 5 s with multiplier 0.02, duration
swept.  Random loss is disabled so the only loss source is the outage itself,
matching the ns-3 point-to-point links.

    python code/sweep_outage.py --out experiments/sim_outage_sweep.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic.model import PathSpec, Scenario  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

DURS = [0.1, 0.2, 0.35, 0.5, 0.75]
SEEDS = [1000, 1001, 1002]
SCHEDULERS = ["rr", "minrtt", "trident"]


def make_scen(dur: float) -> Scenario:
    return Scenario(
        f"outage_{dur:g}",
        [PathSpec(name="wifi", rtt=0.015, bw=20e6, iid_loss=0.0, jitter_ms=0.0),
         PathSpec(name="mmwave", rtt=0.008, bw=60e6, iid_loss=0.0, jitter_ms=0.0,
                  event=dict(kind="outage", t0=5.0, dur=dur, mult=0.02))],
        duration=12.0, warmup=4.0,
        desc="single mmWave outage at t=5 s",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiments/sim_outage_sweep.json")
    args = ap.parse_args()

    runs = []
    for sched in SCHEDULERS:
        for seed in SEEDS:
            for dur in DURS:
                sc = make_scen(dur)
                r = run_one(sc.name, sched, seed, scenario=sc)
                runs.append({
                    "sched": sched, "seed": seed, "outage_dur": dur,
                    "miss_pct": 100.0 * r["lat_miss_ratio"],
                    "obj_miss_pct": 100.0 * r["obj_miss_ratio"],
                    "p99_ms": r["lat_p99_ms"], "p50_ms": r.get("lat_p50_ms"),
                    "goodput_mbps": r["goodput_mbps"],
                    "waste_pct": 100.0 * r["waste_ratio"],
                })
                print(f"{sched:8s} seed={seed} dur={dur:<5} "
                      f"miss={100.0 * r['lat_miss_ratio']:6.2f}% "
                      f"p99={r['lat_p99_ms']:8.1f}ms gp={r['goodput_mbps']:5.1f}",
                      flush=True)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": {"durs": DURS, "seeds": SEEDS, "schedulers": SCHEDULERS,
                            "t0": 5.0, "mult": 0.02, "duration": 12.0, "warmup": 4.0,
                            "demand_mbps": None},
                   "runs": runs}, fh, indent=1)
    print("wrote", args.out, len(runs), "runs")


if __name__ == "__main__":
    main()
