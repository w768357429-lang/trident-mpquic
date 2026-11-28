"""TRIDENT: impairment-aware multipath scheduling for MPQUIC (simulation study).

Modules
-------
model   : path models, impairment generators, experiment scenarios
cc      : per-path congestion control (CUBIC, RFC 8312) and estimators
detect  : two-timescale decomposition + CUSUM path-state machine
sched   : path schedulers (minRTT, RR, BLEST, ECF, TRIDENT and ablations)
sim     : packet-level discrete-event simulator and metrics
"""

__version__ = "0.1.0"
