from pathlib import Path
"""Per-scenario sweeps: what the paper must quote (no cross-scenario mixing)."""
import json
import os
import statistics as st

E = str(Path(__file__).resolve().parents[1] / "data" / "processed")

print("== rate sweep, per scenario ==")
rate = json.load(open(os.path.join(E, "extra2.json"), encoding="utf-8"))["rate"]
for scen in sorted({r.get("scenario") for r in rate}):
    print("--", scen)
    for rt in sorted({r["lat_rate"] for r in rate if r.get("scenario") == scen}):
        cells = []
        for sch in ("trident", "ecf"):
            sel = [r for r in rate if r.get("scenario") == scen
                   and r["lat_rate"] == rt and r["scheduler"] == sch]
            if sel:
                miss = 100 * st.mean(x["lat_miss_ratio"] for x in sel)
                red = 100 * st.mean(x["redun_ratio"] for x in sel)
                cells.append(f"{sch}: miss={miss:.2f}% redun={red:.2f}%")
        print(f"   rate={rt:7.1f}  " + "   ".join(cells))

print("\n== BLEST vs minRTT on the blocked scenario ==")
summ = json.load(open(os.path.join(E, "summary.json"), encoding="utf-8"))["groups"]
for s in ("minrtt", "blest", "ecf", "trident"):
    d = summ[f"mmwave|{s}"]
    print(f"  {s:8s} miss={100*d['lat_miss_ratio']['mean']:.2f}% "
          f"p99={d['lat_p99_ms']['mean']:.1f}")
