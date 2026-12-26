# TRIDENT MPQUIC artifact

Simulation code, archived run records and analysis scripts for the paper
"When Detection Arrives Too Late: Blind-Window Redundancy for Deadline-Critical
Requests in Multipath QUIC".

TRIDENT schedules deadline-critical requests over two paths and sends a second
copy of a request when the first copy may land inside an impairment window. The
package contains the single-flow simulator, the multi-flow extension, the
archived JSON records, the analysis and plotting scripts, the ns-3 cross-check
patch, the LTE and mmWave traces, the picoquic timing harness and the
kernel-stack UDP echo harness.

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
code/run_trace_multi.py   replay four Lumos5G walking segments
code/make_multi_lumos.py  build those segments from the full Lumos5G traces
code/run_multiflow*.py    multi-flow experiment and ablation
code/summarize_multiflow.py
code/run_extra*.py, run_ucb.py, run_ecf_copy*.py, run_mixed.py
code/sweep_redun.py, run_sens3d.py, run_rate_copy.py, compare_gated.py
code/run_s1.py, run_s1b.py  S1 reserve and spare-capacity placement repair sweeps
code/probe_cap.py, probe_headroom.py, probe_headroom2.py,
code/probe_borrow.py, probe_oracle.py, archive_probe.py
                          sender-side repair probes (repairs table rows 2-7)
code/run_oracle_gate.py   zero-latency ground-truth gate arm (oracle table)
code/run_heldout_blocked.py  held-out blocked-scenario check (seeds 2000-2015)
code/run_heldout_detector_sweep.py  held-out detector-threshold check (seeds 2000-2007)
code/run_detector_sweep.py  full 15-setting detector-threshold sweep (seeds 1000-1007)
code/run_exposure_table.py  conditional-denominator exposure table (seeds 1000-1015)
code/run_tri_ablation.py  three-path state-machine diagnostic (16 seeds)
data/raw/config.json      run grid
data/processed/           archived JSON records, summaries and table inputs
data/processed/s1_variants.json, s1b_tri.json, probe_cap.json,
data/processed/probe_headroom.json, probe_borrow.json, probe_oracle.json
                          archived records for the sender-side repair probes
data/processed/oracle_gate.json  archived oracle-gate records (112 runs)
data/processed/heldout_blocked.json  held-out blocked records (128 runs)
data/processed/heldout_detector_sweep.json  held-out threshold records (80 runs)
data/processed/detector_sweep.json  full 15-setting threshold records (136 runs)
data/processed/exposure_table.json  exposure-table records (64 runs)
data/processed/tri_ablation.json  three-path diagnostic records (48 runs)
data/processed/realstack.json  kernel-stack UDP echo harness results
data/trace_multi.json     four-segment Lumos5G replay records (256 runs)
experiments/traces/lumos5g_multi/  four 60 s Lumos5G segments and segments.json
data/raw/realstack/       picoquic timing result files
data/traces/              Verizon LTE and Lumos5G mmWave trace samples
data/DATA_DICTIONARY.md   file and field descriptions
code/picoquic/            picoquic timing harness, patch and notes
code/realstack/           kernel-stack UDP echo harness (netns + tc netem)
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
# add --keep-sent-bins to also store per-bin sent-byte arrays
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

The four-segment Lumos5G replay uses the segments in
`experiments/traces/lumos5g_multi/`, overrides the default mmWave trace for
each segment and writes `data/trace_multi.json`:

```
python code/run_trace_multi.py
```

Optional sweeps behind the sensitivity panels (about 30 to 60 minutes):

```
python code/04_extra_sweeps.py --only all
```

Additional diagnostics and repair probes archived in `data/processed/`:

```
python code/run_oracle_gate.py --workers 2          # oracle_gate.json (7 scenarios, 16 seeds)
python code/run_heldout_blocked.py --workers 2     # heldout_blocked.json (mmwave, seeds 2000-2015)
python code/run_heldout_detector_sweep.py --workers 2  # heldout_detector_sweep.json (seeds 2000-2007)
python code/run_detector_sweep.py --workers 2        # detector_sweep.json (seeds 1000-1007)
python code/run_exposure_table.py --workers 2        # exposure_table.json (seeds 1000-1015)
python code/run_tri_ablation.py --workers 2          # tri_ablation.json (seeds 1000-1015)
python code/run_s1.py --workers 2                  # s1_variants.json
python code/run_s1b.py --workers 2                 # s1b_tri.json
python code/probe_headroom2.py                     # probe_headroom.json
python code/archive_probe.py cap                   # probe_cap.json
python code/archive_probe.py borrow                # probe_borrow.json
python code/probe_oracle.py --workers 2            # probe_oracle.json
```
The held-out blocked run uses the shipped defaults unchanged and seeds
2000--2015, disjoint from the development/main seed block (1000--1015). The
repair probes evaluate the reserve and spare-capacity placement variants in
`code/mpquic/improve.py` and the probes defined in `code/probe_*.py`.

The ns-3 cross-check records are in
`data/processed/ns3_rtt_mech12.json`; `python code/05_ns3_check.py` prints the
summary and rewrites the `.summary.json` file. See `ns3/README.md` for the
patch and driver. The picoquic timing harness is in `code/picoquic/`; see
`code/picoquic/README.md` for build and run commands.

The kernel-stack check is a separate UDP echo harness in `code/realstack/`
(network namespaces, veth pairs and `tc netem`, not picoquic). It requires
Linux and root:

```
sudo bash code/realstack/drive.sh 30
```

The archived output is `data/processed/realstack.json`; see
`code/realstack/README.md` for the topology and result fields.

## Data provenance

The simulator is deterministic given a scenario, scheduler and seed. Each
run record stores request deadline-miss ratio and latency percentiles
(`lat_miss_ratio`, `lat_p50_ms`, `lat_p95_ms`, `lat_p99_ms`, with `lat_n` and
`lat_total`), object miss ratio and percentiles (`obj_*`), goodput,
redundancy, retransmission and ineffective-byte ratios, and `deliv_bins`
(bytes delivered per 0.1 s bin on each path, used for recovery time).
Per-bin sent-byte arrays (`sent_bins`) are omitted from archived records
unless `--keep-sent-bins` is passed. Scalar fields for all 864 archived runs
are also in `data/processed/results_runs_summary.csv`. The LTE trace in
`data/traces/verizon_lte_short.csv` and the mmWave trace in
`data/traces/lumos5g_mmwave.csv` are short excerpts of public traces used in
the paper. The four-segment replay uses the 60 s Lumos5G walking windows in
`experiments/traces/lumos5g_multi/`; `data/traces/lumos5g_mmwave.csv` is the
default trace (trace 114, seconds 489--548) used by the single-segment
`mmwave_trace` scenario.

## License

Code is released under the MIT License (`LICENSE`). Data and documentation
are released under CC BY 4.0 (`LICENSE-DATA`).
