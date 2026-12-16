"""Emit the paired-difference table (TRIDENT vs ECF / minRTT) with 95% CIs."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = json.load(open(os.path.join(ROOT, "data", "processed", "summary.json"),
                   encoding="utf-8"))
P = S["paired"]
SCEN = [("homog", "Homogeneous"), ("asym", "Asymmetric"),
        ("mmwave", "mmWave blockage"), ("wifi_int", "Wi-Fi bursts"),
        ("delay_atk", "Delay injection"), ("recovery", "Outage + recovery"),
        ("trace", "LTE trace")]
COLS = [(r"lat_miss_ratio|vs|ecf", "\\shortstack{$\\Delta$miss\\\\ECF (pp)}", 100),
        (r"lat_p99_ms|vs|ecf", "\\shortstack{$\\Delta p_{99}$\\\\ECF (ms)}", 1),
        (r"lat_miss_ratio|vs|minrtt", "\\shortstack{$\\Delta$miss\\\\minRTT (pp)}", 100),
        (r"lat_p99_ms|vs|minrtt", "\\shortstack{$\\Delta p_{99}$\\\\minRTT (ms)}", 1)]

def num(v):
    """Two decimals, three when the value would otherwise print as 0.00."""
    return f"{v:+.3f}" if 0 < abs(v) < 0.005 else f"{v:+.2f}"
    

out = [r"\begin{table*}[t]", r"\centering",
       r"\caption{Paired differences of \sys{} against ECF and minRTT "
       r"(mean and 95\,\% interval half-width over sixteen seeds; an interval excludes zero when $|$mean$|$ exceeds the half-width).  Negative is better.}",
       r"\label{tab:paired}", r"\scriptsize",
       r"\setlength{\tabcolsep}{2pt}",
       r"\begin{tabular}{lcccc}", r"\toprule",
       " & ".join([""] + [c[1] for c in COLS]) + r" \\", r"\midrule"]
for key, label in SCEN:
    cells = []
    for pkey, _, scale in COLS:
        d = P.get(pkey, {}).get(key)
        if not d or d["mean"] is None:
            cells.append("--")
            continue
        half = (d["hi"] - d["lo"]) / 2 * scale
        h = f"{abs(half):.3f}" if 0 < abs(half) < 0.005 else f"{abs(half):.2f}"
        cells.append(f"{num(d['mean']*scale)} $\\pm${h}")
    out.append(f"{label} & " + " & ".join(cells) + r" \\")
out += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
path = os.path.join(ROOT, "output", "tables", "tab_paired.tex")
open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")
print("wrote", path)
