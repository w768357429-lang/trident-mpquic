"""Figures for the timeline and sensitivity panels:
  fig_timeline    -- one mmWave blockage: true rate, path state, duplicates sent
  fig_sensitivity -- miss ratio vs redundancy cap and vs request rate
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import Patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output", "figures")

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 9,
    "axes.labelsize": 9,
    "axes.titlesize": 8.5,
    "legend.fontsize": 8,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "axes.linewidth": 0.6,
    "lines.linewidth": 1.1,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
})

# ---------------------------------------------------------------- timeline
doc = json.load(open(os.path.join(ROOT, "data", "processed", "timeline.json")))
ts = doc["tseries"]
mi = doc["paths"].index("mmwave")
BLK = 10
t = [r[0] for r in ts]
# fields per path: 0 srtt, 1 rtt_fast, 2 rtt_slow, 3 state, 4 bw,
# 5 inflight, 6 cwnd, 7 credit, 8 dup_sent, 9 s_plus
bw = [r[1 + mi * BLK + 4] for r in ts]
state = [int(round(r[1 + mi * BLK + 3])) for r in ts]
dup = [r[1 + mi * BLK + 8] for r in ts]

lo, hi = 8.4, 11.0
sel = [i for i, x in enumerate(t) if lo <= x <= hi]
tt = [t[i] for i in sel]

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(3.4, 2.7), sharex=True,
                               gridspec_kw={"height_ratios": [1.2, 1],
                                                "hspace": 0.55})
for j in range(len(sel) - 1):
    s = state[sel[j]]
    if s == 0:
        continue
    ax1.axvspan(t[sel[j]], t[sel[j + 1]],
                color="#f4a582" if s == 1 else "#ca0020",
                alpha=0.07 if s == 1 else 0.10, lw=0, zorder=0)
ax1.plot(tt, [bw[i] for i in sel], color="black", lw=1.2, zorder=3,
         path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
ax1.set_ylabel("mmWave rate (Mb/s)")
ax1.set_ylim(-2, 76)
ax1.text(0.02, 0.97, "(a)", transform=ax1.transAxes, fontsize=9, va="top")
ax1.tick_params(labelbottom=True)

d0 = dup[sel[0]]
ax2.step(tt, [dup[i] - d0 for i in sel], where="post",
         color="#7b3294", lw=1.2)
ax2.set_ylabel("copies sent (cumulative)")
ax2.set_xlabel("time (s)")
ax2.set_ylim(-2, 58)
ax2.text(0.02, 0.97, "(b)", transform=ax2.transAxes, fontsize=9, va="top")

ax1.text(9.72, 30, "outage", rotation=90, color="#ca0020", fontsize=7,
         ha="center", va="center")
for t_mark, lab in ((8.939, "$t_0$"), (9.303, "detected"),
                    (9.883, "recovered")):
    ax1.axvline(t_mark, color="0.45", lw=0.6, ls=":")
    ax1.text(t_mark, 70, lab, fontsize=5.5, color="0.35", ha="center",
             va="bottom", rotation=0)

fig.align_ylabels()
fig.savefig(os.path.join(OUT, "fig_timeline.pdf"))
plt.close(fig)
print("wrote fig_timeline.pdf")

# ------------------------------------------------------------- sensitivity
sw = json.load(open(os.path.join(ROOT, "data", "processed", "sweep_redun.json")))["rows"]
mm = [r for r in sw if r["scenario"] == "mmwave"]
caps = sorted({r["cap"] for r in mm})
nodupe = [c for c in caps if c == 0.0]
miss0 = 100 * sum(r["lat_miss_ratio"] for r in mm if r["cap"] == 0.0) / len(
    [r for r in mm if r["cap"] == 0.0]) if nodupe else None
xs, ys = [], []
for c in caps:
    if c == 0.0:
        continue
    sel = [r for r in mm if r["cap"] == c]
    xs.append(100 * c)
    ys.append(100 * sum(r["lat_miss_ratio"] for r in sel) / len(sel))

ex = json.load(open(os.path.join(ROOT, "data", "processed", "extra2.json")))["rate"]
ex = ex + json.load(open(os.path.join(ROOT, "data", "processed", "rate_copy.json")))["rows"]
rates = sorted({r["lat_rate"] for r in ex if r["scenario"] == "mmwave"})


def curve(sched):
    out = []
    for rt in rates:
        sel = [r for r in ex if r["scenario"] == "mmwave"
               and r["scheduler"] == sched and r["lat_rate"] == rt]
        out.append(100 * sum(r["lat_miss_ratio"] for r in sel) / len(sel))
    return out


fig, (a, b) = plt.subplots(1, 2, figsize=(3.5, 1.75),
                           gridspec_kw={"wspace": 0.45})
if miss0 is not None:
    a.axhline(miss0, color="0.45", lw=0.8, ls=":")
    a.text(0.115, miss0 - 0.035, "no copies", ha="left", va="top",
           fontsize=6.5, color="0.35")
a.axvline(15, color="0.55", lw=0.8, ls="--")
a.text(13.5, 2.10, "15 % cap", fontsize=6.5, color="0.4", va="top", ha="right")
a.plot(xs, ys, "o-", ms=2.6, lw=1.3, color="#0072B2")
a.set_xscale("log")
a.set_xlim(0.08, 130)
a.set_ylim(1.10, 2.14)
a.set_xlabel("redundancy cap (%)")
a.set_ylabel("miss ratio (%)")
a.text(0.03, 0.94, "(a)", transform=a.transAxes, fontsize=9, va="top")

b.plot(rates, curve("trident"), "s-", ms=2.6, lw=1.3, color="#0072B2",
       label="TRIDENT")
b.plot(rates, curve("ecf"), "^-.", ms=2.6, lw=1.0, color="#E69F00",
       label="ECF")
b.plot(rates, curve("ecf_copy"), "v:", ms=2.4, lw=1.1, color="#009E73",
       label="ECF+copy")
b.set_xscale("log")
b.set_xlabel("request rate (s$^{-1}$)")
b.set_ylabel("miss ratio (%)")
b.text(0.97, 0.95, "(b)", transform=b.transAxes, fontsize=9, va="top", ha="right")
tr_v, ecf_v = curve("trident"), curve("ecf")
cp_v = curve("ecf_copy")
lo = min(tr_v + ecf_v + cp_v)
hi = max(tr_v + ecf_v + cp_v)
b.set_xlim(30, 9000)
b.set_ylim(max(0.0, lo - 0.08), hi + 0.12)
b.legend(loc="lower left", frameon=False, fontsize=6.0, handlelength=1.4,
         borderaxespad=0.15, labelspacing=0.25)
fig.subplots_adjust(left=0.10, right=0.99, bottom=0.22, top=0.90, wspace=0.40)
fig.savefig(os.path.join(OUT, "fig_sensitivity.pdf"))
plt.close(fig)
print("wrote fig_sensitivity.pdf")
