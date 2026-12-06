from pathlib import Path
"""Exact paired statistics for the headline comparisons (reviewer item 5)."""
import json
import statistics as st

R = str(Path(__file__).resolve().parents[1] / "data" / "processed" / "results.json")
d = json.load(open(R, encoding="utf-8"))
runs = d["runs"]

# t(5, 0.975) = 2.5705818 (two-sided 95%), t(5, 0.995) = 4.0321 (99%)
T975 = 2.570581835636314
T995 = 4.0321429835575362
DF = 5


def collect(scen, sched):
    out = {}
    for r in runs:
        if (r.get("scenario") == scen
                and str(r.get("scheduler", "")).lower() == sched.lower()):
            out[r["seed"]] = r
    return out


def paired(scen, a, b, field):
    A, B = collect(scen, a), collect(scen, b)
    seeds = sorted(set(A) & set(B))
    diffs = [A[s][field] - B[s][field] for s in seeds]
    n = len(diffs)
    m = st.mean(diffs)
    sd = st.stdev(diffs) if n > 1 else 0.0
    se = sd / (n ** 0.5)
    half = T975 * se
    half99 = T995 * se
    tstat = m / se if se else float("inf")
    # two-sided p from Student t with DF=5, via incomplete beta
    p = two_sided_p(tstat, DF)
    return dict(n=n, mean=m, sd=sd, lo=m - half, hi=m + half,
                lo99=m - half99, hi99=m + half99, t=tstat, p=p,
                diffs=diffs)


def two_sided_p(t, df):
    x = df / (df + t * t)          # I_x(df/2, 1/2)
    ib = betainc(df / 2.0, 0.5, x)
    return ib


def betainc(a, b, x, n=4000):
    """Regularised incomplete beta via continued fraction (Lentz)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(math.log(x) * a + math.log(1 - x) * b - lbeta) / a
    # continued fraction
    f, c, dd = 1.0, 1.0, 0.0
    for i in range(0, n):
        mm = i // 2
        if i == 0:
            num = 1.0
        elif i % 2 == 0:
            num = (mm * (b - mm) * x) / ((a + 2 * mm - 1) * (a + 2 * mm))
        else:
            num = -((a + mm) * (a + b + mm) * x) / ((a + 2 * mm) * (a + 2 * mm + 1))
        dd = 1.0 + num * dd
        if abs(dd) < 1e-30:
            dd = 1e-30
        dd = 1.0 / dd
        c = 1.0 + num / c
        if abs(c) < 1e-30:
            c = 1e-30
        f *= c * dd
        if abs(1.0 - c * dd) < 1e-12:
            break
    return front * (f - 1.0)


import math  # noqa: E402  (used by helpers above)

print("=== mmWave: TRIDENT vs ECF / minRTT ===")
for fld, unit, scale in [("lat_miss_ratio", "pp", 100.0), ("lat_p99_ms", "ms", 1.0)]:
    for base in ["ecf", "minrtt"]:
        r = paired("mmwave", "trident", base, fld)
        print(f"{fld:15s} vs {base:6s} n={r['n']} "
              f"mean={r['mean']*scale:+.4f}{unit} "
              f"CI95=[{r['lo']*scale:+.4f},{r['hi']*scale:+.4f}] "
              f"CI99=[{r['lo99']*scale:+.2f},{r['hi99']*scale:+.2f}] "
              f"t={r['t']:.3f} p={r['p']:.5f}")

print()
print("=== asymmetric: p99 and miss ===")
for fld, unit, scale in [("lat_p99_ms", "ms", 1.0), ("lat_miss_ratio", "pp", 100.0)]:
    for base in ["ecf", "minrtt"]:
        r = paired("asym", "trident", base, fld)
        print(f"{fld:15s} vs {base:6s} n={r['n']} "
              f"mean={r['mean']*scale:+.4f}{unit} "
              f"CI95=[{r['lo']*scale:+.4f},{r['hi']*scale:+.4f}] "
              f"t={r['t']:.3f} p={r['p']:.5f}")

print()
print("=== wifi_int: miss ===")
for base in ["ecf", "minrtt"]:
    r = paired("wifi_int", "trident", base, "lat_miss_ratio")
    print(f"miss vs {base:6s} mean={r['mean']*100:+.4f}pp "
          f"CI95=[{r['lo']*100:+.4f},{r['hi']*100:+.4f}] t={r['t']:.3f} p={r['p']:.5f}")
