"""Behavioural tests for the RTO-driven outage rule (no JSON involved).

The previous "before/after" script compared against a results file produced by
the already-fixed code, so it could not detect a regression.  These tests
assert the mechanism itself.

    python test_rto.py      -> exit 0 when every property holds
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpquic.sim as sim
from mpquic.detect import HEALTHY, OUTAGE, PathStateMachine
from mpquic.model import SCENARIOS, Scenario, _p

fails = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name:52s} {detail}")
    if not ok:
        fails.append(name)


# ---------------------------------------------------------------- unit level
d = PathStateMachine()
for k in range(20):
    d.on_ack(1.0 + 0.01 * k, 0.010, 1, 0, 8e6, 8e6, 0.008)
check("healthy after 20 clean samples", d.state == HEALTHY, f"state={d.state}")
d.force_outage(1.5)
check("force_outage is immediate (no dwell)", d.state == OUTAGE, f"state={d.state}")
check("force_outage labels capacity", d.kind == "capacity", f"kind={d.kind}")
check("force_outage clears recovered_at", d.recovered_at is None)
t = 1.6
while t < 3.5 and d.state != HEALTHY:
    d.on_ack(t, 0.010, 1, 0, 8e6, 8e6, 0.008)
    t += 0.01
check("recovers through clean samples + probe", d.state == HEALTHY, f"state={d.state}")

# ------------------------------------------------- engine level, silent path
# The shipped "recovery" scenario collapses the path to 0.4 % of capacity, so
# acknowledgements keep trickling and the RTO branch is never reached there.
# This scenario silences the path completely, which is what the branch is for.
class Recorder(PathStateMachine):
    calls = []

    def force_outage(self, now):
        Recorder.calls.append(now)
        super().force_outage(now)


silent = Scenario(
    "silent_test",
    [_p("wifi", 0.015, 30, iid_loss=0.002,
        event=dict(kind="outage", t0=4.0, dur=3.0, mult=0.0)),
     _p("lte", 0.050, 10, iid_loss=0.002)],
    desc="test: path 0 goes fully silent at t=4 s",
)

orig = sim.PathStateMachine
sim.PathStateMachine = Recorder
try:
    eng = sim.Engine(silent, seed=1000, sched_name="trident", duration=10.0,
                     warmup=1.0, trace=False)
    eng.run()
finally:
    sim.PathStateMachine = orig

check("silent path triggers the RTO rule", bool(Recorder.calls),
      f"calls={[round(x, 2) for x in Recorder.calls[:3]]}")
if Recorder.calls:
    first = min(Recorder.calls)
    # 2 consecutive timeouts, each 2*SRTT+0.25 s
    check("declared within 2 timeouts of the silence", first <= 4.0 + 2 * 0.40,
          f"first={first:.3f}s (silence at 4.0s)")

# -------------------------------------- the shipped scenarios do not trigger it
Recorder.calls = []
sim.PathStateMachine = Recorder
try:
    fired = {}
    for scen in ("mmwave", "recovery", "trace"):
        Recorder.calls = []
        sim.Engine(SCENARIOS[scen], seed=1000, sched_name="trident",
                   duration=32.0, warmup=3.0, trace=False).run()
        fired[scen] = len(Recorder.calls)
finally:
    sim.PathStateMachine = orig
check("shipped scenarios never go fully silent", all(v == 0 for v in fired.values()),
      str(fired))

# the streak must be cleared by an acknowledgement: exercise the engine hook
# directly, which is the documented behaviour and does not depend on timing
eng = sim.Engine(silent, seed=1000, sched_name="trident", duration=2.0,
                 warmup=1.0, trace=False)
eng._rto_streak[0] = 3
eng.inflight[0][7] = (7, "obj", 1200, 0.0, None, 0, False, 0.0, 0)
eng.inflight_bytes[0] = 1200.0
eng.now = 0.05
eng._on_ack(0, 7)
check("an acknowledgement clears the streak", eng._rto_streak[0] == 0,
      f"streak={eng._rto_streak[0]}")

# and the path does come back after the silent outage
eng2 = sim.Engine(silent, seed=1000, sched_name="trident", duration=10.0,
                  warmup=1.0, trace=False)
eng2.run()
check("path is healthy again after the outage",
      all(d.state == HEALTHY for d in eng2.detectors),
      f"states={[d.state for d in eng2.detectors]}")

print()
if fails:
    print(f"{len(fails)} FAILURES: " + ", ".join(fails))
    sys.exit(1)
print("ALL PASS - RTO outage rule behaves as documented")
