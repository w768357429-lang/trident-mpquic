"""Step 1: run the main sweep (7 scenarios x 6 schedulers + 4 ablations, 16 seeds)."""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = os.path.join(ROOT, "data", "raw", "config.json")
ap = argparse.ArgumentParser()
ap.add_argument("--seeds", type=int, default=16)
ap.add_argument("--duration", type=float, default=32.0)
ap.add_argument("--warmup", type=float, default=3.0)
ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "results.json"))
ap.add_argument("--keep-sent-bins", action="store_true",
                help="also store per-bin sent-byte arrays in results.json")
ap.add_argument("--keep-trace", action="store_true",
                help="also keep tseries for reference runs")
a = ap.parse_args()
if os.path.isfile(CFG):
    import json
    cfg = json.load(open(CFG, encoding="utf-8"))
    a.seeds = max(a.seeds, len(cfg["seeds"]) if a.seeds == 16 else a.seeds)
cmd = [sys.executable, os.path.join(HERE, "run_experiments.py"),
       "--seeds", str(a.seeds), "--duration", str(a.duration),
       "--warmup", str(a.warmup), "--out", a.out]
if a.keep_sent_bins:
    cmd.append("--keep-sent-bins")
if a.keep_trace:
    cmd.append("--keep-trace")
print("+", " ".join(cmd))
sys.exit(subprocess.call(cmd))
