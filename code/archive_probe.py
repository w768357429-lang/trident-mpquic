"""Archive per-run records for Table 8 rows 4 and 6.

Modes:
  cap    -- shallow queue probe (probe_cap.py classes), 8 seeds
  borrow -- bounded borrowing probe (probe_borrow.py classes), 8 seeds

Writes ../data/probe_cap.json / ../data/probe_borrow.json with one record per
(scenario, rate, scheduler, seed).
"""
from __future__ import annotations

import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic.sim import run_one  # noqa: E402

SEEDS = list(range(1000, 1008))

CAP_CELLS = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
             ("recovery", None), ("tri", None), ("asym", None),
             ("wifi_int", 6000.0), ("mmwave", 6000.0)]
BORROW_CELLS = [("mmwave", None), ("wifi_int", None), ("delay_atk", None),
                ("recovery", None), ("tri", None), ("asym", None),
                ("wifi_int", 6000.0)]


def run_cap():
    import probe_cap  # noqa: F401  (registers ecf_copy_cap)
    rows = []
    for scen, rate in CAP_CELLS:
        for sched in ["ecf_copy", "ecf_copy_cap"]:
            for seed in SEEDS:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                m = run_one(scen, sched, seed, **kw)
                m.update({"scenario": scen, "rate": rate, "scheduler": sched,
                          "seed": seed})
                rows.append(m)
            print(scen, rate, sched, "done", flush=True)
    return rows


def run_borrow():
    import probe_borrow  # noqa: F401  (registers ecf_copy_b2/b4/b2t)
    rows = []
    for scen, rate in BORROW_CELLS:
        for sched in ["ecf_copy", "ecf_copy_b2", "ecf_copy_b4", "ecf_copy_b2t"]:
            for seed in SEEDS:
                kw = dict(duration=32.0, warmup=3.0, trace=False)
                if rate is not None:
                    kw["lat_rate"] = rate
                m = run_one(scen, sched, seed, **kw)
                m.update({"scenario": scen, "rate": rate, "scheduler": sched,
                          "seed": seed})
                rows.append(m)
            print(scen, rate, sched, "done", flush=True)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["cap", "borrow"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    t0 = time.time()
    rows = run_cap() if a.mode == "cap" else run_borrow()
    out = a.out or os.path.join(ROOT, "data", "processed",
                                "probe_%s.json" % a.mode)
    json.dump({"rows": rows, "seeds": SEEDS,
               "meta": {"duration": 32.0, "warmup": 3.0}},
              open(out, "w"))
    print("wrote", out, len(rows), "rows", round(time.time() - t0, 1), "s")
