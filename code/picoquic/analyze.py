"""Summarize picoquic arm records against the shaping relay window log.

Reads windows.jsonl and <arm>.jsonl for the four arms and writes
realsummary.json.
"""
import json
import statistics as st

w = [json.loads(line) for line in open("windows.jsonl")]
starts = []
cur = None
for e in w:
    if e["impaired"]:
        cur = e["t_ms"]
    elif cur is not None:
        starts.append((cur, e["t_ms"]))
        cur = None


def inwin(a, b):
    return any(a <= e and b >= s for s, e in starts)


def rep(name):
    r = [json.loads(line) for line in open(name + ".jsonl")]
    ok = [x for x in r if "lat_ms" in x]
    lat = [x["lat_ms"] for x in ok]
    win = [x["lat_ms"] for x in ok if inwin(x["t_open"], x["t_end"])]
    out = [x["lat_ms"] for x in ok if not inwin(x["t_open"], x["t_end"])]
    lat.sort()

    def q(p):
        return lat[min(len(lat) - 1, int(p * len(lat)))]

    print(f"{name:22s} runs={len(r):3d} ok={len(ok):3d} fail={len(r)-len(ok):3d} "
          f"p50={q(0.5):6.1f} p95={q(0.95):6.1f} p99={q(0.99):6.1f} max={max(lat):6.1f} "
          f"miss(>100ms)={sum(1 for x in lat if x > 100):2d} | inwin n={len(win):2d} "
          f"lat={[round(x, 1) for x in win]} | out p50={st.median(out):4.1f} max={max(out):4.1f}")
    return dict(arm=name, runs=len(r), ok=len(ok), fail=len(r) - len(ok), p50=q(0.5),
                p95=q(0.95), p99=q(0.99), max=max(lat),
                miss=sum(1 for x in lat if x > 100), inwin=len(win),
                inwin_lat=win, out_p50=st.median(out), out_max=max(out))


res = [rep(a) for a in ("healthy", "shaped", "multi", "multi_shaped_primary")]
json.dump({"windows": starts, "arms": res}, open("realsummary.json", "w"), indent=1)
print("windows:", len(starts))