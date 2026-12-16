"""Run the Peekaboo-style discounted-UCB baseline on the seven main scenarios."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

SEEDS = list(range(1000, 1016))
SCEN = ["homog", "asym", "mmwave", "wifi_int", "delay_atk", "recovery", "trace"]
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]

rows = []
for scen in SCEN:
    for seed in SEEDS:
        r = run_one(scen, "ucb", seed, duration=32.0, warmup=3.0, trace=False)
        d = {"scenario": scen, "scheduler": "UCB-bandit", "seed": seed}
        d.update({k: r[k] for k in FIELDS})
        rows.append(d)
        print(scen, seed, round(r["lat_miss_ratio"] * 100, 2),
              round(r["lat_p99_ms"], 0), flush=True)

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "processed", "ucb.json")
with open(out, "w", encoding="utf-8") as fh:
    json.dump({"runs": rows}, fh, indent=1)
print("wrote", out, len(rows), "runs")
