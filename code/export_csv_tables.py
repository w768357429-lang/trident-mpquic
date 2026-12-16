"""Export the archived summary records to CSV tables.

Usage:
  python code/export_csv_tables.py
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "output", "tables")

SCEN = [
    ("homog", "Homogeneous"),
    ("asym", "Asymmetric"),
    ("mmwave", "mmWave blockage"),
    ("wifi_int", "Wi-Fi bursts"),
    ("delay_atk", "Delay injection"),
    ("recovery", "Outage + recovery"),
    ("trace", "LTE trace"),
]
MAIN_SCHED = [
    ("minrtt", "minRTT"),
    ("rr", "Round-robin"),
    ("blest", "BLEST"),
    ("ecf", "ECF"),
    ("ecf2ts", "ECF+2TS"),
    ("ucb", "UCB-bandit"),
    ("ecf_copy", "ECF+copy"),
    ("trident", "TRIDENT"),
]
ABL_SCHED = [
    ("trident", "TRIDENT"),
    ("trident_nored", "noRed"),
    ("trident_noguard", "noProbeGuard"),
    ("trident_nostate", "toMinimal"),
    ("trident_nostateless", "noStateMachine"),
]


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return json.load(fh)


def pm(v, scale, nd):
    m = v["mean"] * scale
    h = v["ci"] * scale
    return f"{m:.{nd}f} +/-{h:.{nd}f}"


def main():
    os.makedirs(OUT, exist_ok=True)
    summary = load("summary.json")

    with open(os.path.join(OUT, "table4_main.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Scenario", "Metric"] + [lab for _, lab in MAIN_SCHED])
        for scen, lab in SCEN:
            for met, mname, scale, nd in [
                ("lat_miss_ratio", "miss (%)", 100.0, 2),
                ("lat_p99_ms", "p_99 (ms)", 1.0, 1),
            ]:
                row = [lab, mname]
                for key, _ in MAIN_SCHED:
                    g = summary["groups"].get(f"{scen}|{key}", {}).get(met)
                    row.append(pm(g, scale, nd) if g else "")
                w.writerow(row)

    paired_cols = [
        ("lat_miss_ratio|vs|ecf", "dMiss_ECF_pp", 100.0),
        ("lat_p99_ms|vs|ecf", "dp99_ECF_ms", 1.0),
        ("lat_miss_ratio|vs|minrtt", "dMiss_minRTT_pp", 100.0),
        ("lat_p99_ms|vs|minrtt", "dp99_minRTT_ms", 1.0),
    ]
    with open(os.path.join(OUT, "table5_paired.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Scenario"] + [c[1] for c in paired_cols])
        for scen, lab in SCEN:
            row = [lab]
            for pkey, _, scale in paired_cols:
                d = summary["paired"].get(pkey, {}).get(scen)
                if not d:
                    row.append("")
                    continue
                m = d["mean"] * scale
                half = (d["hi"] - d["lo"]) / 2.0 * scale
                nd = 3 if 0 < abs(m) < 0.005 or 0 < abs(half) < 0.005 else 2
                row.append(f"{m:+.{nd}f} +/-{abs(half):.{nd}f}")
            w.writerow(row)

    abl_scen = ["mmwave", "wifi_int", "recovery"]
    abl_lab = dict(SCEN)
    with open(os.path.join(OUT, "table9_ablation.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Scenario", "Metric"] + [lab for _, lab in ABL_SCHED])
        for scen in abl_scen:
            for met, mname, scale, nd in [
                ("lat_miss_ratio", "miss (%)", 100.0, 2),
                ("lat_p99_ms", "p_99 (ms)", 1.0, 1),
                ("obj_miss_ratio", "object miss (%)", 100.0, 2),
                ("redun_ratio", "redundancy (%)", 100.0, 2),
            ]:
                row = [abl_lab[scen], mname]
                for key, _ in ABL_SCHED:
                    g = summary["groups"].get(f"{scen}|{key}", {}).get(met)
                    row.append(f"{g['mean']*scale:.{nd}f}+/-{g['ci']*scale:.{nd}f}" if g else "")
                w.writerow(row)

    mf = load("multiflow_summary.json")
    mf_rows = [
        ("1 flow, 40 Mb/s", "mf1_load40"),
        ("2 flows, 40 Mb/s", "mf2_load50"),
        ("4 flows, 40 Mb/s", "mf4_load50"),
        ("4 flows, 80 Mb/s", "mf4_load100"),
    ]
    mf_cols = [("ecf", "ECF"), ("ecf+copy", "ECF+copy"), ("trident", "TRIDENT")]
    with open(os.path.join(OUT, "table13_multiflow.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Configuration"] + [lab for _, lab in mf_cols])
        for label, cfg in mf_rows:
            row = [label]
            for key, _ in mf_cols:
                g = mf["groups"].get(f"{cfg}|{key}")
                row.append(f"{100*g['miss']:.2f}/{g['p99']:.1f}" if g else "")
            w.writerow(row)

    src = os.path.join(OUT, "table2_scenarios.csv")
    dst = os.path.join(OUT, "table3_scenarios.csv")
    if os.path.isfile(src) and src != dst:
        with open(src, encoding="utf-8") as fh:
            text = fh.read()
        with open(dst, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    src = os.path.join(OUT, "table6_sensitivity.csv")
    dst = os.path.join(OUT, "table11_sensitivity.csv")
    if os.path.isfile(src) and src != dst:
        with open(src, encoding="utf-8") as fh:
            text = fh.read()
        with open(dst, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    print("wrote CSV tables in", OUT)


if __name__ == "__main__":
    main()