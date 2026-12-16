import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mpquic.sim import run_one
DATA = os.path.join(os.path.dirname(HERE), "data", "processed")
rows = []
for seed in range(1000, 1016):
    r = run_one("mixed", "trident_tax", seed, duration=32.0, warmup=3.0, trace=False)
    rows.append({"scenario":"mixed","scheduler":"trident_tax","seed":seed,
                 "lat_miss_ratio":r["lat_miss_ratio"],"lat_p99_ms":r["lat_p99_ms"],
                 "goodput_mbps":r["goodput_mbps"],"obj_miss_ratio":r["obj_miss_ratio"],
                 "redun_ratio":r["redun_ratio"]})
    print(seed, round(r["lat_miss_ratio"]*100,2), round(r["lat_p99_ms"],0))
doc = json.load(open(os.path.join(DATA, "extra.json"), encoding="utf-8"))
doc["mixed"] = doc["mixed"] + rows
json.dump(doc, open(os.path.join(DATA, "extra.json"), "w", encoding="utf-8"), indent=1)
print("merged trident_tax into extra.json")
