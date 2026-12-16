"""Aggregate the experiment JSON into paper tables and a summary.

Outputs
-------
data/processed/summary.json       : means, 95 % CIs, paired comparisons
output/tables/tab_main.tex        : deadline-miss and tail-latency table
output/tables/tab_throughput.tex  : goodput / waste / overhead table
output/tables/tab_ablation.tex    : mechanism ablation
"""
from __future__ import annotations

import json
import math
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
        7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
        13: 2.160, 14: 2.145, 15: 2.131}

SCEN_LABEL = {
    "homog": "Homogeneous",
    "asym": "Asymmetric",
    "mmwave": "mmWave blockage",
    "wifi_int": "Wi-Fi bursts",
    "delay_atk": "Delay injection",
    "recovery": "Outage + recovery",
    "trace": "LTE trace",
}
ABL_SHORT = {"trident_nored": "noRed", "trident_noguard": "\\shortstack{noProbe\\\\Guard}",
             "trident_nostate": "toMinimal",
             "trident_nostateless": "\\shortstack{noState\\\\Machine}"}

SCHED_LABEL = {
    "minrtt": "minRTT",
    "rr": "Round-robin",
    "blest": "BLEST",
    "ecf": "ECF",
    "ecf2ts": "ECF+2TS",
    "thompson": "TS-bandit",
    "ucb": "UCB-bandit",
    "ecf_copy": "ECF+copy",
    "trident": "TRIDENT",
    "trident_nored": "TRIDENT-noRed",
    "trident_noguard": "TRIDENT-noProbeGuard",
    "trident_nostate": "TRIDENT-toMinimal",
    "trident_nostateless": "TRIDENT-noStateMachine",
}
METRICS = {
    "lat_miss_ratio": ("deadline miss (%)", 100.0),
    "lat_p99_ms": ("p99 latency (ms)", 1.0),
    "obj_miss_ratio": ("object miss (%)", 100.0),
    "obj_p99_ms": ("object p99 (ms)", 1.0),
    "goodput_mbps": ("goodput (Mb/s)", 1.0),
    "waste_ratio": ("wasted bytes (%)", 100.0),
    "redun_ratio": ("redundancy (%)", 100.0),
}


def ci95(vals):
    n = len(vals)
    if n < 2:
        return (vals[0] if vals else None, 0.0)
    mean = sum(vals) / n
    sd = statistics.stdev(vals)
    t = T975.get(n - 1, 1.96)
    return mean, t * sd / math.sqrt(n)


def paired(diffs):
    n = len(diffs)
    if n < 2:
        return {"n": n, "mean": diffs[0] if diffs else 0.0, "lo": 0.0, "hi": 0.0,
                "sig": False}
    mean = sum(diffs) / n
    sd = statistics.stdev(diffs)
    se = sd / math.sqrt(n) if sd else 0.0
    t = T975.get(n - 1, 1.96)
    lo, hi = mean - t * se, mean + t * se
    return {"n": n, "mean": mean, "lo": lo, "hi": hi,
            "sig": (lo > 0) or (hi < 0)}


def recovery_time_ms(run, outage_end=12.5):
    """Time after the outage until path 0 carries >= 50 % of its nominal rate."""
    if "deliv_bins" not in run or "meta" not in run:
        return None
    bins = run["deliv_bins"]["data"][0]
    bw = run["meta"]["paths"][0]["bw"]
    win = run["deliv_bins"]["bin"]
    pre = [bins[i] for i in range(int(7.0 / win), int(9.5 / win))]
    if not pre:
        return None
    base = statistics.median(pre)
    if base <= 0:
        return None
    start = int(outage_end / win)
    need = 0.5 * base
    for i in range(start, len(bins) - 3):
        window = bins[i:i + 3]
        if sum(window) / 3.0 >= need and all(x > 0 for x in window):
            return (i - start) * win * 1000.0
    return None


def fmt(mean, ci, scale=1.0, digits=1):
    if mean is None:
        return "--"
    return f"{mean * scale:.{digits}f}{{\\scriptsize$\\pm${ci * scale:.{digits}f}}}"


def main():
    path = os.path.join(ROOT, "data", "processed", "results.json")
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    runs, meta = doc["runs"], doc["meta"]
    extra = os.path.join(ROOT, "data", "processed", "extra.json")
    if os.path.exists(extra):
        with open(extra, encoding="utf-8") as fh:
            ex = json.load(fh)
        runs = runs + ex.get("thompson_main", [])
    ucb = os.path.join(ROOT, "data", "processed", "ucb.json")
    if os.path.exists(ucb):
        with open(ucb, encoding="utf-8") as fh:
            runs = runs + json.load(fh)["runs"]

    by = {}
    idmap = {v.lower(): k for k, v in SCHED_LABEL.items()}
    for r in runs:
        sid = idmap.get(r["scheduler"].lower(), r["scheduler"])
        by.setdefault((r["scenario"], sid), []).append(r)

    summary = {"meta": meta, "groups": {}, "paired": {}}
    for (scen, sched), rs in by.items():
        g = {}
        for m in METRICS:
            vals = [r[m] for r in rs if r.get(m) is not None]
            mean, ci = ci95(vals)
            g[m] = {"mean": mean, "ci": ci, "n": len(vals), "vals": vals}
        if scen == "recovery":
            rec = [x for x in (recovery_time_ms(r) for r in rs) if x is not None]
            mean, ci = ci95(rec)
            g["recovery_ms"] = {"mean": mean, "ci": ci, "n": len(rec), "vals": rec}
        summary["groups"][f"{scen}|{sched}"] = g

    # paired comparisons (TRIDENT vs each baseline, same seed)
    baselines = ["minrtt", "rr", "blest", "ecf", "ecf2ts"]
    for m in METRICS:
        for base in baselines:
            key = f"{m}|vs|{base}"
            per_scen = {}
            for scen in meta["scenarios"]:
                t = {r["seed"]: r[m] for r in by.get((scen, "trident"), [])
                     if r.get(m) is not None}
                b = {r["seed"]: r[m] for r in by.get((scen, base), [])
                     if r.get(m) is not None}
                seeds = sorted(set(t) & set(b))
                if len(seeds) < 2:
                    continue
                per_scen[scen] = paired([t[s] - b[s] for s in seeds])
            summary["paired"][key] = per_scen

    # ------------------------------------------------ ECF+copy as a column
    ecf_path = os.path.join(ROOT, "data", "processed", "ecf_copy.json")
    if os.path.isfile(ecf_path):
        rows = json.load(open(ecf_path, encoding="utf-8"))["rows"]
        by = {}
        for r in rows:
            by.setdefault(r["scenario"], {}).setdefault(
                "lat_miss_ratio", []).append(r["lat_miss_ratio"])
            by[r["scenario"]].setdefault(
                "lat_p99_ms", []).append(r["lat_p99_ms"])
        for scen, mets in by.items():
            for met, vals in mets.items():
                mean, ci = ci95(vals)
                summary["groups"].setdefault(scen + "|ecf_copy", {})[met] = {
                    "mean": mean, "ci": ci, "n": len(vals), "vals": vals}

    os.makedirs(os.path.join(ROOT, "data", "processed"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "processed", "summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1)

    # ---------------------------------------------------------------- tables
    outdir = os.path.join(ROOT, "output", "tables")
    os.makedirs(outdir, exist_ok=True)
    scheds = ["minrtt", "rr", "blest", "ecf", "ecf2ts", "ucb", "ecf_copy", "trident"]
    scen_order = [s for s in meta["scenarios"]]

    def table(metrics, fname, caption, label):
        lines = []
        ncol = len(scheds)
        short = {"lat_miss_ratio": "miss (\\%)",
                 "lat_p99_ms": "$p_{99}$ (ms)",
                 "goodput_mbps": "goodput (Mb/s)",
                 "obj_miss_ratio": "object miss (\\%)",
                 "waste_ratio": "ineff. (\\%)"}
        lines.append("\\begin{table*}[t]")
        lines.append("\\centering")
        lines.append(f"\\caption{{{caption}}}")
        lines.append(f"\\label{{{label}}}")
        lines.append("\\footnotesize")
        lines.append("\\setlength{\\tabcolsep}{1.9pt}")
        lines.append("\\begin{tabular}{ll" + "c" * ncol + "}")
        lines.append("\\toprule")
        head = " & ".join(["", ""] + [f"\\textbf{{{SCHED_LABEL[s]}}}" for s in scheds])
        lines.append(head + " \\\\")
        lines.append("\\midrule")
        for scen in scen_order:
            for k, (m, (name, scale)) in enumerate(metrics.items()):
                # goodput is maximised, every other column is minimised
                direction = "max" if m == "goodput_mbps" else "min"
                rounded = {}
                for s in scheds:
                    g = summary["groups"].get(f"{scen}|{s}")
                    if g and m in g and g[m]["mean"] is not None:
                        rounded[s] = round(g[m]["mean"] * scale, 1)
                best = None
                if rounded:
                    best = ((max if direction == "max" else min)(rounded.values()))
                cells = []
                for s in scheds:
                    g = summary["groups"].get(f"{scen}|{s}")
                    if not g or m not in g or g[m]["mean"] is None:
                        cells.append("--")
                        continue
                    txt = fmt(g[m]["mean"], g[m]["ci"], scale)
                    if rounded.get(s) == best:
                        txt = "\\textbf{" + txt + "}"
                    cells.append(txt)
                if k == 0:
                    lab = (f"\\multirow{{{len(metrics)}}}{{*}}"
                           f"{{{SCEN_LABEL[scen]}}}")
                else:
                    lab = ""
                lines.append(lab + " & " + short.get(m, name) + " & "
                             + " & ".join(cells) + " \\\\")
            lines.append("\\midrule")
        lines[-1] = "\\bottomrule"
        lines.append("\\end{tabular}")
        lines.append("\\end{table*}")
        with open(os.path.join(outdir, fname), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        print("wrote", fname)

    table({"lat_miss_ratio": METRICS["lat_miss_ratio"],
           "lat_p99_ms": METRICS["lat_p99_ms"]},
          "tab_main.tex",
          "Deadline-critical traffic: mean over sixteen seeds, best in bold.  The"
          " $\\pm$ is the 95\\,\\% $t$-interval over seeds; the intervals of the"
          " headline comparisons are quoted in the text.",
          "tab:main")

    table({"goodput_mbps": METRICS["goodput_mbps"],
           "obj_miss_ratio": METRICS["obj_miss_ratio"],
           "waste_ratio": METRICS["waste_ratio"]},
          "tab_throughput.tex",
          "Throughput class and overhead: mean over sixteen seeds, best in bold (a $\\pm$"
          " marks the 95\\,\\% $t$-interval over seeds; headline intervals are"
          " quoted in the text).",
          "tab:throughput")
    _p = os.path.join(outdir, "tab_throughput.tex")
    _t = open(_p, encoding="utf-8").read().replace(
        "\\footnotesize", "\\scriptsize")
    for _a, _b in (("\\textbf{minRTT}", "\\textbf{mRTT}"),
                   ("\\textbf{ECF+2TS}", "\\textbf{ECF2}"),
                   ("\\textbf{UCB-bandit}", "\\textbf{UCB}"),
                   ("\\textbf{TRIDENT}", "\\textbf{TRID}"),
                   ("\\textbf{Round-robin}", "\\textbf{RR}"),
                   ("\\setlength{\\tabcolsep}{1.9pt}",
                    "\\setlength{\\tabcolsep}{1.5pt}")):
        _t = _t.replace(_a, _b)
    _t = _t.replace("best in bold (a $\\pm$",
                    "best in bold; mRTT = minRTT, ECF2 = ECF+2TS, "
                    "UCB = UCB-bandit, TRID = TRIDENT (a $\\pm$")
    open(_p, "w", encoding="utf-8").write(_t)


    # ablation table
    abl_scen = meta["ablations"]["scenarios"]
    abl_sched = ["trident"] + meta["ablations"]["schedulers"]
    lines = ["\\begin{table*}[t]", "\\centering",
             "\\caption{Mechanism ablation (mean $\\pm$ 95\\% CI over sixteen seeds).  "
             "noRed, noProbeGuard and noStateMachine remove the "
             "redundancy, the probe guard, or the state machine alone; "
             "toMinimal strips the class rules together with the guard and the "
             "state machine, leaving the minimal policy.}",
             "\\label{tab:ablation}", "\\scriptsize", "\\setlength{\\tabcolsep}{2.2pt}",
             "\\begin{tabular}{l" + "c" * len(abl_sched) + "}", "\\toprule",
             " & ".join([""] + [f"\\textbf{{{ABL_SHORT.get(s, SCHED_LABEL[s])}}}" for s in abl_sched]) + " \\\\",
             "\\midrule"]
    for m in ["lat_miss_ratio", "lat_p99_ms", "obj_miss_ratio", "redun_ratio"]:
        name, scale = METRICS[m]
        safe = name.replace("%", "\\%")
        lines.append(f"\\multicolumn{{{len(abl_sched) + 1}}}{{l}}{{\\emph{{{safe}}}}} \\\\")
        for scen in abl_scen:
            cells = []
            for s in abl_sched:
                g = summary["groups"].get(f"{scen}|{s}")
                cells.append("--" if not g or g[m]["mean"] is None
                             else fmt(g[m]["mean"], g[m]["ci"], scale))
            lines.append(f"{SCEN_LABEL[scen]} & " + " & ".join(cells) + " \\\\")
        lines.append("\\midrule")
    lines[-1] = "\\bottomrule"
    lines += ["\\end{tabular}", "\\end{table*}"]
    with open(os.path.join(outdir, "tab_ablation.tex"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote tab_ablation.tex")

    # console report
    print("\n== paired TRIDENT vs ECF (latency miss, pp) ==")
    for scen, res in summary["paired"]["lat_miss_ratio|vs|ecf"].items():
        print(f"  {scen:10s} {res['mean']*100:+6.2f}pp "
              f"[{res['lo']*100:+6.2f}, {res['hi']*100:+6.2f}] "
              f"{'SIG' if res['sig'] else 'ns'}")
    print("\n== paired TRIDENT vs minRTT (latency miss, pp) ==")
    for scen, res in summary["paired"]["lat_miss_ratio|vs|minrtt"].items():
        print(f"  {scen:10s} {res['mean']*100:+6.2f}pp "
              f"[{res['lo']*100:+6.2f}, {res['hi']*100:+6.2f}] "
              f"{'SIG' if res['sig'] else 'ns'}")
    print("\n== recovery time (ms) ==")
    for s in scheds:
        g = summary["groups"].get(f"recovery|{s}", {}).get("recovery_ms")
        if g and g["mean"] is not None:
            print(f"  {s:10s} {g['mean']:7.1f} +/- {g['ci']:5.1f}")


if __name__ == "__main__":
    main()
