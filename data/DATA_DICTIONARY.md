# Data dictionary

Files in `data/processed/` are JSON or JSONL. Miss, redundancy and waste ratios
are stored as fractions (0.012 means 1.2 percent); the CSV files in
`output/tables/` print percentages.

## Main records

`results.json` contains `meta` and `runs` and is stored as indented multi-line
JSON. Per-run `deliv_bins` (`{"bin": 0.1, "data": [path0, path1]}`, delivered
bytes per bin) is kept because `code/analysis.py` uses it to measure recovery
time; `sent_bins` is omitted from saved files by default (`--keep-sent-bins`
on `code/run_experiments.py` retains it). `results_runs_summary.csv` holds the
same runs with scalar columns only for quick tabular viewing.

Each run in `results.json` has:

- keys: `scenario`, `scheduler`, `seed`
- request metrics: `lat_miss_ratio`, `lat_n`, `lat_p50_ms`, `lat_p95_ms`,
  `lat_p99_ms`, `lat_total`
- object metrics: `obj_miss_ratio`, `obj_n`, `obj_p50_ms`, `obj_p95_ms`,
  `obj_p99_ms`, `obj_total`
- transport metrics: `goodput_mbps`, `demand_mbps`, `redun_ratio`,
  `retx_ratio`, `waste_ratio`, `util`, `util_mean`, `dropped_queue`,
  `state_flips`
- diagnostic fields: `deliv_bins`, `dbg_avail`, `dbg_choice`,
  `detector_entries`, `guard_entries`, `meta`, `redun_cap`, `wall`
  (`sent_bins` only when generated with `--keep-sent-bins`)

Scheduler display names are `minRTT`, `Round-robin`, `BLEST`, `ECF`, `ECF+2TS`,
`UCB-bandit`, `ECF+copy`, `TRIDENT`, `TRIDENT-noRed`,
`TRIDENT-noProbeGuard`, `TRIDENT-toMinimal`, `TRIDENT-noStateMachine`.

## Baseline and scenario records

- `ecf_copy.json` (`rows`): ECF+copy on seven main scenarios plus `tri`,
  `mixed`, 16 seeds.
- `ucb.json` (`runs`): discounted-UCB baseline on the seven main scenarios.
- `extra.json`: `thompson_main` (seven scenarios) and `mixed`.
- `extra2.json`: `tri` (three-path scenario) and `rate` (request-rate sweep).
- `mixed.json`, `sens3d.json`, `fulldup.json`, `gated.json`,
  `sweep_redun.json`, `rate_copy.json`: scope and sensitivity sweeps.
- `asym_ablation.json`, `asym_mechanism.json`,
  `sim_blockage_sweep.json`: auxiliary records.

## Multi-flow records

`multiflow_oneflow.json`, `multiflow_results.json` and
`multiflow_ablation.json` each contain `meta` and `rows`. The fields match the
main records, with these additions:

- `config`: `mf1_load40`, `mf2_load50`, `mf4_load50` or `mf4_load100`
- `n_flows`: number of MPQUIC connections
- `demand_mbps`: per-flow request rate in Mb/s
- `flow_miss`, `flow_p99_ms`: per-flow lists

`multiflow_summary.json` stores group means and paired differences. Keys use
config and scheduler labels, for example `mf4_load50|trident` and
`mf4_load50|trident-tominimal`.

## Timeline and ns-3 records

- `timeline.json`: `paths` and `tseries` for the mmWave timeline figure.
- `ns3_rtt_mech12.json`: twelve ns-3 runs with `sched`, `seed`, `collapse`,
  `miss_pct` and RTT quantiles.
- `ns3_rtt_mech12.summary.json`: grouped means and paired differences.

## Traces

- `data/traces/verizon_lte_short.csv`: LTE throughput samples.
- `data/traces/lumos5g_mmwave.csv`: 60-sample mmWave throughput trace from
  Lumos5G walking trace 114, seconds 489--548; default trace for the
  `mmwave_trace` scenario.
- `experiments/traces/lumos5g_multi/`: four 60-sample walking segments
  (`114_walking_s489.csv`, `54_walking_s447.csv`, `101_walking_s240.csv`,
  `75_walking_s172.csv`) and `segments.json`. Each manifest entry has `trace`,
  `start_s`, repository-relative `file`, `n`, `mean_raw`, `min_raw`,
  `max_raw`, `zeros`, `scale_to_60mbps` and `prefix`. Produced by
  `code/make_multi_lumos.py` from the full Lumos5G traces.
- `data/trace_multi.json` (`meta`, `rows`, `agg`): four-segment replay on
  seeds 1000--1015 and schedulers `ecf`, `ecf_copy`, `trident`, `minrtt`
  (256 runs). Each row has `trace`, `start_s`, `scheduler`, `seed`,
  `lat_miss_ratio`, `lat_p99_ms`, `obj_miss_ratio`, `obj_p99_ms`,
  `redun_ratio`, `goodput_mbps`, `req_n`, `exposed_n` and
  `exposed_miss_ratio`; `agg` stores the per-segment and per-scheduler seed
  means. Produced by `code/run_trace_multi.py`.

## Ground-truth gate and held-out check

- `oracle_gate.json` (`meta`, `rows`): 112 runs, 7 scenarios x 16 seeds
  (1000-1015), scheduler `ecf_oracle` with a zero-latency ground-truth
  detector. Produced by `code/run_oracle_gate.py` with the LTE trace at
  `data/traces/verizon_lte_short.csv` applied. Trace mean: 0.284 % miss,
  44.5 ms p99, 0.0019 % redundancy.
- `heldout_blocked.json` (`meta`, `rows`): 128 runs, mmWave blockage scenario x
  eight arms x 16 held-out seeds (2000-2015) with shipped defaults unchanged.
  Produced by `code/run_heldout_blocked.py`.
- `heldout_detector_sweep.json` (`meta`, `rows`): 80 runs, mmWave blockage
  scenario on eight held-out seeds (2000-2007): references ECF, ECF+copy and
  TRIDENT, five theta settings at h=35 ms, and h=15/70 ms at the default theta.
  Produced by `code/run_heldout_detector_sweep.py`.
- `detector_sweep.json` (`meta`, `rows`): 136 runs, mmWave blockage scenario
  on eight exploratory seeds (1000-1007): reference ECF and ECF+copy (16 runs)
  and the full 3 x 5 detector grid (h in 15/35/70 ms x five theta pairs; 120
  runs). Table detector rows are the eight-seed means at h=35 ms; the full grid
  is archived here. Produced by `code/run_detector_sweep.py`.
- `exposure_table.json` (`meta`, `pooled`, `summary`, `rows`): 64 runs, mmWave
  scenario on seeds 1000-1015 for ecf, ecf_copy, trident and minrtt with
  `log_requests=True`. Table exposure uses request-pooled exposed share,
  conditional exposed-miss ratio and their product (`pooled`); its measured
  column is the seed-level mean latency miss ratio (`summary.lat_miss_ratio`);
  the request-pooled measured ratio is also in `pooled`. Produced by
  `code/run_exposure_table.py`.

- `tri_ablation.json` (`meta`, `rows`): 48 runs, three-path topology ('tri')
  at 40 requests/s on seeds 1000-1015 for trident, trident_nostate and ecf_copy.
  Produced by `code/run_tri_ablation.py`; used to locate the three-path gap in
  the state machine (trident_nostate matches ecf_copy at 0.18 % / 47 ms).

## Repair probes (`tab:repairs`)

- `s1_variants.json` (`rows`): 1008 runs of `ecf_copy_spare`,
  `trident_reserve` and `trident_reserve_spare`; main suite (7 scenarios x 16
  seeds, `lat_rate=40`) plus rate suite. Produced by `code/run_s1.py`;
  `improve.py` defines the classes.
- `s1b_tri.json` (`rows`): 768 runs, three-path `tri` scenario, six schedulers
  x eight rates x 16 seeds. Produced by `code/run_s1b.py`.
- `probe_cap.json` (`rows`, `seeds`, `meta`): 128 runs, shallow-queue probe
  (`ecf_copy` vs `ecf_copy_cap`), 8 seeds. Produced by
  `code/archive_probe.py cap` using the class in `code/probe_cap.py`.
- `probe_headroom.json` (list): 512 runs, congestion-window head-room probe
  (`ecf`, `ecf_copy`, `ecf_copy_headroom`, `ecf_copy_headroom3`), 16 seeds.
  Produced by `code/probe_headroom2.py`.
- `probe_borrow.json` (`rows`, `seeds`, `meta`): 224 runs, bounded-borrowing
  probe (`ecf_copy`, `ecf_copy_b2`, `ecf_copy_b4`, `ecf_copy_b2t`), 8 seeds.
  Produced by `code/archive_probe.py borrow` using classes in
  `code/probe_borrow.py`.
- `probe_oracle.json` (`meta`, `rows`): 64 runs, capacity-oracle probe
  (`ecf`, `ecf_copy`, `ecf_copy_or`, `ecf_copy_orall`) on the Wi-Fi-burst and
  asymmetric cells, 8 seeds. Produced by `code/probe_oracle.py`.

`INDEX.csv` lists record counts and fields for the processed files.

## Kernel-stack UDP echo harness

`data/processed/realstack.json` stores the archived output of the Linux
kernel-stack UDP echo harness in `code/realstack/` (network namespaces, two
veth paths and `tc netem`, not picoquic). The top-level fields are `source`,
`deadline_ms`, `rate_per_s` and `collapse`; `rows` has six records (two
replicates times policies `single`, `copy` and `gated`) with fields `policy`,
`requests`, `miss`, `miss_pct`, `p50_ms`, `p99_ms` and `rep`. Each replicate
has 3000 requests at 100 requests/s with a 100 ms deadline; path 0 loses all
packets for 200 ms every 2 s. Produced by `code/realstack/drive.sh`.

## picoquic timing results

`data/raw/realstack/realsummary.json` stores the stall windows and the
per-arm latency summary from the picoquic runs (`healthy200`, `shaped600`,
`msp600`). `realcopy_300.json` and `realcopy_600.json` store the
application-level single-stream and duplicate rows for the 300 ms and
600 ms stall windows, with fields `arm`, `in_window`, `shaped`, `healthy`,
`first` and `lat_ms`.