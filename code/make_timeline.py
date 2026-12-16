"""Regenerate data/processed/timeline.json for the mechanism-timeline figure."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.model import SCENARIOS
from mpquic.sim import Engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
scen = SCENARIOS["mmwave"]
eng = Engine(scen, seed=1000, sched_name="trident", duration=32.0,
             warmup=3.0, trace=True)
r = eng.run()
out = {"paths": [p.name for p in scen.paths], "tseries": r["tseries"]}
path = os.path.join(ROOT, "data", "processed", "timeline.json")
json.dump(out, open(path, "w", encoding="utf-8"), indent=1)
print("wrote", path, "rows", len(r["tseries"]))
