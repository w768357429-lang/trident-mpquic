"""Per-path congestion control and path-quality estimators.

CUBIC follows RFC 8312's window-growth function with the standard
multiplicative decrease (``beta = 0.7``); the TCP-friendly-region override is
not modelled.  All schedulers evaluated in this paper share this controller,
so scheduling is the only experimental variable.

Estimators are split by timescale because that split is the central design
idea of TRIDENT: :class:`PathStats` keeps a fast and a slow RTT estimate, a
fast and a slow delivery-rate estimate, and a windowed minimum RTT.  Legacy
schedulers consume only the EWMA-smoothed values (``srtt``/``rate``), exactly
as deployed MPQUIC schedulers do.
"""

from __future__ import annotations

import math
from collections import deque

MSS = 1200.0
BETA = 0.7
C_CUBIC = 0.4


class Cubic:
    """Packet-level CUBIC congestion window (RFC 8312 growth function)."""

    __slots__ = ("cwnd", "ssthresh", "w_max", "epoch_start", "last_drop",
                 "mss", "_initial", "in_slow_start")

    def __init__(self, initial_cwnd: float = 12 * 1200.0):
        self.mss = MSS
        self._initial = initial_cwnd
        self.cwnd = initial_cwnd
        self.ssthresh = float("inf")
        self.w_max = initial_cwnd
        self.epoch_start = 0.0
        self.last_drop = -1.0
        self.in_slow_start = True

    # -- window update -----------------------------------------------------
    def on_ack(self, now: float, acked_bytes: float, srtt: float) -> None:
        self.cwnd = min(self.cwnd + acked_bytes, 1e9)
        if self.cwnd < self.ssthresh:
            self.in_slow_start = True
            return
        self.in_slow_start = False
        mss = self.mss
        # K = ((W_max (1-beta)) / C)^(1/3), in seconds
        k = ((self.w_max * (1.0 - BETA)) / C_CUBIC) ** (1.0 / 3.0)
        t = now - self.epoch_start
        target = C_CUBIC * (t - k) ** 3 + self.w_max
        if target > self.cwnd:
            inc = mss * (target - self.cwnd) / self.cwnd
            self.cwnd += min(inc, mss)

    def on_loss(self, now: float, acked_bytes: float = MSS) -> None:
        if now - self.last_drop < 1e-4:
            return
        self.last_drop = now
        self.w_max = self.cwnd * (1.0 + BETA) / 2.0
        self.cwnd = max(2.0 * self.mss, self.cwnd * BETA)
        self.ssthresh = self.cwnd
        self.epoch_start = now
        self.in_slow_start = False

    def on_rto(self) -> None:
        self.cwnd = max(2.0 * self.mss, self._initial)
        self.ssthresh = self.cwnd
        self.in_slow_start = True


class RttFilter:
    """EWMA RTT with a windowed minimum (min over the last ``window`` s)."""

    __slots__ = ("srtt", "rttvar", "fast", "slow", "min_window", "_minq")

    def __init__(self, min_window: float = 5.0):
        self.srtt = None
        self.rttvar = None
        self.fast = None
        self.slow = None
        self.min_window = min_window
        self._minq = deque()  # (t, rtt) monotone-min queue

    def update(self, now: float, sample: float) -> None:
        if self.srtt is None:
            self.srtt = self.fast = self.slow = sample
            self.rttvar = 0.0
        else:
            self.rttvar = 0.8 * self.rttvar + 0.2 * abs(sample - self.srtt)
            self.srtt = 0.875 * self.srtt + 0.125 * sample
            self.fast = 0.75 * self.fast + 0.25 * sample
            self.slow = 0.98 * self.slow + 0.02 * sample
        q = self._minq
        while q and q[-1][1] >= sample:
            q.pop()
        q.append((now, sample))
        while q and now - q[0][0] > self.min_window:
            q.popleft()

    @property
    def min_rtt(self) -> float:
        return self._minq[0][1] if self._minq else (self.slow or 0.05)

    def rto(self) -> float:
        if self.srtt is None:
            return 1.0
        return self.srtt + max(0.05, 4.0 * (self.rttvar or 0.0))


class RateFilter:
    """Delivery-rate estimator with fast and slow timescales."""

    __slots__ = ("fast", "slow", "_last_ack", "_bytes", "_last_rx")

    def __init__(self):
        self.fast = None
        self.slow = None
        self._last_ack = None
        self._bytes = 0.0
        self._last_rx = None

    def on_ack(self, now: float, acked_bytes: float) -> None:
        self._bytes += acked_bytes
        if self._last_ack is None:
            self._last_ack = now
            self._last_rx = now
            return
        dt = now - self._last_ack
        if dt < 0.002:
            return
        sample = self._bytes * 8.0 / dt
        self._bytes = 0.0
        self._last_ack = now
        if self.fast is None:
            self.fast = self.slow = sample
        else:
            self.fast = 0.6 * self.fast + 0.4 * sample
            self.slow = 0.985 * self.slow + 0.015 * sample

    @property
    def value(self) -> float:
        return self.slow if self.slow else 1e5


class PathStats:
    """Everything a scheduler may know about one path."""

    __slots__ = ("name", "spec", "rtt", "rate", "cc", "loss_ewma",
                 "acked_bytes", "lost_pkts", "sent_pkts", "last_ack_time",
                 "detector", "index")

    def __init__(self, spec, index: int):
        self.name = spec.name
        self.spec = spec
        self.index = index
        self.rtt = RttFilter()
        self.rate = RateFilter()
        self.cc = Cubic()
        self.loss_ewma = 0.0
        self.acked_bytes = 0
        self.lost_pkts = 0
        self.sent_pkts = 0
        self.last_ack_time = 0.0
        self.detector = None  # set by the engine for anomaly-aware paths

    # -- convenience views used by schedulers -----------------------------
    @property
    def srtt(self) -> float:
        return self.rtt.srtt if self.rtt.srtt else 0.05

    @property
    def min_rtt(self) -> float:
        return self.rtt.min_rtt

    @property
    def deliver_rate(self) -> float:
        return self.rate.value

    @property
    def cwnd(self) -> float:
        return self.cc.cwnd
