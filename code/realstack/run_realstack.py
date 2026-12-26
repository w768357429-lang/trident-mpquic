#!/usr/bin/env python3
"""Real-kernel-stack check of the blind-window copy effect.

Topology: setup_netns.sh creates
  path 0  10.10.0.x  RTT ~8 ms   60 Mbit/s   (impaired by drive.sh: 100% loss for 200 ms every 2 s)
  path 1  10.20.0.x  RTT ~40 ms  30 Mbit/s   (healthy)

Policies, driven by application RTT feedback only:
  single : send on the path with the lower smoothed RTT          (ECF-like)
  copy   : send on both paths unconditionally, first reply wins
  gated  : copy only inside a 250 ms alarm window raised after a late reply

The collapse is injected from outside (see drive.sh) so server and
client stay load-only.  One RESULT json line per run.
"""
from __future__ import annotations

import argparse
import json
import select
import socket
import statistics as st
import time

P0, P1 = ("10.10.0.2", 9000), ("10.20.0.2", 9000)
DEADLINE_MS = 100.0
RATE = 100.0
PAYLOAD = 64


def server(duration: float) -> None:
    socks = []
    for addr in (P0, P1):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(addr)
        s.setblocking(False)
        socks.append(s)
    end = time.time() + duration
    print("[server] ready", flush=True)
    while time.time() < end:
        r, _, _ = select.select(socks, [], [], 0.05)
        for s in r:
            try:
                data, peer = s.recvfrom(2048)
            except BlockingIOError:
                continue
            s.sendto(data, peer)
    print("[server] stop", flush=True)


def client(policy: str, duration: float) -> None:
    time.sleep(0.8)
    s0 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s1 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for s in (s0, s1):
        s.setblocking(False)

    srtt = [8.0, 40.0]
    pending: dict[int, dict] = {}
    lat: list[float] = []
    misses = 0
    seq = 0
    start = time.time()
    end = start + duration
    next_send = start
    alarm_until = 0.0
    interval = 1.0 / RATE

    while time.time() < end:
        now = time.time()
        if now >= next_send:
            seq += 1
            body = b"%08d" % seq + b"x" * (PAYLOAD - 8)
            best = 0 if srtt[0] <= srtt[1] else 1
            if policy == "single":
                paths = [best]
            elif policy == "copy":
                paths = [0, 1]
            else:
                paths = [best, 1 - best] if now < alarm_until else [best]
            for p in paths:
                try:
                    (s0 if p == 0 else s1).sendto(body, P0 if p == 0 else P1)
                except OSError:
                    pass
            pending[seq] = {"t0": now, "done": False}
            next_send += interval

        for p, sock in ((0, s0), (1, s1)):
            while True:
                try:
                    data, _ = sock.recvfrom(2048)
                except (BlockingIOError, InterruptedError):
                    break
                try:
                    sid = int(data[:8])
                except ValueError:
                    continue
                rec = pending.get(sid)
                if not rec or rec["done"]:
                    continue
                rec["done"] = True
                rtt = (time.time() - rec["t0"]) * 1000.0
                srtt[p] = 0.875 * srtt[p] + 0.125 * rtt
                if rtt <= DEADLINE_MS:
                    lat.append(rtt)
                else:
                    misses += 1
                    alarm_until = max(alarm_until, time.time() + 0.25)

        for sid in [k for k, v in pending.items()
                    if not v["done"] and (now - v["t0"]) * 1000 > DEADLINE_MS]:
            pending.pop(sid, None)
            misses += 1
            alarm_until = max(alarm_until, time.time() + 0.25)

    total = len(lat) + misses
    res = {"policy": policy, "requests": total, "miss": misses,
           "miss_pct": round(100.0 * misses / max(total, 1), 3),
           "p50_ms": round(st.median(lat), 1) if lat else None,
           "p99_ms": round(_pct(lat, 99), 1) if lat else None}
    print("RESULT " + json.dumps(res), flush=True)


def _pct(v: list[float], q: float) -> float:
    if not v:
        return 0.0
    s = sorted(v)
    i = max(0, min(len(s) - 1, int(round(q / 100.0 * (len(s) - 1)))))
    return s[i]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", choices=("client", "server"), required=True)
    ap.add_argument("--policy", default="copy", choices=("single", "copy", "gated"))
    ap.add_argument("--duration", type=float, default=30.0)
    a = ap.parse_args()
    if a.role == "server":
        server(a.duration)
    else:
        client(a.policy, a.duration)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
