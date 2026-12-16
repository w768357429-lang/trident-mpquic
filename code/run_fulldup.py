"""Full-duplication baseline (ReMP/RAVEN-style, no class split, no budget)."""
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.sim import run_one  # noqa: E402

SEEDS = list(range(1000, 1016))
SCEN = ["mmwave", "wifi_int", "homog"]
rows = []
for scen in SCEN:
    for seed in SEEDS:
        r = run_one(scen, "trident_fulldup", seed, duration=32.0, warmup=3.0,
                    trace=False)
        rows.append(dict(scenario=scen, seed=seed, **{k: r[k] for k in
                    ("lat_miss_ratio", "lat_p99_ms", "goodput_mbps",
                     "redun_ratio", "obj_miss_ratio")}))
        print(scen, seed, round(r["lat_miss_ratio"] * 100, 2),
              round(r["lat_p99_ms"], 0), round(r["redun_ratio"] * 100, 1),
              flush=True)
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "processed", "fulldup.json")
json.dump({"rows": rows}, open(out, "w", encoding="utf-8"), indent=1)
for scen in SCEN:
    sel = [r for r in rows if r["scenario"] == scen]
    print(scen, "mean miss", round(st.mean(r["lat_miss_ratio"] for r in sel) * 100, 2),
          "p99", round(st.mean(r["lat_p99_ms"] for r in sel), 0),
          "red", round(st.mean(r["redun_ratio"] for r in sel) * 100, 1),
          "goodput", round(st.mean(r["goodput_mbps"] for r in sel), 1),
          "objmiss", round(st.mean(r["obj_miss_ratio"] for r in sel) * 100, 2))
