# TRIDENT: budgeted redundancy for deadline-critical traffic in multipath QUIC

Reference implementation and archived results for the paper

> **Budgeted Redundancy for Deadline-Critical Traffic in Multipath QUIC over
> Heterogeneous Wireless Access**

submitted to *Wireless Networks* (Springer).

The simulator is a packet-level, event-driven MPQUIC model written for this
study. It is deterministic: a run is fully identified by
`(scenario, scheduler, seed)`, and every number in the paper is recomputed from
the archived runs in `experiments/` by the scripts in `code/`.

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
code/check_prose.py       traceability guard: every printed number recomputed from the JSON
code/test_rto.py          behavioural tests for the timeout-driven outage rule
code/diag_asym_mechanism.py  attribution of the saturated-link cost
experiments/              archived runs (JSON) and the derived summaries
figures/                  released figures
```

## Requirements

Python 3.12 with `numpy` and `matplotlib` (see `requirements.txt`).
No network access is needed to reproduce any reported number.

## Reproduce

```bash
cd code

# full suite: 306 runs, about 11 minutes on one core
python run_experiments.py --out ../experiments/results.json --seeds 6

# derived tables and summaries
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

Two guards are shipped with the release:

```bash
python code/check_prose.py   # recomputes every number printed in the paper from experiments/*.json
python code/test_rto.py      # timeout-driven outage rule: fires, resets, recovers
```

`check_prose.py` is the traceability contract for the manuscript: if a number in
the paper and the archived runs ever disagree, it fails.

## Notes

* Every scenario runs 32 s of traffic after a 3 s warm-up, with six seeds
  (1000-1005). Paired comparisons use Student's *t* intervals on the same seeds.
* `results.json` holds the main suite; `extra*.json`, `gated.json`,
  `fulldup.json`, `sweep_redun.json` and `ucb.json` hold the supplementary
  experiments; `asym_*.json` document the attribution of the saturated-link
  cost quoted in Section 6.1.
* The timeout rule in `sim.py` (`RTO_OUTAGE`) is a safety net for a path that
  stops acknowledging completely. None of the shipped scenarios is silent for
  that long, so the branch does not fire there; `test_rto.py` exercises it on a
  deliberately silent path.

## License

MIT, see `LICENSE`.
