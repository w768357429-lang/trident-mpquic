# Code

Numbered entry points (run from the repository root):

| Step | Script | What it does |
|---|---|---|
| 1 | `01_run_experiments.py` | main sweep: 7 scenarios x 6 schedulers + 4 ablations, 16 seeds |
| 2 | `02_analysis.py` | aggregate to summary.json, paired differences, table CSVs |
| 3 | `03_figures.py` | rebuild Fig. 2-4 from the archived records |
| 4 | `04_extra_sweeps.py` | optional rate / cap / gated sweeps |
| 5 | `05_ns3_check.py` | optional ns-3 trace analysis |

Modules: `mpquic/model.py` (scenarios), `mpquic/sim.py` (event engine),
`mpquic/sched.py` (schedulers incl. TRIDENT), `mpquic/detect.py` (state machine),
`mpquic/cc.py` (CUBIC).  `run_experiments.py`, `run_extra2.py`,
`sweep_redun.py`, `compare_gated.py` are the underlying scripts the numbered
wrappers call; `figures.py` is a legacy figure script kept for reference.
