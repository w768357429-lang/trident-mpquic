"""3-D sensitivity: blockage duration x quiet gap x residual rate.

Cells: dur in {0.10,0.25,0.45} s, gap in {1.5,3.0,6.0} s, mult in {0.02,0.10,0.25}.
Schedulers: ECF and ECF+copy (the paper's contrast).  8 seeds per cell.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic.model import PathSpec, Scenario, make_impairments  # noqa: E402
from mpquic.sim import run_one  # noqa: E402

DURS = (0.10, 0.25, 0.45)
GAPS = (1.5, 3.0, 6.0)
MULTS = (0.02, 0.10, 0.25)
SEEDS = list(range(1000, 1008))
SCHEDS = ("ecf", "ecf_copy")

rows = []
total = len(DURS) * len(GAPS) * len(MULTS) * len(SEEDS) * len(SCHEDS)
done = 0
for dur in DURS:
    for gap in GAPS:
        for mult in MULTS:
            name = "sens_d%.2f_g%.1f_m%.2f" % (dur, gap, mult)
            sc = Scenario(
                name,
                [PathSpec("wifi", rtt=0.015, bw=20e6, iid_loss=0.005),
                 PathSpec("mmwave", rtt=0.008, bw=60e6, iid_loss=0.002,
                          event_series=[dict(kind="periodic_blockage", t0=0.8,
                                             dur=(dur, dur), gap=(gap, gap),
                                             mult=mult, delay=0.05)])],
                desc="sensitivity %s" % name,
            )
            for sch in SCHEDS:
                for seed in SEEDS:
                    r = run_one(name, sch, seed, scenario=sc, duration=32.0, warmup=3.0)
                    rows.append(dict(dur=dur, gap=gap, mult=mult, scheduler=sch,
                                     seed=seed,
                                     lat_miss_ratio=r["lat_miss_ratio"],
                                     lat_p99_ms=r["lat_p99_ms"],
                                     redun_ratio=r["redun_ratio"]))
                    done += 1
            print("[%d/%d] %s" % (done, total, name), flush=True)
            json.dump({"rows": rows}, open(os.path.join(ROOT, "experiments", "sens3d.json"), "w",
                                           encoding="utf-8"), indent=1)

print("wrote experiments/sens3d.json with", len(rows), "runs")
