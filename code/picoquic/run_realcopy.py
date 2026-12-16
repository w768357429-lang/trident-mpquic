#!/usr/bin/env python3
"""Application-level duplicate request over one shaped path and one healthy path.

Each run starts one or two picoquicdemo clients with a single 256-byte GET:
  single : shaped path only (127.0.0.3:4443 via relay)
  copy   : shaped + healthy in parallel (127.0.0.1:4444 direct), first reply wins

Launches are phased against the relay's 4 s cycle (0.30 s stall, 60 ms added
one-way delay): half just inside a stall, half outside it.
"""
import argparse
import json
import re
import statistics as st
import subprocess
import time

BIN = "build/picoquicdemo"
CERT = "c2.pem"
SNI = "test.example.com"
SCEN = "0:/small.bin;"
PAT_OPEN = re.compile(r"T(\d+\.\d) Opening stream")
PAT_END = re.compile(r"T(\d+\.\d) Stream \d+ ended")


def run_client(target, port, extra=None, timeout=18):
    cmd = [BIN, "-n", SNI, "-t", CERT, "-D"] + (extra or []) + [target, str(port), SCEN]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = p.stdout
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "")
    opened = ended = None
    for line in out.splitlines():
        m = PAT_OPEN.search(line)
        if m:
            opened = float(m.group(1))
            continue
        m = PAT_END.search(line)
        if m:
            ended = float(m.group(1))
    return {"ok": opened is not None and ended is not None,
            "t_open": opened, "t_end": ended,
            "lat_ms": round(ended - opened, 2) if (opened and ended) else None}


def launch_pair():
    shaped = subprocess.Popen(
        [BIN, "-n", SNI, "-t", CERT, "-D", "127.0.0.3", "4443", SCEN],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    healthy = subprocess.Popen(
        [BIN, "-n", SNI, "-t", CERT, "-D", "127.0.0.1", "4444", SCEN],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return shaped, healthy


def parse_proc(p, timeout=18):
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
    opened = ended = None
    for line in out.splitlines():
        m = PAT_OPEN.search(line)
        if m:
            opened = float(m.group(1))
        m = PAT_END.search(line)
        if m:
            ended = float(m.group(1))
    return {"ok": opened is not None and ended is not None,
            "t_open": opened, "t_end": ended,
            "lat_ms": round(ended - opened, 2) if (opened and ended) else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--out", default="realcopy.json")
    ap.add_argument("--t0-ms", type=float, default=15599592.8)
    ap.add_argument("--period", type=float, default=4.0)
    ap.add_argument("--dur", type=float, default=0.30)
    a = ap.parse_args()

    rows = []
    for arm in ("single", "copy"):
        for k in range(a.runs):
            inside = k < a.runs // 2
            phase = 0.05 if inside else 2.0
            now_ms = time.monotonic() * 1000
            base_ms = a.t0_ms + ((now_ms - a.t0_ms) // (a.period * 1000) + 1) * a.period * 1000
            target_ms = base_ms + phase * 1000
            if target_ms < now_ms + 30:
                target_ms += a.period * 1000
            time.sleep(max(0, (target_ms - now_ms) / 1000))
            if arm == "single":
                r = run_client("127.0.0.3", 4443)
                rec = {"arm": arm, "i": k, "in_window": inside,
                       "shaped": r, "healthy": None,
                       "first": "shaped" if r["ok"] else None,
                       "lat_ms": r["lat_ms"]}
            else:
                sp, hp = launch_pair()
                rs = parse_proc(sp)
                rh = parse_proc(hp)
                first = None
                lat = None
                if rs["ok"] and (not rh["ok"] or rs["lat_ms"] <= rh["lat_ms"]):
                    first, lat = "shaped", rs["lat_ms"]
                elif rh["ok"]:
                    first, lat = "healthy", rh["lat_ms"]
                rec = {"arm": arm, "i": k, "in_window": inside,
                       "shaped": rs, "healthy": rh, "first": first, "lat_ms": lat}
            rows.append(rec)
            print(arm, k, rec, flush=True)

    json.dump({"rows": rows}, open(a.out, "w"), indent=1)
    for arm in ("single", "copy"):
        v = [r for r in rows if r["arm"] == arm and r["lat_ms"] is not None]
        inw = [r for r in v if r["in_window"]]
        print(arm, "n", len(v), "in_window", len(inw),
              "miss_in_window", sum(1 for r in inw if r["lat_ms"] > 100),
              "p50_in", st.median([r["lat_ms"] for r in inw]) if inw else None,
              "p50_out", st.median([r["lat_ms"] for r in v if not r["in_window"]]) if v else None)


if __name__ == "__main__":
    main()