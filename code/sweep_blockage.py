"""Blockage-duration sweep on the simulator.

Periodic mmWave blockages use the topology and impairment schedule of the ns-3
driver (Wi-Fi 20 Mb/s / 15 ms + mmWave 60 Mb/s / 8 ms; blockages at 2 % rate,
gap 1.5-4.0 s, first at 0.8-1.1 s, no extra delay, no random loss).

    python code/sweep_blockage.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mpquic.model import PathSpec, Scenario  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

RANGES = [(0.05, 0.10), (0.10, 0.20), (0.15, 0.30), (0.20, 0.45), (0.30, 0.60)]
SEEDS = [1000, 1001, 1002]
SCHEDULERS = ["rr", "minrtt", "trident"]


def make_scen(lo: float, hi: float) -> Scenario:
    return Scenario(
        f"block_{lo:g}_{hi:g}",
        [PathSpec(name="wifi", rtt=0.015, bw=20e6, iid_loss=0.0, jitter_ms=0.0),
         PathSpec(name="mmwave", rtt=0.008, bw=60e6, iid_loss=0.0, jitter_ms=0.0,
                  event_series=[dict(kind="periodic_blockage", t0=2.0,
                                     dur=(lo, hi), gap=(1.5, 4.0),
                                     mult=0.02, delay=0.0)])],
        duration=12.0, warmup=4.0,
        desc=f"periodic mmWave blockages {lo:g}-{hi:g} s",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "processed", "sim_blockage_sweep.json"))
    args = ap.parse_args()

    runs = []
    for sched in SCHEDULERS:
        for seed in SEEDS:
            for lo, hi in RANGES:
                sc = make_scen(lo, hi)
                r = run_one(sc.name, sched, seed, scenario=sc)
                runs.append({
                    "sched": sched, "seed": seed, "dur_lo": lo, "dur_hi": hi,
                    "miss_pct": 100.0 * r["lat_miss_ratio"],
                    "obj_miss_pct": 100.0 * r["obj_miss_ratio"],
                    "p99_ms": r["lat_p99_ms"], "p50_ms": r.get("lat_p50_ms"),
                    "goodput_mbps": r["goodput_mbps"],
                    "waste_pct": 100.0 * r["waste_ratio"],
                })
                print(f"{sched:8s} seed={seed} dur={lo:g}-{hi:g} "
                      f"miss={100.0 * r['lat_miss_ratio']:6.2f}% "
                      f"p99={r['lat_p99_ms']:8.1f}ms gp={r['goodput_mbps']:5.1f}",
                      flush=True)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": {"ranges": RANGES, "seeds": SEEDS,
                            "schedulers": SCHEDULERS, "duration": 12.0,
                            "warmup": 4.0}, "runs": runs}, fh, indent=1)
    print("wrote", args.out, len(runs), "runs")


if __name__ == "__main__":
    main()
