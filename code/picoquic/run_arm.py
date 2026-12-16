"""Run one picoquic arm: a sequence of single-request connections.

Usage:
  python3 run_arm.py <arm> <n_runs> <sleep_s> <out.jsonl>

Arms:
  healthy                single path, direct to the server
  shaped                 single path through the shaping relay
  multi                  multipath with the primary path shaped
  multi_shaped_primary   multipath with the shaped path as primary and a
                         healthy secondary path
"""
import json
import re
import subprocess
import sys
import time

BIN = "build/picoquicdemo"
CERT = "c2.pem"
SNI = "test.example.com"
FILE = "0:/small.bin;"

ARM = sys.argv[1]
N = int(sys.argv[2])
GAP = float(sys.argv[3])
OUT = sys.argv[4]

if ARM == "healthy":
    target = ("127.0.0.1", "4444")
    extra = []
elif ARM == "shaped":
    target = ("127.0.0.3", "4443")
    extra = []
elif ARM == "multi":
    target = ("127.0.0.1", "4444")
    extra = ["-M", "-A", "127.0.0.2/0/127.0.0.3"]
elif ARM == "multi_shaped_primary":
    target = ("127.0.0.3", "4443")
    extra = ["-M", "-A", "127.0.0.2/0/127.0.0.1"]
else:
    raise SystemExit("unknown arm")

PAT = re.compile(r"T(\d+\.\d) Opening stream|T(\d+\.\d) Stream \d+ ended")

recs = []
for i in range(N):
    cmd = [BIN, "-n", SNI, "-t", CERT, "-o", "/tmp/out"] + extra + [target[0], target[1], FILE]
    t_wall = time.monotonic()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        out = p.stdout
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or ""), -99
    opened = ended = None
    for line in out.splitlines():
        m = PAT.search(line)
        if not m:
            continue
        if m.group(1):
            opened = float(m.group(1))
        elif m.group(2):
            ended = float(m.group(2))
    rec = {"i": i, "rc": rc, "t_spawn": round(t_wall * 1000, 1)}
    if opened is not None:
        rec["t_open"] = opened
    if ended is not None:
        rec["t_end"] = ended
        rec["lat_ms"] = round(ended - opened, 2)
    recs.append(rec)
    if i % 10 == 0:
        print(i, rec, flush=True)
    time.sleep(GAP)

with open(OUT, "w") as f:
    for r in recs:
        f.write(json.dumps(r) + "\n")

ok = [r for r in recs if "lat_ms" in r]
print("arm", ARM, "runs", N, "ok", len(ok),
      "fail", len(recs) - len(ok),
      "p50", sorted(r["lat_ms"] for r in ok)[len(ok) // 2] if ok else None,
      "max", max((r["lat_ms"] for r in ok), default=None))