"""Path models and impairment scenarios.

Every scenario is defined as a list of :class:`PathSpec` objects plus a
duration.  Impairments are realised as time-indexed arrays on a fixed grid
(``DT`` seconds), so a given seed produces the *same* impairment realisation
for every scheduler that is later evaluated on it (paired comparison).

The three quantities a path exposes as a function of time are

* ``bw(t)``        -- instantaneously available bottleneck rate [bit/s]
* ``owd(t)``       -- one-way propagation delay [s] (base RTT/2 + injected)
* ``loss(t)``      -- whether a packet arriving at ``t`` is dropped

Randomness that must not depend on the scheduler (impairments, propagation
jitter, i.i.d. loss) is derived from time or from a packet identifier, never
from a scheduler-dependent draw sequence.
"""

from __future__ import annotations

import csv
import math
import os
import random
from dataclasses import dataclass, field
from typing import Optional

DT = 0.002  # impairment grid resolution [s]

TRACE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "data", "traces", "verizon_lte_short.csv",
)

MMWAVE_TRACE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "data", "traces", "lumos5g_mmwave.csv",
)


@dataclass
class PathSpec:
    """Static description of one access path."""

    name: str
    rtt: float                  # base RTT [s]
    bw: float                   # nominal bottleneck rate [bit/s]
    buffer_bdp: float = 1.5     # drop-tail buffer size in BDPs
    iid_loss: float = 0.001     # baseline independent loss probability
    ge: Optional[dict] = None   # Gilbert-Elliott burst-loss parameters
    jitter_ms: float = 1.0      # deterministic propagation jitter amplitude
    event: Optional[dict] = None  # one impairment event type (see below)
    event_series: list = field(default_factory=list)  # repeated events


@dataclass
class Scenario:
    name: str
    paths: list
    duration: float = 32.0
    warmup: float = 3.0
    demand_mbps: float = None
    desc: str = ""


class TimeSeries:
    """Impairment realisation for one path on a fixed time grid."""

    __slots__ = ("dt", "n", "bw_mult", "delay_add", "loss_bad", "spec", "seed")

    def __init__(self, spec: PathSpec, seed: int, duration: float):
        self.dt = DT
        self.n = int(math.ceil((duration + 2.0) / DT)) + 2
        self.spec = spec
        self.seed = seed
        self.bw_mult = [1.0] * self.n
        self.delay_add = [0.0] * self.n
        self.loss_bad = [False] * self.n
        self._build(seed)

    # ------------------------------------------------------------- helpers
    def _idx(self, t: float) -> int:
        i = int(t / self.dt)
        if i < 0:
            return 0
        return i if i < self.n else self.n - 1

    def _paint(self, t0: float, dur: float, mult=None, delay=None, loss=False):
        i0, i1 = self._idx(t0), min(self.n, self._idx(t0 + dur) + 1)
        if mult is not None:
            for i in range(i0, i1):
                self.bw_mult[i] = mult
        if delay is not None:
            for i in range(i0, i1):
                self.delay_add[i] += delay
        if loss:
            for i in range(i0, i1):
                self.loss_bad[i] = True

    # --------------------------------------------------------------- build
    def _build(self, seed: int) -> None:
        rng = random.Random(seed * 7919 + 13)
        # baseline Gilbert-Elliott bursts
        if self.spec.ge:
            p_gb = DT / self.spec.ge["mean_good"]
            p_bg = DT / self.spec.ge["mean_bad"]
            bad = False
            for i in range(self.n):
                if bad:
                    if rng.random() < p_bg:
                        bad = False
                else:
                    if rng.random() < p_gb:
                        bad = True
                self.loss_bad[i] = bad

        events = list(self.spec.event_series)
        if self.spec.event:
            events.append(self.spec.event)

        for ev in events:
            kind = ev["kind"]
            if kind == "periodic_blockage":
                # mmWave-style blockage: sharp capacity collapse + extra delay
                t = ev.get("t0", 0.7) + rng.uniform(0.0, ev.get("jitter", 0.3))
                while t < self.n * DT:
                    dur = rng.uniform(*ev["dur"])
                    self._paint(t, dur,
                                mult=ev.get("mult", 0.02),
                                delay=ev.get("delay", 0.04))
                    gap = rng.uniform(*ev["gap"])
                    t += dur + gap
            elif kind == "bw_dips":
                t = ev.get("t0", 1.0) + rng.uniform(0.0, ev.get("jitter", 0.5))
                while t < self.n * DT:
                    dur = rng.uniform(*ev["dur"])
                    self._paint(t, dur, mult=ev.get("mult", 0.25))
                    t += dur + rng.uniform(*ev["gap"])
            elif kind == "delay_pulse":
                t = ev.get("t0", 1.0) + rng.uniform(0.0, ev.get("jitter", 0.4))
                while t < self.n * DT:
                    dur = rng.uniform(*ev["dur"])
                    self._paint(t, dur, delay=ev["delay"])
                    t += dur + rng.uniform(*ev["gap"])
            elif kind == "loss_burst":
                t = ev.get("t0", 1.0) + rng.uniform(0.0, ev.get("jitter", 0.5))
                while t < self.n * DT:
                    dur = rng.uniform(*ev["dur"])
                    self._paint(t, dur, loss=True)
                    t += dur + rng.uniform(*ev["gap"])
            elif kind == "outage":
                self._paint(ev["t0"], ev["dur"], mult=ev.get("mult", 0.004),
                            delay=ev.get("delay", 0.0), loss=ev.get("loss", False))
            elif kind == "sync_windows":
                # deterministic, identical on every path that declares it, so a
                # complementary impairment can be made to overlap exactly
                t = ev.get("t0", 1.0)
                while t < self.n * DT:
                    self._paint(t, ev["dur"], mult=ev.get("mult"),
                                delay=ev.get("delay"),
                                loss=ev.get("loss", False))
                    t += ev["period"]
            elif kind == "trace_window":
                pass  # handled below by the trace overlay
            else:
                raise ValueError(f"unknown impairment event {kind}")

        if self.spec.event and self.spec.event.get("kind") == "trace_window":
            self._overlay_trace(self.spec.event)

    def _overlay_trace(self, ev: dict) -> None:
        """Overlay a measured throughput trace (Mahimahi format) as bw(t)."""
        path = ev.get("path", TRACE_PATH)
        if not os.path.exists(path):
            return
        ts, bw = [], []
        with open(path, encoding="utf-8") as fh:
            for row in csv.reader(fh):
                if not row or row[0].startswith("#"):
                    continue
                ts.append(float(row[0]))
                bw.append(float(row[1]))
        if not ts:
            return
        mean = sum(bw) / len(bw)
        scale = ev.get("scale", 12.0)  # mean rate = scale * trace mean
        unit = ev.get("unit", "bps")  # "mbps" for Lumos5G traces
        t0 = ev.get("t0", 0.0)
        span = ts[-1] - ts[0]
        # loop the trace over the whole run
        for i in range(self.n):
            t = i * DT
            rel = (t - t0) % span
            j = 0
            lo, hi = 0, len(ts) - 1
            while lo <= hi:  # binary search on the timestamp grid
                mid = (lo + hi) // 2
                if ts[mid] <= rel:
                    j = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            self.bw_mult[i] = max(0.01, (bw[j] * (1e6 if unit == "mbps" else 1.0)
                                        * scale) / self.spec.bw)

    # ---------------------------------------------------------- accessors
    def bw(self, t: float) -> float:
        return self.spec.bw * self.bw_mult[self._idx(t)]

    def owd(self, t: float) -> float:
        jit = self.spec.jitter_ms * 1e-3 * math.sin(2.0 * math.pi * 0.63 * t
                                                   + 0.7 * self.spec.bw % 3.1)
        return 0.5 * self.spec.rtt + self.delay_add[self._idx(t)] + jit

    def is_bad(self, t: float) -> bool:
        return self.loss_bad[self._idx(t)]

    def bw_mult_at(self, t: float) -> float:
        """Instantaneous bandwidth multiplier (ground truth, for oracle checks)."""
        return self.bw_mult[self._idx(t)]

    def delay_add_at(self, t: float) -> float:
        """Instantaneous added one-way delay (ground truth)."""
        return self.delay_add[self._idx(t)]

    def in_impairment(self, t: float) -> bool:
        """True when the path is materially degraded (used for waste metrics)."""
        i = self._idx(t)
        return self.bw_mult[i] < 0.4 or self.delay_add[i] > 0.05


# --------------------------------------------------------------------------
# Scenarios
# --------------------------------------------------------------------------

def _p(name, rtt, mbps, **kw):
    return PathSpec(name=name, rtt=rtt, bw=mbps * 1e6, **kw)


SCENARIOS = {
    # Two comparable paths: no scheduling pathology expected. Sanity anchor.
    "homog": Scenario(
        "homog",
        [_p("wifi", 0.015, 24, iid_loss=0.005),
         _p("lte", 0.035, 18, iid_loss=0.005)],
        desc="homogeneous: 24 Mb/s / 15 ms + 18 Mb/s / 35 ms",
    ),
    # The classic MPQUIC asymmetry where minRTT suffers HOL blocking.
    "asym": Scenario(
        "asym",
        [_p("wifi", 0.020, 24, iid_loss=0.005),
         _p("lte", 0.080, 6, iid_loss=0.005)],
        desc="asymmetric: 24 Mb/s / 20 ms + 6 Mb/s / 80 ms",
    ),
    # mmWave path with periodic short blockages (benign transient impairment).
    "mmwave": Scenario(
        "mmwave",
        [_p("wifi", 0.015, 20, iid_loss=0.005),
         _p("mmwave", 0.008, 60, iid_loss=0.002,
            event_series=[dict(kind="periodic_blockage", t0=0.8,
                               dur=(0.10, 0.45), gap=(1.5, 4.0),
                               mult=0.02, delay=0.05)])],
        desc="mmWave 60 Mb/s / 8 ms with 100-450 ms blockages every 1.5-4 s",
    ),
    # Trace-driven mmWave: a real Lumos5G walking trace replaces the square
    # blockage.  The segment has one zero-throughput sample followed by
    # recovery, scaled so its mean is 60 Mb/s.
    "mmwave_trace": Scenario(
        "mmwave_trace",
        [_p("wifi", 0.015, 20, iid_loss=0.005),
         _p("lte", 0.045, 12, iid_loss=0.003),
         _p("mmwave", 0.008, 60, iid_loss=0.002,
            event=dict(kind="trace_window", path=MMWAVE_TRACE_PATH,
                       scale=0.04583, unit="mbps"))],
        duration=40.0,
        desc="Lumos5G mmWave trace (60 s walking segment) + 20 Mb/s Wi-Fi + 12 Mb/s LTE",
    ),
    # Wi-Fi interference bursts: loss bursts plus capacity dips.
    "wifi_int": Scenario(
        "wifi_int",
        [_p("wifi", 0.018, 24, iid_loss=0.003,
            ge=dict(mean_good=0.80, mean_bad=0.015),
            event_series=[dict(kind="bw_dips", t0=1.2, dur=(0.05, 0.20),
                               gap=(1.5, 4.0), mult=0.4)]),
         _p("lte", 0.045, 12, iid_loss=0.003)],
        desc="Wi-Fi burst loss + capacity dips, 12 Mb/s / 45 ms LTE",
    ),
    # Adversarial delay injection on the otherwise best path (no loss).
    "delay_atk": Scenario(
        "delay_atk",
        [_p("wifi", 0.015, 30, iid_loss=0.002,
            event_series=[dict(kind="delay_pulse", t0=1.0,
                               dur=(0.30, 0.90), gap=(2.0, 5.0),
                               delay=0.15)]),
         _p("lte", 0.050, 10, iid_loss=0.002)],
        desc="delay injection +150 ms on the 30 Mb/s path, 300-900 ms pulses",
    ),
    # Hard outage followed by recovery: tests re-entry / probing behaviour.
    "recovery": Scenario(
        "recovery",
        [_p("wifi", 0.015, 30, iid_loss=0.002,
            event=dict(kind="outage", t0=10.0, dur=2.5, mult=0.004)),
         _p("lte", 0.050, 10, iid_loss=0.002)],
        desc="2.5 s total outage of the 30 Mb/s path at t=10 s",
    ),
    # Trace-driven: measured LTE throughput trace becomes the cellular path.
    "trace": Scenario(
        "trace",
        [_p("wifi", 0.020, 36, iid_loss=0.004),
         _p("lte", 0.055, 10.0, iid_loss=0.004,
            event=dict(kind="trace_window", scale=40.0))],
        demand_mbps=20.0,
        desc="Mahimahi Verizon-LTE trace (mean scaled to ~9.6 Mb/s) + 36 Mb/s Wi-Fi",
    ),
    # Complementary impairments: one path loses capacity while the other loses
    # latency.  This is the scenario in which the delay/capacity taxonomy is
    # supposed to matter -- bulk should stay on the delay-only path, latency
    # should move off it.
    "mixed": Scenario(
        "mixed",
        [_p("wifi", 0.015, 30, iid_loss=0.003,
            event=dict(kind="sync_windows", t0=1.0, period=3.0, dur=0.6,
                       mult=0.40, delay=0.03)),
         _p("lte", 0.040, 20, iid_loss=0.003,
            event=dict(kind="sync_windows", t0=1.0, period=3.0, dur=0.6,
                       delay=0.15))],
        demand_mbps=25.0,
        desc="synchronised complementary impairment: Wi-Fi capacity dip + LTE delay step",
    ),
    # Fast flapping: the cellular path toggles between usable and collapsed
    # every 150-200 ms, faster than the dwell, so a stateless policy re-enters
    # immediately and oscillates while a hysteretic one stays out.
    "flap": Scenario(
        "flap",
        [_p("wifi", 0.015, 36, iid_loss=0.003,
            event_series=[dict(kind="periodic_blockage", t0=1.0,
                               dur=(0.20, 0.20), gap=(0.20, 0.20),
                               mult=0.10, delay=0.02)]),
         _p("lte", 0.050, 10, iid_loss=0.003)],
        demand_mbps=20.0,
        desc="flapping best path: 150 ms at 25 % capacity / 200 ms recovered",
    ),
    # Three paths, the shape of a real multi-connectivity deployment: the
    # blockage-prone mmWave path carries the deadline traffic until it is
    # blocked, and the scheduler has two fallbacks.
    "tri": Scenario(
        "tri",
        [_p("wifi", 0.015, 20, iid_loss=0.005),
         _p("lte", 0.045, 12, iid_loss=0.005),
         _p("mmwave", 0.008, 60, iid_loss=0.002,
            event_series=[dict(kind="periodic_blockage", t0=0.8,
                               dur=(0.10, 0.45), gap=(1.5, 4.0),
                               mult=0.02, delay=0.05)])],
        desc="three paths: Wi-Fi 20/15 ms + LTE 12/45 ms + mmWave 60/8 ms with blockages",
    ),
}


def make_impairments(scenario: Scenario, seed: int) -> dict:
    """Build per-path :class:`TimeSeries` for one (scenario, seed) pair."""
    return {
        spec.name: TimeSeries(spec, seed + 101 * i, scenario.duration)
        for i, spec in enumerate(scenario.paths)
    }
