"""Build 60 s Lumos5G segments for the four-segment trace replay.

Each segment is an independent walking trace with a deep throughput dip,
selected by a 60 s window whose minimum is <= 5 raw units and which recovers
within five samples.  Values are left in the raw Lumos5G unit; the simulator
scales each segment to a 60 Mb/s mean.

The generated CSV files and segments.json are already shipped under
experiments/traces/lumos5g_multi/.  To rebuild them, place the extracted
Lumos5G raw trace files (5g_trace_*) in experiments/traces/lumos5g/ and run:
    python code/make_multi_lumos.py
"""
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.join(REPO_ROOT, "experiments", "traces")
SRC = os.path.join(ROOT, "lumos5g")
OUT = os.path.join(ROOT, "lumos5g_multi")
REL_OUT = "experiments/traces/lumos5g_multi"

if not os.path.isdir(SRC):
    raise SystemExit(
        "raw Lumos5G traces not found at %s; place the extracted 5g_trace_* "
        "files there first" % os.path.relpath(SRC, REPO_ROOT)
    )
os.makedirs(OUT, exist_ok=True)

SEGS = [
    ("114_walking", 489),
    ("54_walking", 447),
    ("101_walking", 240),
    ("75_walking", 172),
]

meta = []
for name, start in SEGS:
    src = os.path.join(SRC, "5g_trace_" + name)
    with open(src, encoding="utf-8") as fh:
        vals = [float(line.split()[1]) for line in fh
                if len(line.split()) >= 2]
    w = vals[start:start + 60]
    assert len(w) == 60, (name, len(w))
    fname = name + "_s%d.csv" % start
    dst = os.path.join(OUT, fname)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        for i, v in enumerate(w):
            fh.write("%d,%.3f\n" % (i, v))
    mean = statistics.mean(w)
    meta.append({
        "trace": name, "start_s": start, "file": REL_OUT + "/" + fname,
        "n": len(w), "mean_raw": mean, "min_raw": min(w), "max_raw": max(w),
        "zeros": sum(1 for v in w if v == 0.0),
        "scale_to_60mbps": 60.0 / mean,
        "prefix": [round(v, 1) for v in w[:12]],
    })

with open(os.path.join(OUT, "segments.json"), "w", encoding="utf-8", newline="\n") as fh:
    json.dump({"segments": meta}, fh, indent=1)
    fh.write("\n")
print(json.dumps(meta, indent=1))