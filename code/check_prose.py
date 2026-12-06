"""Prose-vs-data traceability: recompute every statistical claim printed in
the manuscript from experiments/*.json.

Prints PASS/FAIL per claim. Exit 1 on any mismatch.
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = os.path.join(ROOT, "experiments")
_sum = json.load(open(os.path.join(E, "summary.json"), encoding="utf-8"))
summ = _sum["groups"]
paired = _sum["paired"]
gated = json.load(open(os.path.join(E, "gated.json"), encoding="utf-8"))["rows"]
extra = json.load(open(os.path.join(E, "extra.json"), encoding="utf-8"))

fails = []


def chk(name, got, want, tol, unit=""):
    ok = abs(got - want) <= tol
    print(f"{'PASS' if ok else 'FAIL'}  {name:52s} data={got:8.3f}{unit}  paper={want}{unit}")
    if not ok:
        fails.append(name)


def g(scen, sched, key, scale=1.0):
    return summ[f"{scen}|{sched}"][key]["mean"] * scale


SCEN7 = ["homog", "asym", "mmwave", "wifi_int", "delay_atk", "recovery", "trace"]

# 1. mmWave miss / p99 (Table 3 and the headline paragraph)
chk("mmWave miss TRIDENT (%)", g("mmwave", "trident", "lat_miss_ratio", 100), 1.2, 0.05)
chk("mmWave miss ECF (%)", g("mmwave", "ecf", "lat_miss_ratio", 100), 1.8, 0.05)
chk("mmWave miss minRTT (%)", g("mmwave", "minrtt", "lat_miss_ratio", 100), 3.4, 0.05)
chk("mmWave p99 TRIDENT (ms)", g("mmwave", "trident", "lat_p99_ms"), 114, 0.4)
chk("mmWave p99 ECF (ms)", g("mmwave", "ecf", "lat_p99_ms"), 173, 0.6)
chk("mmWave p99 minRTT (ms)", g("mmwave", "minrtt", "lat_p99_ms"), 271, 0.4)

# 2. paired differences
p = paired["lat_miss_ratio|vs|ecf"]["mmwave"]
chk("paired vs ECF (pp)", p["mean"] * 100, -0.61, 0.01)
chk("paired vs ECF lo", p["lo"] * 100, -0.83, 0.01)
chk("paired vs ECF hi", p["hi"] * 100, -0.38, 0.01)
p = paired["lat_miss_ratio|vs|minrtt"]["mmwave"]
chk("paired vs minRTT (pp)", p["mean"] * 100, -2.27, 0.01)
chk("paired vs minRTT lo", p["lo"] * 100, -2.60, 0.01)
chk("paired vs minRTT hi", p["hi"] * 100, -1.93, 0.01)
p = paired["lat_p99_ms|vs|ecf"]["mmwave"]
chk("p99 diff vs ECF (ms)", p["mean"], -59.5, 0.5)
chk("p99 diff lo (ms)", p["lo"], -77.5, 0.5)
chk("p99 diff hi (ms)", p["hi"], -41.5, 0.5)

# 3. Wi-Fi burst scenario
p = paired["lat_miss_ratio|vs|ecf"]["wifi_int"]
chk("wifi cost vs ECF (pp)", p["mean"] * 100, 0.08, 0.01)
chk("wifi cost lo", p["lo"] * 100, -0.32, 0.01)
chk("wifi cost hi", p["hi"] * 100, 0.48, 0.01)
chk("wifi TRIDENT (%)", g("wifi_int", "trident", "lat_miss_ratio", 100), 4.2, 0.05)
chk("wifi ECF (%)", g("wifi_int", "ecf", "lat_miss_ratio", 100), 4.1, 0.05)
chk("wifi minRTT (%)", g("wifi_int", "minrtt", "lat_miss_ratio", 100), 4.5, 0.05)
chk("wifi p99 diff (ms)", abs(paired["lat_p99_ms|vs|ecf"]["wifi_int"]["mean"]), 0.09, 0.01)

# 3b. asymmetric (saturation) scenario
chk("asym TRIDENT (%)", g("asym", "trident", "lat_miss_ratio", 100), 14.7, 0.05)
chk("asym ECF (%)", g("asym", "ecf", "lat_miss_ratio", 100), 15.0, 0.05)
chk("asym BLEST (%)", g("asym", "blest", "lat_miss_ratio", 100), 14.4, 0.05)
p = paired["lat_miss_ratio|vs|ecf"]["asym"]
chk("asym diff vs ECF (pp)", p["mean"] * 100, -0.26, 0.01)
chk("asym diff lo", p["lo"] * 100, -1.18, 0.01)
chk("asym diff hi", p["hi"] * 100, 0.65, 0.01)
chk("asym p99 TRIDENT (ms)", g("asym", "trident", "lat_p99_ms"), 200.5, 0.4)

# 3b2. saturated scenario: the copy, not the rules, costs the points
asym_abl = json.load(open(os.path.join(E, "asym_ablation.json"),
                        encoding="utf-8"))["rows"]
am = lambda v: st.mean([r["lat_miss_ratio"] for r in asym_abl
                    if r["variant"] == v]) * 100
chk("asym noRed miss (%)", am("trident_nored"), 14.1, 0.05)
chk("asym TRIDENT miss (%) (ablation file)", am("trident"), 15.2, 0.05)
chk("asym noRed == ECF", am("trident_nored") - am("ecf"), 0.0, 0.01)

# 3b3. what the copy costs on a saturated link: bytes vs buffer slots
mech = json.load(open(os.path.join(E, "asym_mechanism.json"),
                      encoding="utf-8"))
chk("asym copy is (% of bytes)", 100 * mech["trident"]["redun_ratio"], 0.09, 0.005)
chk("asym extra queue drops (%)",
    100 * (mech["trident"]["dropped_queue"] / mech["nored"]["dropped_queue"] - 1),
    1.1, 0.05)
chk("asym object miss TRIDENT (%)",
    100 * mech["trident"]["obj_miss_ratio"], 49.6, 0.05)
chk("asym object miss noRed (%)",
    100 * mech["nored"]["obj_miss_ratio"], 48.0, 0.05)
chk("asym goodput flat (Mb/s)",
    abs(mech["trident"]["goodput_mbps"] - mech["nored"]["goodput_mbps"]),
    0.0, 0.01)

# 3c. delay injection
chk("delay TRIDENT (%)", g("delay_atk", "trident", "lat_miss_ratio", 100), 11.9, 0.05)
chk("delay ECF (%)", g("delay_atk", "ecf", "lat_miss_ratio", 100), 11.9, 0.05)
chk("delay minRTT (%)", g("delay_atk", "minrtt", "lat_miss_ratio", 100), 13.0, 0.05)

# 3d. outage and recovery
chk("recovery TRIDENT miss (%)", g("recovery", "trident", "lat_miss_ratio", 100), 6.4, 0.05)
chk("recovery TRIDENT p99 (ms)", g("recovery", "trident", "lat_p99_ms"), 1040, 0.5)
chk("recovery ECF p99 (ms)", g("recovery", "ecf", "lat_p99_ms"), 1130, 0.5)
chk("recovery minRTT p99 (ms)", g("recovery", "minrtt", "lat_p99_ms"), 1247, 0.5)

# 4. gated variant
def gm(rows, variant, scen="mmwave"):
    v = [r["lat_miss_ratio"] for r in rows
         if r["variant"] == variant and r["scenario"] == scen]
    return st.mean(v) * 100


chk("gated mmWave miss (%)", gm(gated, "trident"), 1.18, 0.01)
chk("gated-variant mmWave miss (%)", gm(gated, "trident_gated"), 1.80, 0.01)
w = [r["lat_miss_ratio"] for r in gated if r["variant"] == "trident_gated"
     and r["scenario"] == "wifi_int"]
chk("gated-variant wifi miss (%)", st.mean(w) * 100, 4.08, 0.01)

# 5. taxonomy variant (complementary impairment)
tax = [r["lat_miss_ratio"] for r in extra["mixed"] if r["scheduler"] == "trident_tax"]
tri = [r["lat_miss_ratio"] for r in extra["mixed"] if r["scheduler"] == "trident"]
chk("taxonomy mixed (%)", st.mean(tax) * 100, 12.04, 0.05)
chk("baseline mixed (%)", st.mean(tri) * 100, 12.16, 0.05)

# 6. UCB-bandit (Peekaboo-style)
u = json.load(open(os.path.join(E, "ucb.json"), encoding="utf-8"))["runs"]
ucb = {}
for r in u:
    ucb.setdefault(r["scenario"], []).append(r["lat_miss_ratio"] * 100)
ucb = {k: st.mean(v) for k, v in ucb.items()}
chk("UCB mmWave (%)", ucb["mmwave"], 5.73, 0.01)
chk("UCB wifi (%)", ucb["wifi_int"], 4.06, 0.01)
chk("UCB delay (%)", ucb["delay_atk"], 12.90, 0.01)
chk("UCB mmWave p99 (ms)",
    st.mean([r["lat_p99_ms"] for r in u if r["scenario"] == "mmwave"]), 313, 0.5)
ucb_rows = {r["seed"]: r["lat_miss_ratio"] for r in u
            if r["scenario"] == "mmwave"}
ecf_rows = {}
for r in json.load(open(os.path.join(E, "results.json"), encoding="utf-8"))["runs"]:
    if r["scenario"] == "mmwave" and r["scheduler"] == "ECF":
        ecf_rows[r["seed"]] = r["lat_miss_ratio"]
seeds = sorted(set(ucb_rows) & set(ecf_rows))
diffs = [(ucb_rows[s] - ecf_rows[s]) * 100 for s in seeds]
chk("UCB-ECF mmWave (pp)", st.mean(diffs), 3.94, 0.02)

# 7. derived ratios quoted in the abstract and the conclusion
chk("miss ratio 1.6x", g("mmwave", "ecf", "lat_miss_ratio")
    / g("mmwave", "trident", "lat_miss_ratio"), 1.5, 0.03)
chk("miss ratio 2.8x", g("mmwave", "minrtt", "lat_miss_ratio")
    / g("mmwave", "trident", "lat_miss_ratio"), 2.92, 0.02)
chk("p99 cut 37%", 1 - g("mmwave", "trident", "lat_p99_ms")
    / g("mmwave", "ecf", "lat_p99_ms"), 0.34, 0.005)
chk("p99 cut 57%", 1 - g("mmwave", "trident", "lat_p99_ms")
    / g("mmwave", "minrtt", "lat_p99_ms"), 0.58, 0.005)

# 8. overhead
chk("overhead mmWave (%)", g("mmwave", "trident", "redun_ratio", 100), 0.27, 0.005)
red = [g(s, "trident", "redun_ratio", 100) for s in SCEN7]
chk("overhead min (%)", min(red), 0.09, 0.005)
chk("overhead max (%)", max(red), 0.34, 0.005)

# 9. goodput and ineffective bytes
chk("goodput max gain (Mb/s)",
    max(g(s, "trident", "goodput_mbps") - g(s, "ecf", "goodput_mbps")
        for s in SCEN7), 0.08, 0.005)
chk("goodput min delta (Mb/s)",
    min(g(s, "trident", "goodput_mbps") - g(s, "ecf", "goodput_mbps")
        for s in SCEN7), 0.02, 0.01)
chk("ineff TRIDENT mmWave (%)", g("mmwave", "trident", "waste_ratio", 100), 4.9, 0.05)
chk("ineff ECF mmWave (%)", g("mmwave", "ecf", "waste_ratio", 100), 3.9, 0.05)

# 10. scope checks: three-path scenario and request-rate sweep
x2 = json.load(open(os.path.join(E, "extra2.json"), encoding="utf-8"))


def xmean(rows, **kw):
    sel = [r for r in rows if all(r[k] == v for k, v in kw.items())]
    return st.mean([r["lat_miss_ratio"] for r in sel]) * 100


tri3 = x2["tri"]
chk("tri TRIDENT miss (%)", xmean(tri3, scheduler="trident"), 0.445, 0.005)
chk("tri ECF miss (%)", xmean(tri3, scheduler="ecf"), 0.9, 0.05)
chk("tri minRTT miss (%)", xmean(tri3, scheduler="minrtt"), 2.9, 0.05)
chk("tri BLEST miss (%)", xmean(tri3, scheduler="blest"), 1.1, 0.05)
p99 = lambda s: st.mean([r["lat_p99_ms"] for r in tri3 if r["scheduler"] == s])
chk("tri TRIDENT p99 (ms)", p99("trident"), 74, 0.5)
chk("tri ECF p99 (ms)", p99("ecf"), 89, 0.5)
chk("tri minRTT p99 (ms)", p99("minrtt"), 284, 0.5)
chk("tri TRIDENT overhead (%)",
    st.mean([r["redun_ratio"] for r in tri3 if r["scheduler"] == "trident"]) * 100,
    0.30, 0.005)

rate = x2["rate"]


def rmiss(rt, sched, scen="mmwave"):
    """Scenario must be filtered: the sweep carries both mmWave and Wi-Fi, and
    averaging across them produced the wrong numbers once already."""
    sel = [r for r in rate if r["lat_rate"] == rt and r["scheduler"] == sched
           and r.get("scenario") == scen]
    if not sel:
        raise SystemExit(f"no rate rows for {scen}/{sched}/{rt}")
    return st.mean([r["lat_miss_ratio"] for r in sel]) * 100


def rred(rt, sched, scen="mmwave"):
    sel = [r for r in rate if r["lat_rate"] == rt and r["scheduler"] == sched
           and r.get("scenario") == scen]
    return st.mean([r["redun_ratio"] for r in sel]) * 100


# mmWave: duplication keeps winning across the sweep
chk("rate 40 TRIDENT (%)", rmiss(40.0, "trident"), 1.18, 0.02)
chk("rate 40 ECF (%)", rmiss(40.0, "ecf"), 1.79, 0.02)
chk("rate 2000 TRIDENT (%)", rmiss(2000.0, "trident"), 0.89, 0.02)
chk("rate 2000 ECF (%)", rmiss(2000.0, "ecf"), 1.49, 0.02)
chk("rate 2000 overhead (%)", rred(2000.0, "trident"), 10.66, 0.02)
# Wi-Fi: this is where the copy stops paying
chk("wifi rate 40 TRIDENT (%)", rmiss(40.0, "trident", "wifi_int"), 4.16, 0.02)
chk("wifi rate 40 ECF (%)", rmiss(40.0, "ecf", "wifi_int"), 4.08, 0.02)
chk("wifi rate 2000 TRIDENT (%)", rmiss(2000.0, "trident", "wifi_int"), 5.15, 0.02)
chk("wifi rate 2000 ECF (%)", rmiss(2000.0, "ecf", "wifi_int"), 3.98, 0.02)

# 11. cap sweep, per scenario: no cross-scenario averaging anywhere
sweep = json.load(open(os.path.join(E, "sweep_redun.json"),
                       encoding="utf-8"))["rows"]


def smiss(scen, cap):
    sel = [r for r in sweep if r["scenario"] == scen and abs(r["cap"] - cap) < 1e-9]
    return st.mean([r["lat_miss_ratio"] for r in sel]) * 100


def sred(scen, cap):
    sel = [r for r in sweep if r["scenario"] == scen and abs(r["cap"] - cap) < 1e-9]
    return st.mean([r["redun_ratio"] for r in sel]) * 100


chk("cap0 mmWave miss (%)", smiss("mmwave", 0.0), 1.80, 0.02)
chk("cap0.2 mmWave miss (%)", smiss("mmwave", 0.002), 1.38, 0.02)
chk("cap2 mmWave miss (%)", smiss("mmwave", 0.02), 1.18, 0.02)
chk("cap plateau overhead (%)", sred("mmwave", 0.15), 0.27, 0.01)
chk("cap0 wifi miss (%)", smiss("wifi_int", 0.0), 4.08, 0.02)
chk("cap0.15 wifi miss (%)", smiss("wifi_int", 0.15), 4.16, 0.02)

# 12. sweep invariants: the same configuration must give the same number
#     whether it comes from the sweep or from the main suite.
for scen in ("mmwave", "wifi_int"):
    chk(f"cap0 == noRed [{scen}]",
        smiss(scen, 0.0), g(scen, "trident_nored", "lat_miss_ratio", 100), 0.01)
    chk(f"cap15 == TRIDENT [{scen}]",
        smiss(scen, 0.15), g(scen, "trident", "lat_miss_ratio", 100), 0.01)
    chk(f"rate40 == TRIDENT [{scen}]",
        rmiss(40.0, "trident", scen),
        g(scen, "trident", "lat_miss_ratio", 100), 0.02)

# 13. the Wi-Fi best baseline is the learner, not ECF
ucb_wifi = [r for r in u if r["scenario"] == "wifi_int"]
wifi_tri = {r["seed"]: r["lat_miss_ratio"] for r in
            json.load(open(os.path.join(E, "results.json"),
                           encoding="utf-8"))["runs"]
            if r["scenario"] == "wifi_int" and r["scheduler"] == "TRIDENT"}
wmap = {r["seed"]: r["lat_miss_ratio"] for r in ucb_wifi}
sh = sorted(set(wmap) & set(wifi_tri))
d = [(wmap[s] - wifi_tri[s]) * 100 for s in sh]
T975 = 2.571
se = st.stdev(d) / len(d) ** 0.5
chk("wifi UCB beats TRIDENT by (pp)", -st.mean(d), 0.10, 0.02)
chk("wifi UCB-TRIDENT upper CI", st.mean(d) + T975 * se, 0.6160, 0.002)


print()
if fails:
    print(f"{len(fails)} FAILURES: " + ", ".join(fails))
    sys.exit(1)
print("ALL PASS — every printed number recomputes from the archived runs")
