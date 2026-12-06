"""Step 0: materialise the run grid (data/raw/config.json) from the scenario code.

The simulator is deterministic: this config is the only "raw" input the sweep
needs, together with the scenario definitions in mpquic/model.py.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from mpquic.model import SCENARIOS  # noqa: E402

cfg_path = os.path.join(ROOT, "data", "raw", "config.json")
if os.path.isfile(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
else:
    cfg = {
        "scenarios": [s for s in ("homog", "asym", "mmwave", "wifi_int",
                                  "delay_atk", "recovery", "trace") if s in SCENARIOS],
        "schedulers": ["minrtt", "rr", "blest", "ecf", "ecf2ts", "trident"],
        "ablations": {"scenarios": ["mmwave", "wifi_int", "recovery"],
                      "schedulers": ["trident_nored", "trident_noguard",
                                     "trident_nostate", "trident_nostateless"]},
        "seeds": list(range(1000, 1016)),
        "duration": 32.0,
        "warmup": 3.0,
    }
    os.makedirs(os.path.join(ROOT, "data", "raw"), exist_ok=True)
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), indent=2)
print("scenarios:", ", ".join(cfg["scenarios"]))
print("seeds: %d..%d" % (cfg["seeds"][0], cfg["seeds"][-1]))
print("wrote", cfg_path)
