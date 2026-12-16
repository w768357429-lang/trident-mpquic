"""Aggregate the ns-3 cross-check runs in a JSON record file.

Usage:
  python code/analyze_ns3.py data/processed/ns3_rtt_mech12.json

Prints mean and standard deviation per (collapse, scheduler) and the paired
collapse minus clean difference per scheduler.  Writes <input>.summary.json
next to the input.
"""
import json
import statistics as st
import sys
from collections import defaultdict


def mean_std(xs):
    if not xs:
        return (None, None)
    if len(xs) == 1:
        return (xs[0], 0.0)
    return (st.mean(xs), st.stdev(xs))


def main(path):
    doc = json.load(open(path, encoding="utf-8"))
    runs = doc["runs"]
    groups = defaultdict(list)
    for r in runs:
        groups[(int(r["collapse"]), int(r["sched"]))].append(r)

    print(f"{'collapse':>8} {'sched':>5} {'n':>4}  "
          f"{'miss%':>13} {'p50ms':>13} {'p99ms':>13} {'maxms':>13}")
    for (c, s), rs in sorted(groups.items()):
        mm, ms = mean_std([r["miss_pct"] for r in rs])
        p50, p50s = mean_std([r["rtt_p50_ms"] for r in rs])
        p99, p99s = mean_std([r["rtt_p99_ms"] for r in rs])
        mx, mxs = mean_std([r["rtt_max_ms"] for r in rs])
        print(f"{c:>8} {s:>5} {len(rs):>4}  "
              f"{mm:>6.2f}+/-{ms:<4.2f} {p50:>6.1f}+/-{p50s:<4.1f} "
              f"{p99:>6.1f}+/-{p99s:<4.1f} {mx:>6.1f}+/-{mxs:<4.1f}")

    print("\npaired collapse(1) - collapse(0), per scheduler, mean +/- sd across seeds")
    diffs = {}
    idx = {(int(r["sched"]), int(r["seed"]), int(r["collapse"])): r for r in runs}
    for s in sorted({int(r["sched"]) for r in runs}):
        d_miss, d_p99, d_p50 = [], [], []
        for seed in sorted({int(r["seed"]) for r in runs}):
            r0 = idx.get((s, seed, 0))
            r1 = idx.get((s, seed, 1))
            if not r0 or not r1:
                continue
            d_miss.append(r1["miss_pct"] - r0["miss_pct"])
            d_p99.append(r1["rtt_p99_ms"] - r0["rtt_p99_ms"])
            d_p50.append(r1["rtt_p50_ms"] - r0["rtt_p50_ms"])
        if d_miss:
            mm, ms = mean_std(d_miss)
            p9, p9s = mean_std(d_p99)
            p5, p5s = mean_std(d_p50)
            diffs[s] = {"n": len(d_miss), "d_miss_pct": [mm, ms],
                        "d_p99_ms": [p9, p9s], "d_p50_ms": [p5, p5s]}
            print(f"  sched={s} n={len(d_miss)}  "
                  f"d_miss={mm:+.2f}+/-{ms:.2f} pp  "
                  f"d_p99={p9:+7.1f}+/-{p9s:5.1f} ms  "
                  f"d_p50={p5:+.2f}+/-{p5s:.2f} ms")

    out = {
        "input": path,
        "meta": doc.get("meta", {}),
        "groups": {
            f"{c}|{s}": {
                "n": len(rs),
                "miss_pct": mean_std([r["miss_pct"] for r in rs]),
                "p50_ms": mean_std([r["rtt_p50_ms"] for r in rs]),
                "p99_ms": mean_std([r["rtt_p99_ms"] for r in rs]),
                "max_ms": mean_std([r["rtt_max_ms"] for r in rs]),
            }
            for (c, s), rs in sorted(groups.items())
        },
        "paired_delta_collapse_minus_clean": {
            str(s): v for s, v in diffs.items()
        },
    }
    op = path.replace(".json", ".summary.json")
    json.dump(out, open(op, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"\nwrote {op}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/processed/ns3_rtt_mech12.json")
