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
| - | `run_trace_multi.py`, `make_multi_lumos.py` | replay the four Lumos5G walking segments (`data/trace_multi.json`) and build the segments |
| - | `realstack/` | Linux kernel-stack UDP echo harness (netns + veth + `tc netem`) |
| - | `picoquic/` | picoquic timing harness and patch |
| - | `run_multiflow_oneflow.py`, `run_multiflow.py`, `run_multiflow_ablation.py`, `summarize_multiflow.py` | multi-flow runs and summary |
| - | `run_oracle_gate.py` | zero-latency ground-truth gate on seven scenarios (`data/processed/oracle_gate.json`) |
| - | `run_heldout_blocked.py` | held-out blocked-scenario check on seeds 2000--2015 (`data/processed/heldout_blocked.json`) |
| - | `run_heldout_detector_sweep.py` | held-out detector-threshold check on seeds 2000--2007 (`data/processed/heldout_detector_sweep.json`) |
| - | `run_s1.py`, `run_s1b.py` | reserve and spare-capacity placement repair sweeps (`s1_variants.json`, `s1b_tri.json`) |
| - | `probe_cap.py`, `probe_headroom.py`, `probe_headroom2.py`, `probe_borrow.py`, `probe_oracle.py`, `archive_probe.py` | sender-side repair probes (`probe_*.json`) |

The remaining `run_*.py`, `sweep_*.py` and `compare_gated.py` scripts produce
the supplementary records referenced in the data dictionary. Every script
resolves paths relative to the repository root and writes into
`data/processed/`, `data/trace_multi.json` or `output/`.

The `mpquic/` package contains:

- `model.py`: path specifications, scenarios, impairments and trace loading.
- `detect.py`: path-state detector and request class rules.
- `sched.py`: baseline schedulers, TRIDENT and its ablations.
- `sim.py`: single-flow engine and the multi-flow extension.
- `cc.py`, `improve.py`: congestion control and path-improvement helpers.