"""Mixed-impairment scope check (complementary impairment: one path loses capacity
while the other loses latency)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from mpquic.sim import run_one  # noqa: E402

SCENARIO = "mixed"
SCHEDULERS = ("trident", "ecf", "minrtt", "blest")
SEEDS = list(range(1000, 1016))

rows = []
for seed in SEEDS:
    for sch in SCHEDULERS:
        r = run_one(SCENARIO, sch, seed, duration=32.0, warmup=3.0)
        rows.append({k: r.get(k) for k in (
            "scenario", "scheduler", "seed", "lat_miss_ratio", "lat_p95_ms",
            "lat_p99_ms", "obj_miss_ratio", "obj_p99_ms", "goodput_mbps",
            "redun_ratio", "waste_ratio", "state_flips")})
        print(SCENARIO, sch, seed, round(100 * r["lat_miss_ratio"], 2), flush=True)

out = os.path.join(ROOT, "data", "processed", "mixed.json")
json.dump({"scenario": SCENARIO, "rows": rows}, open(out, "w", encoding="utf-8"), indent=1)
print("wrote", out, len(rows), "runs")
