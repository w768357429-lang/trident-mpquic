"""Replay four independent Lumos5G 60 s walking segments.

Run from the repository root:
    python code/run_trace_multi.py
"""
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mpquic import model  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, ".."))
SEGMENTS = os.path.join(ROOT, "experiments", "traces", "lumos5g_multi", "segments.json")
OUT = os.path.join(ROOT, "data", "trace_multi.json")
SEEDS = list(range(1000, 1016))
SCHED = ["ecf", "ecf_copy", "trident", "minrtt"]


def repo_path(path):
    """Resolve a path from segments.json relative to the repository root."""
    if os.path.isabs(path):
        return path
    return os.path.join(ROOT, path.replace("/", os.sep))


with open(SEGMENTS, encoding="utf-8") as fh:
    META = json.load(fh)["segments"]

for seg in META:
    trace_file = repo_path(seg["file"])
    if not os.path.exists(trace_file):
        raise FileNotFoundError(f"segment trace not found: {seg['file']}")

sc = model.SCENARIOS["mmwave_trace"]
event = sc.paths[2].event

rows = []
t0 = time.time()
for seg in META:
    event["path"] = repo_path(seg["file"])
    event["scale"] = seg["scale_to_60mbps"]
    for sch in SCHED:
        for seed in SEEDS:
            r = run_one("mmwave_trace", sch, seed, log_requests=True)
            st = r.get("req_stats") or {}
            rows.append({
                "trace": seg["trace"], "start_s": seg["start_s"], "scheduler": sch, "seed": seed,
                "lat_miss_ratio": r["lat_miss_ratio"], "lat_p99_ms": r["lat_p99_ms"],
                "obj_miss_ratio": r["obj_miss_ratio"], "obj_p99_ms": r["obj_p99_ms"],
                "redun_ratio": r["redun_ratio"], "goodput_mbps": r["goodput_mbps"],
                "req_n": st.get("req_n"), "exposed_n": st.get("exposed_n"),
                "exposed_miss_ratio": st.get("exposed_miss_ratio"),
            })
        print(seg["trace"], sch, "done", round(time.time() - t0, 1), flush=True)

# Aggregate: mean over seeds, per trace and scheduler.
agg = {}
for seg in META:
    for sch in SCHED:
        rs = [r for r in rows if r["trace"] == seg["trace"] and r["scheduler"] == sch]
        agg[f"{seg['trace']}|{sch}"] = {
            "miss": statistics.mean(r["lat_miss_ratio"] for r in rs),
            "p99": statistics.mean(r["lat_p99_ms"] for r in rs),
            "obj_miss": statistics.mean(r["obj_miss_ratio"] for r in rs),
            "obj_p99": statistics.mean(r["obj_p99_ms"] for r in rs),
            "redun": statistics.mean(r["redun_ratio"] for r in rs),
            "goodput": statistics.mean(r["goodput_mbps"] for r in rs),
        }

with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    json.dump({"meta": {"seeds": SEEDS, "schedulers": SCHED, "segments": META,
                        "wall_s": round(time.time() - t0, 1)},
               "rows": rows, "agg": agg}, fh, indent=1)
    fh.write("\n")
print("wrote", OUT, "rows", len(rows))
print(json.dumps(agg, indent=1))