"""Single-flow control at the same aggregate demand as the two/four-flow runs."""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mpquic.model import SCENARIOS  # noqa: E402
from mpquic.sim import MultiFlowSimulation  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "data", "processed", "multiflow_oneflow.json")
SCHEDULERS = ["minrtt", "ecf", "ecf_copy", "trident"]
SEEDS = list(range(1000, 1016))


def main():
    rows = []
    t0 = time.time()
    for sched in SCHEDULERS:
        for seed in SEEDS:
            r = MultiFlowSimulation(
                SCENARIOS["mmwave"], sched, seed, n_flows=1,
                duration=32.0, warmup=3.0, demand_mbps=40.0,
            ).run()
            r["config"] = "mf1_load40"
            r["scenario"] = "mmwave"
            rows.append(r)
            print(f"{sched:10s} seed={seed} miss={100*r['lat_miss_ratio']:6.2f}% "
                  f"p99={r['lat_p99_ms']:7.1f} red={100*r['redun_ratio']:5.2f}%",
                  flush=True)
    json.dump({"meta": {"scenario": "mmwave", "config": [1, 40.0],
                        "schedulers": SCHEDULERS, "seeds": SEEDS,
                        "wall_s": round(time.time() - t0, 1)},
               "rows": rows},
              open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"wrote {OUT}: {len(rows)} rows")


if __name__ == "__main__":
    main()
