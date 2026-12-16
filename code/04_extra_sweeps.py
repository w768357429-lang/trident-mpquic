"""Step 4 (optional): redundancy-cap, request-rate and gated-copy sweeps.

Runtime is roughly 30-60 minutes.  The archived outputs are already in
data/processed; this step regenerates them.
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ap = argparse.ArgumentParser()
ap.add_argument("--only", default="rate", choices=["rate", "cap", "gated", "all"])
a = ap.parse_args()
scripts = []
if a.only in ("rate", "all"):
    scripts.append("run_extra2.py")
if a.only in ("cap", "all"):
    scripts.append("sweep_redun.py")
if a.only in ("gated", "all"):
    scripts.append("compare_gated.py")
for s in scripts:
    print("+", s)
    subprocess.check_call([sys.executable, os.path.join(HERE, s)], cwd=ROOT)
