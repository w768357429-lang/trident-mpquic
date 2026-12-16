"""Generate the paper's figures from the experiment results.

Figures
-------
fig_motivation.pdf : why smoothing fails / where the state machine fires
                     (mmWave blockage: path rate, RTT, detector state)
fig_cdf.pdf        : latency CCDF for the mmWave scenario
fig_scenarios.pdf  : deadline-miss ratio per scenario (bars + CI)
fig_ablation.pdf   : mechanism ablation
fig_recovery.pdf   : per-path goodput around the outage (recovery)
"""
from __future__ import annotations

import json
import os
import statistics
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from mpquic.model import SCENARIOS  # noqa: E402
from mpquic.sim import Engine  # noqa: E402

OUT = os.path.join(ROOT, "output", "figures")
os.makedirs(OUT, exist_ok=True)

C = {
    "minrtt": "#999999",
    "rr": "#CC79A7",
    "blest": "#56B4E9",
    "ecf": "#E69F00",
    "ecf2ts": "#009E73",
    "trident": "#0072B2",
    "trident_nored": "#D55E00",
    "trident_noguard": "#F0E442",
    "trident_nostate": "#8B4513",
}
LBL = {"minrtt": "minRTT", "rr": "Round-robin", "blest": "BLEST",
       "ecf": "ECF", "ecf2ts": "ECF+2TS", "trident": "TRIDENT",
       "trident_nored": "TRIDENT$-$noRed", "trident_noguard": "TRIDENT$-$noProbeGuard",
       "trident_nostate": "TRIDENT$-$toMinimal",
       "trident_nostateless": "TRIDENT$-$noStateMachine"}


def style():
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8,
        "axes.labelsize": 8,
        "axes.titlesize": 8,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.4,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    })


def load_summary():
    with open(os.path.join(ROOT, "data", "processed", "summary.json"),
              encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- figure 1
def fig_motivation():
    eng = Engine(SCENARIOS["mmwave"], seed=1000, sched_name="trident",
                 duration=20.0, warmup=3.0, trace=True)
    r = eng.run()
    ts = np.array(r["tseries"])
    t = ts[:, 0]
    P = 8  # fields per path in the trace rows
    def fld(k, j):
        return ts[:, 1 + P * k + j]
    bw0, srtt0 = fld(0, 4), fld(0, 0) * 1e3
    bw1, srtt1 = fld(1, 4), fld(1, 0) * 1e3
    st1 = fld(1, 3)
    m = (t > 8.0) & (t < 13.0)

    fig, axes = plt.subplots(2, 1, figsize=(3.3, 2.2), sharex=True,
                             gridspec_kw={"height_ratios": [1, 1], "hspace": 0.12})
    ax = axes[0]
    ax.plot(t[m], bw1[m], color=C["trident"], lw=0.9, label="mmWave rate")
    ax.plot(t[m], bw0[m], color=C["minrtt"], lw=0.7, ls="--", label="Wi-Fi rate")
    ax.set_ylabel("rate (Mb/s)")
    ax.set_ylim(-2, 70)
    ax.legend(loc="upper right", frameon=False, ncol=2, handlelength=1.4)

    ax = axes[1]
    ax.plot(t[m], srtt0[m], color=C["minrtt"], lw=0.8, label="Wi-Fi SRTT")
    ax.plot(t[m], srtt1[m], color=C["trident"], lw=0.8, label="mmWave SRTT")
    ax.set_ylabel("RTT (ms)")
    ax.set_xlabel("time (s)")
    ax.set_ylim(0, 120)
    ax.legend(loc="upper left", frameon=False, ncol=2, handlelength=1.4)

    # shade intervals in which the detector did not call the mmWave path healthy
    prev = None
    start = None
    for ti, s in zip(t[m], st1[m]):
        if s != 0 and start is None:
            start = ti
        if s == 0 and start is not None:
            axes[0].axvspan(start, ti, color="#D55E00", alpha=0.12, lw=0)
            axes[1].axvspan(start, ti, color="#D55E00", alpha=0.12, lw=0)
            start = None
    fig.savefig(os.path.join(OUT, "fig_motivation.pdf"))
    plt.close(fig)
    print("fig_motivation.pdf")


# ---------------------------------------------------------------- figure 2
def fig_cdf():
    fig, ax = plt.subplots(figsize=(3.3, 2.0))
    styles = {"minrtt": ("#999999", "--", 0.9), "blest": ("#CC79A7", ":", 0.9),
              "ecf": ("#E69F00", "-.", 0.9), "trident": ("#0072B2", "-", 1.3)}
    for sched in ["minrtt", "blest", "ecf", "trident"]:
        eng = Engine(SCENARIOS["mmwave"], seed=1000, sched_name=sched,
                     duration=20.0, warmup=3.0, trace=False)
        eng.run()
        lat = np.sort(np.array(eng.lat_latencies) * 1e3)
        if lat.size == 0:
            continue
        y = 1.0 - np.arange(1, lat.size + 1) / lat.size
        col, ls, lw = styles[sched]
        ax.plot(lat, y, color=col, ls=ls, lw=lw, label=LBL[sched])
    ax.axvline(100.0, color="k", lw=0.7, ls=":")
    ax.text(103, 0.5, "deadline", fontsize=6.5, rotation=90, va="center")
    ax.set_xlabel("request latency (ms)")
    ax.set_ylabel("CCDF")
    ax.set_yscale("log")
    ax.set_xlim(0, 400)
    ax.set_ylim(1e-3, 1.2)
    ax.legend(loc="upper right", frameon=False, ncol=1)
    fig.savefig(os.path.join(OUT, "fig_cdf.pdf"))
    plt.close(fig)
    print("fig_cdf.pdf")


# ---------------------------------------------------------------- figure 3
def fig_scenarios():
    summ = load_summary()
    scen = summ["meta"]["scenarios"]
    scheds = ["minrtt", "blest", "ecf", "ecf2ts", "trident"]
    labels = {"homog": "homog.", "asym": "asym.", "mmwave": "mmWave",
              "wifi_int": "Wi-Fi", "delay_atk": "delay", "recovery": "outage",
              "trace": "trace"}
    fig, ax = plt.subplots(figsize=(7.0, 2.1))
    width = 0.8 / len(scheds)
    x = np.arange(len(scen))
    for k, s in enumerate(scheds):
        means, errs = [], []
        for sc in scen:
            g = summ["groups"][f"{sc}|{s}"]["lat_miss_ratio"]
            means.append(g["mean"] * 100)
            errs.append(g["ci"] * 100)
        ax.bar(x + k * width - 0.4 + width / 2, means, width,
               yerr=errs, capsize=1.5, color=C[s], label=LBL[s],
               error_kw={"lw": 0.5, "capthick": 0.5})
    ax.set_xticks(x)
    ax.set_xticklabels([labels.get(s, s) for s in scen])
    ax.set_ylabel("deadline-miss ratio (%)")
    ax.set_xlabel("scenario")
    ax.legend(frameon=False, ncol=5, loc="upper left",
              bbox_to_anchor=(0, 1.18), handlelength=1.2, columnspacing=1.0)
    fig.savefig(os.path.join(OUT, "fig_scenarios.pdf"))
    plt.close(fig)
    print("fig_scenarios.pdf")


# ---------------------------------------------------------------- figure 4
def fig_ablation():
    summ = load_summary()
    scen = summ["meta"]["ablations"]["scenarios"]
    scheds = ["trident", "trident_nored", "trident_noguard", "trident_nostate"]
    labels = {"mmwave": "mmWave", "wifi_int": "Wi-Fi bursts",
              "recovery": "outage"}
    fig, axes = plt.subplots(1, 2, figsize=(3.3, 1.9))
    width = 0.8 / len(scheds)
    x = np.arange(len(scen))
    for j, (m, title, scale) in enumerate([
            ("lat_miss_ratio", "deadline miss (%)", 100),
            ("lat_p99_ms", "p99 latency (ms)", 1)]):
        ax = axes[j]
        for k, s in enumerate(scheds):
            means, errs = [], []
            for sc in scen:
                g = summ["groups"][f"{sc}|{s}"][m]
                means.append(g["mean"] * scale)
                errs.append(g["ci"] * scale)
            ax.bar(x + k * width - 0.4 + width / 2, means, width, yerr=errs,
                   color=C[s], capsize=1.2, error_kw={"lw": 0.4})
        ax.set_xticks(x)
        ax.set_xticklabels([labels[s] for s in scen], fontsize=6, rotation=10)
        ax.set_title(title, fontsize=7)
    handles = [mpatches.Patch(color=C[s], label=LBL[s]) for s in scheds]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False,
               bbox_to_anchor=(0.5, -0.06), fontsize=6, handlelength=1.0)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(OUT, "fig_ablation.pdf"))
    plt.close(fig)
    print("fig_ablation.pdf")


# ---------------------------------------------------------------- figure 5
def fig_budget():
    path = os.path.join(ROOT, "data", "processed", "sweep_redun.json")
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    rows = doc["rows"]
    fig, ax = plt.subplots(figsize=(3.3, 2.0))
    style_map = {"mmwave": ("o", C["trident"]), "wifi_int": ("s", C["ecf"]),
                 "delay_atk": ("^", C["trident_nostate"])}
    names = {"mmwave": "mmWave", "wifi_int": "Wi-Fi bursts",
             "delay_atk": "delay injection"}
    for scen in doc["scenarios"]:
        caps = sorted({r["cap"] for r in rows if r["scenario"] == scen})
        xs, ys = [], []
        for cap in caps:
            sel = [r for r in rows if r["scenario"] == scen and r["cap"] == cap]
            xs.append(np.mean([r["redun_ratio"] for r in sel]) * 100)
            ys.append(np.mean([r["lat_miss_ratio"] for r in sel]) * 100)
        marker, color = style_map[scen]
        ax.plot(xs, ys, marker=marker, color=color, lw=1.0, ms=3.0,
                label=names[scen])
    ax.axvline(0.25, color="k", lw=0.6, ls=":")
    ax.text(0.35, ax.get_ylim()[1] * 0.85, "default cap", fontsize=6)
    ax.set_xlabel("redundancy overhead (% of bytes)")
    ax.set_ylabel("deadline-miss ratio (%)")
    ax.set_xscale("symlog", linthresh=0.05)
    ax.legend(frameon=False, loc="upper right")
    fig.savefig(os.path.join(OUT, "fig_budget.pdf"))
    plt.close(fig)
    print("fig_budget.pdf")


if __name__ == "__main__":
    style()
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    panels = {
        "motivation": [fig_motivation],
        "cdf": [fig_cdf],
        "scenarios": [fig_scenarios],
        "ablation": [fig_ablation],
        "recovery": [],
        "budget": [fig_budget],
    }
    for name, fns in panels.items():
        if which in ("all", name):
            for fn in fns:
                fn()
