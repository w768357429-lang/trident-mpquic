"""Reproduce the conditional-denominator (exposure) table on mmWave, seeds 1000-1015.

Run from the repository root:

    python code/run_exposure_table.py --out data/processed/exposure_table.json --workers 4

In the paper table, the exposed share, conditional exposed-miss ratio and their
product are request-pooled ratios (sum exposed_n / sum req_n, sum exposed_miss /
sum exposed_n, and the product).  The measured column is the seed-level mean of
lat_miss_ratio from the main run (stored in `summary`); the request-pooled
measured ratio is also given under `pooled` for comparison.
"""
import argparse, json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
SCHEDS = ['ecf', 'ecf_copy', 'trident', 'minrtt']
SEEDS = list(range(1000, 1016))
SCEN = 'mmwave'


def job(x):
    sched, seed = x
    from mpquic.sim import run_one
    r = run_one(SCEN, sched, seed, duration=32.0, warmup=3.0, log_requests=True)
    st = r['req_stats'] or {}
    return {'scenario': SCEN, 'scheduler': sched, 'seed': seed,
            'req_n': st.get('req_n'), 'req_miss': st.get('req_miss'),
            'req_miss_ratio': st.get('req_miss_ratio'),
            'exposed_n': st.get('exposed_n'), 'exposed_miss': st.get('exposed_miss'),
            'exposed_miss_ratio': st.get('exposed_miss_ratio'),
            'exposed_share': st.get('exposed_share'),
            'lat_miss_ratio': r.get('lat_miss_ratio'),
            'lat_p99_ms': r.get('lat_p99_ms'), 'redun_ratio': r.get('redun_ratio')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'data', 'processed', 'exposure_table.json'))
    ap.add_argument('--workers', type=int, default=4)
    a = ap.parse_args()
    t0 = time.time()
    jobs = [(s, seed) for s in SCHEDS for seed in SEEDS]
    with Pool(a.workers) as p:
        rows = p.map(job, jobs)
    rows.sort(key=lambda r: (SCHEDS.index(r['scheduler']), r['seed']))
    summ, pooled = {}, {}
    for s in SCHEDS:
        rr = [r for r in rows if r['scheduler'] == s]
        summ[s] = {k: sum((r[k] or 0) for r in rr) / len(rr) for k in
                   ['req_n', 'exposed_n', 'exposed_share', 'exposed_miss_ratio',
                    'req_miss_ratio', 'lat_p99_ms', 'redun_ratio', 'lat_miss_ratio']}
        req_n = sum(r['req_n'] or 0 for r in rr)
        req_miss = sum(r['req_miss'] or 0 for r in rr)
        exposed_n = sum(r['exposed_n'] or 0 for r in rr)
        exposed_miss = sum(r['exposed_miss'] or 0 for r in rr)
        pooled[s] = {'req_n': req_n, 'exposed_n': exposed_n,
                     'exposed_share': exposed_n / req_n if req_n else 0.0,
                     'exposed_miss_ratio': exposed_miss / exposed_n if exposed_n else 0.0,
                     'model_miss_ratio': (exposed_n / req_n) * (exposed_miss / exposed_n) if req_n else 0.0,
                     'measured_req_miss_ratio': req_miss / req_n if req_n else 0.0}
    meta = {'scenario': SCEN, 'schedulers': SCHEDS, 'seeds': SEEDS,
            'duration': 32.0, 'warmup': 3.0, 'log_requests': True,
            'wall_seconds': round(time.time() - t0, 1)}
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump({'meta': meta, 'pooled': pooled, 'summary': summ, 'rows': rows}, fh, indent=1)
    print(json.dumps(pooled, indent=2))
    print('wrote', a.out, 'in', meta['wall_seconds'], 's')


if __name__ == '__main__':
    main()
