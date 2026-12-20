"""S1b: the three-path case, where spare-capacity copy placement (B) can
actually choose between destinations.

tri = Wi-Fi 20 Mb/s/15 ms + LTE 12 Mb/s/45 ms + mmWave 60 Mb/s/8 ms with the
mmWave blockages.  Six schedulers x eight rates x sixteen seeds.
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

SCHEDULERS = ["ecf", "ecf_copy", "trident", "ecf_copy_spare", "trident_reserve",
              "trident_reserve_spare"]
RATES = [40.0, 120.0, 400.0, 1200.0, 2000.0, 3000.0, 4000.0, 6000.0]
SEEDS = list(range(1000, 1016))
FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]


def job(a):
    scen, sched, seed, rate = a
    t0 = time.time()
    r = run_one(scen, sched, seed, duration=32.0, warmup=3.0, trace=False,
                lat_rate=rate)
    rec = {"scenario": scen, "scheduler": sched, "seed": seed,
           "lat_rate": rate, "wall": round(time.time() - t0, 2)}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "s1b_tri.json"))
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    jobs = [("tri", s, seed, rate) for s in SCHEDULERS for rate in RATES
            for seed in SEEDS]
    print("jobs:", len(jobs), flush=True)
    rows, t0 = [], time.time()
    with Pool(args.workers) as pool:
        for n, rec in enumerate(pool.imap_unordered(job, jobs, chunksize=4), 1):
            rows.append(rec)
            if n % 100 == 0 or n == len(jobs):
                el = time.time() - t0
                print("done %4d/%d  elapsed %5.1fs" % (n, len(jobs), el),
                      flush=True)
                json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"),
                          indent=1)
    json.dump({"rows": rows}, open(args.out, "w", encoding="utf-8"), indent=1)
    print("wrote", args.out, len(rows), "rows in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
