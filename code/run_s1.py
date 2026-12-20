"""S1 sweep: do the two structural changes (A reserve, B spare-capacity copy
placement) beat ECF+copy and TRIDENT?

Main suite  : 7 scenarios x 16 seeds at the default request rate.
Rate suite  : mmwave and wifi_int x 7 rates x 16 seeds, mirroring
              run_rate_copy.py so the rows are directly comparable.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic import sched as _sched  # noqa: E402
from mpquic.improve import (EcfCopySpare, TridentReserve,  # noqa: E402
                            TridentReserveSpare)
from mpquic.sim import run_one  # noqa: E402

_sched.SCHEDULERS["ecf_copy_spare"] = EcfCopySpare
_sched.SCHEDULERS["trident_reserve"] = TridentReserve
_sched.SCHEDULERS["trident_reserve_spare"] = TridentReserveSpare

VARIANTS = ["ecf_copy_spare", "trident_reserve", "trident_reserve_spare"]
MAIN_SCENARIOS = ["homog", "asym", "mmwave", "wifi_int", "delay_atk",
                  "recovery", "trace"]
RATE_SCENARIOS = ["mmwave", "wifi_int"]
RATES = [120.0, 400.0, 1200.0, 2000.0, 3000.0, 4000.0, 6000.0]
SEEDS = list(range(1000, 1016))
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def job(args):
    scen, sched, seed, rate = args
    kw = dict(duration=32.0, warmup=3.0, trace=False)
    if rate is not None:
        kw["lat_rate"] = rate
    t0 = time.time()
    r = run_one(scen, sched, seed, **kw)
    rec = {"scenario": scen, "scheduler": sched, "seed": seed,
           "lat_rate": rate if rate is not None else 40.0,
           "wall": round(time.time() - t0, 2)}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def build_jobs():
    jobs = []
    for v in VARIANTS:
        for scen in MAIN_SCENARIOS:
            for seed in SEEDS:
                jobs.append((scen, v, seed, None))
        for scen in RATE_SCENARIOS:
            for rate in RATES:
                for seed in SEEDS:
                    jobs.append((scen, v, seed, rate))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "s1_variants.json"))
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    jobs = build_jobs()
    print("jobs:", len(jobs), "workers:", args.workers, flush=True)
    rows = []
    t0 = time.time()
    with Pool(args.workers) as pool:
        for n, rec in enumerate(pool.imap_unordered(job, jobs, chunksize=4), 1):
            rows.append(rec)
            if n % 50 == 0 or n == len(jobs):
                el = time.time() - t0
                print("done %4d/%d  elapsed %5.1fs  eta %5.1fs" %
                      (n, len(jobs), el, el / n * (len(jobs) - n)), flush=True)
                json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"),
                          indent=1)
    json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"), indent=1)
    print("wrote", args.out, len(rows), "rows in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
