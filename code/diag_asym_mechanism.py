"""Why does the copy cost 1.1 points of request miss on a saturated link?

Compares TRIDENT with and without redundancy on `asym` and reports where the
extra load lands: per-path drops, retransmissions, buffer occupancy.  Writes
experiments/asym_mechanism.json so the sentence in Section 6.1 stays traceable.
"""
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpquic.model import SCENARIOS
from mpquic.sim import Engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = [1000, 1001, 1002, 1003, 1004, 1005]
scen = SCENARIOS["asym"]
KEYS = ["lat_miss_ratio", "lat_p99_ms", "obj_miss_ratio", "goodput_mbps",
        "redun_ratio", "waste_ratio", "retx_ratio", "dropped_queue"]

acc = {}
lost = {}
for sched in ("trident", "trident_nored"):
    vals = {k: [] for k in KEYS}
    per_path = []
    for seed in SEEDS:
        e = Engine(scen, seed=seed, sched_name=sched, duration=32.0, warmup=3.0,
                   trace=False)
        m = e.run()
        for k in KEYS:
            v = m.get(k)
            if isinstance(v, (int, float)):
                vals[k].append(v)
        per_path.append([s.lost_pkts for s in e.stats])
    acc[sched] = {k: st.mean(v) for k, v in vals.items()}
    lost[sched] = [st.mean(seed[i] for seed in per_path)
                   for i in range(len(per_path[0]))]

print(f"{'metric':18s} {'trident':>10s} {'noRed':>10s} {'delta':>9s}")
for k in KEYS:
    a, b = acc["trident"][k], acc["trident_nored"][k]
    scale = 100 if k in ("lat_miss_ratio", "obj_miss_ratio", "redun_ratio",
                         "waste_ratio", "retx_ratio") else 1
    print(f"{k:18s} {a*scale:10.3f} {b*scale:10.3f} {(a-b)*scale:+9.3f}")

print("\nper-path lost packets (mean over seeds):")
for sched in ("trident", "trident_nored"):
    print(f"  {sched:14s} " + "  ".join(
        f"path{i}={v:8.1f}" for i, v in enumerate(lost[sched])))

out = {
    "scenario": "asym",
    "seeds": SEEDS,
    "trident": dict(acc["trident"], lost=lost["trident"]),
    "nored": dict(acc["trident_nored"], lost=lost["trident_nored"]),
}
path = os.path.join(ROOT, "data", "processed", "asym_mechanism.json")
json.dump(out, open(path, "w", encoding="utf-8"), indent=1)
print("\nwrote", path)
