# TRIDENT MPQUIC artifact

Simulation code, archived run records and analysis scripts for the paper
"When Detection Arrives Too Late: Blind-Window Redundancy for Deadline-Critical
Requests in Multipath QUIC" (Telecommunication Systems).

TRIDENT schedules deadline-critical requests over two paths and sends a second
copy of a request when the first copy may land inside an impairment window. The
package contains the single-flow simulator, the multi-flow extension, the
archived JSON records, the analysis and plotting scripts, the ns-3 cross-check
patch, the LTE and mmWave traces, and the picoquic timing harness.

## Archived means (16 seeds)

Selected values from `data/processed/results.json` and
`data/processed/ecf_copy.json`:

| Scenario | Scheduler | Request miss (%) | p99 (ms) |
|---|---|---:|---:|
| mmWave blockage | ECF | 1.79 | 173.5 |
| mmWave blockage | ECF+copy | 1.16 | 112.7 |
| mmWave blockage | TRIDENT | 1.22 | 121.0 |
| Wi-Fi bursts | TRIDENT | 4.16 | 111.5 |
| LTE trace | ECF+copy | 0.25 | 43.7 |
| LTE trace | TRIDENT | 0.27 | 44.3 |

See `output/EXPECTED.md` for a one-run check and `output/tables/` for the
exported tables.

## Layout

```
code/mpquic/              simulator package (model, scheduler, detector, engine)
code/00_make_config.py    materialise data/raw/config.json
code/01_run_experiments.py  run the main single-flow matrix
code/02_analysis.py       aggregate records and write LaTeX tables
code/03_figures.py        rebuild the timeline and sensitivity figures
code/04_extra_sweeps.py   optional cap, rate and gated-copy sweeps
code/05_ns3_check.py      aggregate the ns-3 cross-check JSON
code/export_csv_tables.py export the archived summary to CSV
code/run_multiflow*.py    multi-flow experiment and ablation
code/summarize_multiflow.py
code/run_extra*.py, run_ucb.py, run_ecf_copy*.py, run_mixed.py
code/sweep_redun.py, run_sens3d.py, run_rate_copy.py, compare_gated.py
data/raw/config.json      run grid
data/processed/           archived JSON records, summaries and table inputs
data/raw/realstack/       picoquic timing result files
data/traces/              Verizon LTE and Lumos5G mmWave trace samples
data/DATA_DICTIONARY.md   file and field descriptions
code/picoquic/            picoquic timing harness, patch and notes
ns3/                      ns-3 patch, RTT driver and notes
output/figures/           Fig2.pdf, Fig3.pdf and Fig4.pdf
output/tables/            CSV and LaTeX tables
docs/ETHICS.md            data and code notes
```

## Environment

Python 3.10 or newer. Install the dependencies with:

```
python -m pip install -r requirements.txt
```

Run the commands below from the repository root.

## Reproducing the results

Step 0 writes the run grid from the scenario definitions:

```
python code/00_make_config.py
```

The main single-flow matrix runs seven scenarios with six schedulers, plus four
mechanism ablations on three scenarios, over sixteen seeds (runs 1000 to 1015;
864 runs in `results.json`):

```
python code/01_run_experiments.py --out data/processed/results.json --seeds 16
```

Additional baselines used in the main table:

```
python code/run_extra.py
python code/run_ucb.py
python code/run_ecf_copy.py
python code/run_ecf_copy2.py
```

Aggregate the records and rewrite the tables and figures:

```
python code/02_analysis.py
python code/export_csv_tables.py
python code/03_figures.py
```

The multi-flow runs use the same scenario and seeds:

```
python code/run_multiflow_oneflow.py
python code/run_multiflow.py
python code/run_multiflow_ablation.py
python code/summarize_multiflow.py
```

Optional sweeps behind the sensitivity panels (about 30 to 60 minutes):

```
python code/04_extra_sweeps.py --only all
```

The ns-3 cross-check records are in
`data/processed/ns3_rtt_mech12.json`; `python code/05_ns3_check.py` prints the
summary and rewrites the `.summary.json` file. See `ns3/README.md` for the
patch and driver. The picoquic timing harness is in `code/picoquic/`; see
`code/picoquic/README.md` for build and run commands.

## Data provenance

The simulator is deterministic given a scenario, scheduler and seed. Each
record stores the request latency and deadline outcome, goodput, redundancy
ratio, object miss ratio and ineffective-byte ratio. The LTE trace in
`data/traces/verizon_lte_short.csv` and the mmWave trace in
`data/traces/lumos5g_mmwave.csv` are short excerpts of public traces used in
the paper.

## License

Code is released under the MIT License (`LICENSE`). Data and documentation
are released under CC BY 4.0 (`LICENSE-DATA`).