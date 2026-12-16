"""Multi-flow ablation: remove the state machine, keep the copy and budget."""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mpquic.model import SCENARIOS  # noqa: E402
from mpquic.sim import MultiFlowSimulation  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "data", "processed", "multiflow_ablation.json")
CONFIGS = [("mf4_load50", 4, 10.0), ("mf4_load100", 4, 20.0)]
SCHEDULERS = ["trident_nostate", "trident_nostateless"]
SEEDS = list(range(1000, 1016))


def main():
    rows = []
    t0 = time.time()
    for cfg, nf, dem in CONFIGS:
        for sched in SCHEDULERS:
            for seed in SEEDS:
                r = MultiFlowSimulation(
                    SCENARIOS["mmwave"], sched, seed,
                    n_flows=nf, duration=32.0, warmup=3.0, demand_mbps=dem,
                ).run()
                r["config"] = cfg
                r["scenario"] = "mmwave"
                rows.append(r)
                print(f"{cfg:12s} {sched:20s} seed={seed} "
                      f"miss={100*r['lat_miss_ratio']:6.2f}% "
                      f"p99={r['lat_p99_ms']:7.1f} red={100*r['redun_ratio']:5.2f}%",
                      flush=True)
    json.dump({"meta": {"configs": CONFIGS, "schedulers": SCHEDULERS,
                        "seeds": SEEDS, "wall_s": round(time.time() - t0, 1)},
               "rows": rows}, open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"wrote {OUT}: {len(rows)} rows")


if __name__ == "__main__":
    main()
