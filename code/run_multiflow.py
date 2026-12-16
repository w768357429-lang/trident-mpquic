"""Multi-flow contention experiment.

Each MPQUIC connection has its own scheduler and congestion window; all
connections serialize through the same two access-path bottlenecks.  The
two moderate-load configurations carry the same aggregate demand (40 Mb/s)
with two and four flows, so the comparison isolates flow count rather than
offered load.  The saturated configuration is the boundary check.
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mpquic.model import SCENARIOS  # noqa: E402
from mpquic.sim import MultiFlowSimulation  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "data", "processed", "multiflow_results.json")
CONFIGS = [
    ("mf2_load50", 2, 20.0),
    ("mf4_load50", 4, 10.0),
    ("mf4_load100", 4, 20.0),
]
SCHEDULERS = ["minrtt", "ecf", "ecf_copy", "trident"]
SEEDS = list(range(1000, 1016))
DURATION = 32.0
WARMUP = 3.0


def main():
    rows = []
    t0 = time.time()
    for name, n_flows, demand in CONFIGS:
        for sched in SCHEDULERS:
            for seed in SEEDS:
                r = MultiFlowSimulation(
                    SCENARIOS["mmwave"], sched, seed,
                    n_flows=n_flows, duration=DURATION, warmup=WARMUP,
                    demand_mbps=demand,
                ).run()
                r["config"] = name
                r["scenario"] = "mmwave"
                rows.append(r)
                print(
                    f"{name:12s} {sched:10s} seed={seed} "
                    f"miss={100*r['lat_miss_ratio']:6.2f}% "
                    f"p99={r['lat_p99_ms']:7.1f} "
                    f"red={100*r['redun_ratio']:5.2f}% "
                    f"flows={','.join(f'{100*x:.1f}' for x in r['flow_miss'])}",
                    flush=True,
                )
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({
            "meta": {
                "scenario": "mmwave",
                "configs": CONFIGS,
                "schedulers": SCHEDULERS,
                "seeds": SEEDS,
                "duration": DURATION,
                "warmup": WARMUP,
                "wall_s": round(time.time() - t0, 1),
            },
            "rows": rows,
        }, fh, indent=1)
    print(f"wrote {OUT}: {len(rows)} rows in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
