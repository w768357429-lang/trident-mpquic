"""Shaping relay: 127.0.0.3:4443 -> 127.0.0.1:4444.

Environment variables:
  PQ_PERIOD  period between stalls in seconds (default 4.0)
  PQ_DUR     stall duration in seconds (default 0.30)
  PQ_DELAY   extra one-way delay during a stall in seconds (default 0.060)
  PQ_LOSS    loss probability during a stall (default 0.0)
  PQ_OUT     window log path (default windows.jsonl, CLOCK_MONOTONIC ms)
"""
import asyncio
import json
import os
import random
import time

LISTEN = ("127.0.0.3", 4443)
UPSTREAM = ("127.0.0.1", 4444)
PERIOD = float(os.environ.get("PQ_PERIOD", 4.0))
DUR = float(os.environ.get("PQ_DUR", 0.30))
DELAY = float(os.environ.get("PQ_DELAY", 0.060))
LOSS = float(os.environ.get("PQ_LOSS", 0.0))
OUT = os.environ.get("PQ_OUT", "windows.jsonl")

rng = random.Random(20261213)
T0 = time.monotonic()
log = open(OUT, "w", buffering=1)


def now_ms():
    return round(time.monotonic() * 1000.0, 1)


def impaired():
    return (time.monotonic() - T0) % PERIOD < DUR


class Sink(asyncio.DatagramProtocol):
    def __init__(self, on_pkt, tag):
        self.on_pkt = on_pkt
        self.tag = tag

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.on_pkt(self.tag, data, addr)


class Relay:
    up = None
    down = None
    client = None

    def on_pkt(self, tag, data, addr):
        from_up = tag == "up"
        if not from_up:
            self.client = addr
        if impaired():
            if rng.random() < LOSS:
                return
            asyncio.get_event_loop().call_later(DELAY, self.fwd, from_up, data)
        else:
            self.fwd(from_up, data)

    def fwd(self, from_up, data):
        if from_up:
            if self.client is not None:
                self.down.sendto(data, self.client)
        else:
            self.up.sendto(data, UPSTREAM)


async def main():
    loop = asyncio.get_running_loop()
    relay = Relay()
    relay.down, _ = await loop.create_datagram_endpoint(
        lambda: Sink(relay.on_pkt, "down"), local_addr=LISTEN)
    relay.up, _ = await loop.create_datagram_endpoint(
        lambda: Sink(relay.on_pkt, "up"), local_addr=("127.0.0.1", 0))
    print("relay up", LISTEN, "->", UPSTREAM, "period", PERIOD, "dur", DUR,
          "delay", DELAY, "loss", LOSS, "t0_ms", now_ms(), flush=True)
    prev = False
    while True:
        cur = impaired()
        if cur != prev:
            log.write(json.dumps({"t_ms": now_ms(), "impaired": cur}) + "\n")
            prev = cur
        await asyncio.sleep(0.005)


if __name__ == "__main__":
    asyncio.run(main())