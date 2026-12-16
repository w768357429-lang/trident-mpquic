# Code

Run the numbered entry points from the repository root:

| Step | Script | Purpose |
|---|---|---|
| 0 | `00_make_config.py` | write `data/raw/config.json` |
| 1 | `01_run_experiments.py` | main single-flow matrix and mechanism ablations |
| 2 | `02_analysis.py` | write `summary.json` and LaTeX tables |
| 3 | `03_figures.py` | rebuild Fig2.pdf and Fig4.pdf from archived records |
| 4 | `04_extra_sweeps.py` | optional cap, rate and gated-copy sweeps |
| 5 | `05_ns3_check.py` | aggregate the ns-3 cross-check JSON |
| - | `export_csv_tables.py` | export summary records to CSV tables |
| - | `run_multiflow_oneflow.py`, `run_multiflow.py`, `run_multiflow_ablation.py`, `summarize_multiflow.py` | multi-flow runs and summary |

The remaining `run_*.py`, `sweep_*.py` and `compare_gated.py` scripts produce
the supplementary records referenced in the data dictionary. Every script
resolves paths relative to the repository root and writes into
`data/processed/` or `output/`.

The `mpquic/` package contains:

- `model.py`: path specifications, scenarios, impairments and trace loading.
- `detect.py`: path-state detector and request class rules.
- `sched.py`: baseline schedulers, TRIDENT and its ablations.
- `sim.py`: single-flow engine and the multi-flow extension.
- `cc.py`, `improve.py`: congestion control and path-improvement helpers.