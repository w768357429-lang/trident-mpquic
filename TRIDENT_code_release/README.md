# TRIDENT: budgeted redundancy for deadline-critical traffic in multipath QUIC

A packet-level, event-driven MPQUIC simulator with impairment-aware path
scheduling, plus the archived runs and the scripts that produce every reported
statistic from them.

The simulator is deterministic: a run is fully identified by
`(scenario, scheduler, seed)`, and the archived JSON files in `experiments/`
are the single source of truth for the results recomputed by `code/`.

## Repository layout

```
code/mpquic/          simulator package
  model.py              scenarios and impairment generators
  sim.py, cc.py         engine, CUBIC, per-path statistics
  detect.py             two-timescale estimator, CUSUM, state machine
  sched.py              schedulers: minRTT, RR, BLEST, ECF, ECF+2TS, UCB, TRIDENT (+ ablations)
code/run_experiments.py   main suite (7 scenarios x 6 schedulers + 3 ablations, 6 seeds)
code/run_ucb.py           learned baseline (Peekaboo-style discounted UCB1)
code/run_extra*.py        three-path configuration, request-rate sweep, complementary impairment
code/compare_gated.py     gated-ablation runs
code/run_fulldup.py       duplicate-everything baseline
code/sweep_redun.py       redundancy-cap sweep
code/analysis.py          summary.json, tab_main/tab_throughput/tab_ablation
code/make_paired_table.py paired-difference table
code/figures.py           CCDF figure
code/figures_new.py       timeline and sensitivity figures
code/check_prose.py       drift guard: re-derives a fixed list of statistics from the JSON
code/test_rto.py          behavioural tests for the timeout-driven outage rule
code/diag_asym_mechanism.py  attribution of the saturated-link cost
experiments/              archived runs (JSON) and derived summaries
figures/                  released figures
```

## Requirements

Python 3.12 with `numpy` and `matplotlib` (see `requirements.txt`).
No network access is needed to reproduce any archived number.

## Reproduce

```bash
cd code

# full suite: 306 runs, about 11 minutes on one core
python run_experiments.py --out ../experiments/results.json --seeds 6

# derived summaries and tables
python analysis.py
python make_paired_table.py

# supplementary experiments (a few minutes each)
python run_ucb.py
python run_extra.py   --out ../experiments/extra.json
python run_tax.py
python run_extra2.py  --out ../experiments/extra2.json
python compare_gated.py
python run_fulldup.py
python sweep_redun.py --out ../experiments/sweep_redun.json
python make_timeline.py

# figures
python figures.py cdf
python figures_new.py
```

## Verification

Two guards ship with the release:

```bash
python code/check_prose.py   # re-derives a fixed list of statistics from experiments/*.json
python code/test_rto.py      # timeout-driven outage rule: fires, resets, recovers
```

`check_prose.py` is a regression guard: it recomputes a fixed set of
statistics from the archived runs and fails if any of them moves, so a change
to the simulator cannot silently change the numbers the archive implies.

## Notes

* Every scenario runs 32 s of traffic after a 3 s warm-up, with six seeds
  (1000-1005). Paired comparisons use Student's *t* intervals on the same seeds.
* `results.json` holds the main suite; `extra*.json`, `gated.json`,
  `fulldup.json`, `sweep_redun.json` and `ucb.json` hold the supplementary
  experiments. `asym_ablation.json` and `asym_mechanism.json` record an
  attribution experiment on a saturated link: how much of the change in miss
  ratio is the duplicate copy itself, and where the extra cost lands (queue
  drops rather than bandwidth).
* The timeout rule in `sim.py` (`RTO_OUTAGE`) is a safety net for a path that
  stops acknowledging completely. None of the shipped scenarios is silent for
  that long, so the branch does not fire there; `test_rto.py` exercises it on a
  deliberately silent path.

## License

MIT, see `LICENSE`.
