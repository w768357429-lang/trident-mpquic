"""Probe 3: capacity-oracle upper bound on what any redundancy policy could achieve.

The five structural repairs do not close the residual.  This probe removes the
congestion-window and credit limits from the copy: the copy leaves on the
second-ranked path (``ecf_copy_or``) or on every path (``ecf_copy_orall``)
whenever fewer than two paths report room.  It bounds what an admission policy
could recover on the two cells reported in the repairs table (Wi-Fi bursts and
the asymmetric cell).  Eight seeds (1000-1007), matching the other repairs.

Run from the repository root:

    python code/probe_oracle.py --out data/processed/probe_oracle.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import statistics as st
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic import sched as _sched  # noqa: E402
from mpquic.sched import EcfCopy  # noqa: E402

FIELDS = ["lat_miss_ratio", "lat_p95_ms", "lat_p99_ms", "obj_miss_ratio",
          "goodput_mbps", "redun_ratio", "waste_ratio"]
CELLS = [("wifi_int", None), ("asym", None)]
SCHEDS = ["ecf", "ecf_copy", "ecf_copy_or", "ecf_copy_orall"]
SEEDS = list(range(1000, 1008))


class EcfCopyOracle(EcfCopy):
    """Copy leaves on two paths regardless of cwnd and credit."""

    name = "ECF+copy(oracle)"

    def select(self, ctx, pkt, avail):
        if pkt.flow == "obj" and len(avail) < 2:
            ranked = self._rank(ctx, pkt, list(range(ctx.nb)))
            if len(ranked) >= 2:
                return ranked[:2]
        return super().select(ctx, pkt, avail)


class EcfCopyOracleAll(EcfCopy):
    """Copy leaves on every path regardless of cwnd and credit."""

    name = "ECF+copy(all)"

    def select(self, ctx, pkt, avail):
        if pkt.flow == "obj":
            ranked = self._rank(ctx, pkt, list(range(ctx.nb)))
            if len(ranked) >= 2:
                return ranked[:ctx.nb]
        return super().select(ctx, pkt, avail)


def _rank(self, ctx, pkt, paths):
    return sorted(paths, key=lambda i: (self.predicted_delivery(ctx, i, pkt), i))


EcfCopyOracle._rank = _rank
EcfCopyOracleAll._rank = _rank
_sched.SCHEDULERS["ecf_copy_or"] = EcfCopyOracle
_sched.SCHEDULERS["ecf_copy_orall"] = EcfCopyOracleAll


def run_job(job):
    scen, sched, seed = job
    from mpquic.sim import run_one
    r = run_one(scen, sched, seed, duration=32.0, warmup=3.0, trace=False)
    rec = {"scenario": scen, "scheduler": sched, "seed": seed}
    for k in FIELDS:
        rec[k] = r[k]
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "processed", "probe_oracle.json"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    jobs = [(scen, sched, seed) for scen, _ in CELLS for sched in SCHEDS for seed in SEEDS]
    t0 = time.time()
    with Pool(args.workers) as pool:
        rows = pool.map(run_job, jobs)
    rows.sort(key=lambda r: (CELLS.index((r["scenario"], None)), SCHEDS.index(r["scheduler"]), r["seed"]))
    meta = {"cells": [c for c, _ in CELLS], "schedulers": SCHEDS, "seeds": SEEDS,
            "duration": 32.0, "warmup": 3.0, "wall_total": round(time.time() - t0, 1)}
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "rows": rows}, fh, indent=1)
    for scen in meta["cells"]:
        for sched in SCHEDS:
            v = [r for r in rows if r["scenario"] == scen and r["scheduler"] == sched]
            print("%-8s %-17s miss %6.2f p99 %6.1f objmiss %6.2f redun %6.2f" % (
                scen, sched,
                100 * st.mean(r["lat_miss_ratio"] for r in v),
                st.mean(r["lat_p99_ms"] for r in v),
                100 * st.mean(r["obj_miss_ratio"] for r in v),
                100 * st.mean(r["redun_ratio"] for r in v)))
    print(f"wrote {args.out}: {len(rows)} runs in {meta['wall_total']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())