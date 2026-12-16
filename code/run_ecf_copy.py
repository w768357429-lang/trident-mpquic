"""Run the ECF+copy control on the headline scenarios (16 seeds)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from mpquic.sim import run_one  # noqa: E402

rows = []
for sc in ("mmwave", "tri", "wifi_int", "delay_atk", "recovery"):
    for seed in range(1000, 1016):
        r = run_one(sc, "ecf_copy", seed, duration=32.0, warmup=3.0)
        rows.append({k: r.get(k) for k in (
            "scenario", "scheduler", "seed", "lat_miss_ratio", "lat_p95_ms",
            "lat_p99_ms", "obj_miss_ratio", "goodput_mbps", "redun_ratio",
            "waste_ratio")})
        print(sc, seed, round(100 * r["lat_miss_ratio"], 2), flush=True)
out = os.path.join(ROOT, "data", "processed", "ecf_copy.json")
json.dump({"rows": rows}, open(out, "w", encoding="utf-8"), indent=1)
print("wrote", out, len(rows))
