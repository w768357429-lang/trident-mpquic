# Data dictionary

All files live in `data/processed/`.  Records are JSON (one document) or JSONL
(one object per line).  Miss ratios are fractions in the JSON (0.012 = 1.2 %);
the CSV tables in `output/tables/` print them in percent.

## `results.json` — main sweep

Top level: `meta` (run settings), `runs` (list of records).

`meta`:

| field | meaning |
|---|---|
| `duration` | simulated seconds per run (32.0) |
| `warmup` | discarded warm-up seconds (3.0) |
| `seeds` | list of seeds (1000..1015) |
| `scenarios` | scenario ids: homog, asym, mmwave, wifi_int, delay_atk, recovery, trace |
| `schedulers` | scheduler ids: minrtt, rr, blest, ecf, ecf2ts, trident |
| `ablations` | ablation scenario/scheduler lists (trident_nored, trident_noguard, trident_nostate, trident_nostateless) |
| `wall_total` | wall-clock seconds for the whole sweep |

Each `runs[i]`:

| field | meaning | unit |
|---|---|---|
| `scenario` | scenario id | — |
| `scheduler` | scheduler id | — |
| `seed` | RNG seed | — |
| `lat_miss_ratio` | fraction of request packets whose latency exceeds the request deadline (100 ms) | fraction |
| `lat_p95_ms` / `lat_p99_ms` | request latency percentiles | ms |
| `obj_miss_ratio` | fraction of objects not fully delivered within 250 ms | fraction |
| `obj_p99_ms` | object completion latency p99 | ms |
| `goodput_mbps` | delivered bytes / measurement time | Mb/s |
| `redun_ratio` | duplicate bytes / transmitted bytes | fraction |
| `waste_ratio` | ineffective bytes (dropped or sent into a measurably impaired path) / transmitted bytes | fraction |

## `summary.json` — aggregates

| path | meaning |
|---|---|
| `groups["<scenario>|<scheduler>"][metric]` | `mean`, `ci` (95 % half-width), `n`, `vals` per seed |
| `paired["<metric>|vs|<baseline>"][scenario]` | `mean`, `lo`, `hi` (95 % CI of the paired difference), `n`, `sig` |
| `meta` | same as in `results.json` |

Metrics: `lat_miss_ratio`, `lat_p99_ms`, `obj_miss_ratio`, `goodput_mbps`,
`redun_ratio`, `waste_ratio`.

## `extra.json` — three-path deployment and mixed-scenario records

Same record schema as `results.json`.

## `extra2.json` — rate sweep and three-path records

`tri`: list of records with the `results.json` schema.
`rate`: list of records with fields `scenario`, `scheduler`, `seed`,
`lat_rate` (requests/s), `lat_miss_ratio`, `lat_p95_ms`, `lat_p99_ms`,
`obj_miss_ratio`, `goodput_mbps`, `redun_ratio`, `waste_ratio`.

## `sweep_redun.json` — redundancy-cap sweep

`rows`: `scenario`, `cap` (fraction of capacity, 0.0 = no duplication),
`seed`, `lat_miss_ratio`, `lat_p99_ms`, `redun_ratio`, `waste_ratio`.

## `gated.json` — gated-duplication variant

`scenarios`, `variants` (trident, trident_gated, trident_nored), `seeds`,
`rows` with the `results.json` record fields plus `variant`.

## `fulldup.json` — full-duplication baseline

Same record schema; `scheduler` is `trident_fulldup`.

## `ucb.json` — UCB-bandit baseline

Same record schema; `scheduler` is `ucb`.

## `asym_ablation.json`, `asym_mechanism.json`

Ablation and mechanism diagnostics on the asymmetric scenario; same record
schema.

## `timeline.json` — one mmWave blockage realization

`paths` (["wifi", "mmwave"]); `tseries` is a list of rows, each a flat vector
per time step: `[t, {per-path block of 10 fields x 2 paths}]`.  Per path the
fields are: 0 srtt (ms), 1 rtt_fast (ms), 2 rtt_slow (ms), 3 state (0 healthy,
1 degraded, 2 outage), 4 bandwidth (Mb/s), 5 inflight (bytes), 6 cwnd (bytes),
7 credit (bytes), 8 duplicates sent, 9 CUSUM S (ms).

## ns-3 logs (`ns3_*.jsonl`)

One JSON object per cell.  Fields: `n` (run id), `rx` (packets received),
`unresolved`, `failed`, `miss` (requests missing the deadline), `miss_pct`,
`rtt_mean_ms`, `rtt_p50_ms`, `rtt_p95_ms`, `rtt_p99_ms`, `rtt_max_ms`,
`deadline_ms`, `bulk_attempt`, `bulk_ok`, `bulk_fail`, `bulk_goodput_tx`,
`bulk_rx_bytes`, `bulk_rx_goodput`, `collapses`, `wifi_tx_bytes`,
`mmw_tx_bytes`, `wifi_rx_bytes`, `mmw_rx_bytes`, `sched`, `sched_name`, `seed`,
`collapse` (blockage duration, ms), `bulk_mbps`, `scen`, `sim_time`, `raww`.

`ns3_blockage_sweep.jsonl` additionally has `dur_lo` / `dur_hi` (blockage
duration range, ms); `ns3_dup_matrix.jsonl` has `dup` (duplicated packets per
request, 0/1); `ns3_rtt_mech12.json` has `meta` and `runs` with the same fields.

## `sim_blockage_sweep.json`

`cells`: one per blockage duration with `dur_ms`, `seed`, `lat_miss_ratio`,
`lat_p99_ms`, `detect_s`, `state_trace_summary`.

## CSV tables (`output/tables/`)

- `table1_positioning.csv`: `Work`, `Layer`, `What is duplicated`,
  `Class/budget`, `Decision`.
- `table2_scenarios.csv`: `Scenario`, `Paths`, `Impairment`, `Purpose`.
- `table3_main.csv`: `Scenario`, `Metric` (miss (%) / p_99 (ms)), one column
  per scheduler, cells `mean±ci`.
- `table4_paired.csv`: `Scenario`, `dMiss_ECF_pp`, `dp99_ECF_ms`,
  `dMiss_minRTT_pp`, `dp99_minRTT_ms` (TRIDENT minus baseline; negative is
  better).
- `table5_throughput.csv`: `Scenario`, `Metric` (goodput / object miss /
  ineff.), one column per scheduler.
- `table6_ablation.csv`: `Scenario`, `Metric` (deadline miss / p99 latency /
  object miss / redundancy), one column per variant.

## Supplementary runs added in v1.2.0

- `ecf_copy.json` — `scenario`, `scheduler` (always `ecf_copy`), `seed`,
  `lat_miss_ratio`, `lat_p95_ms`, `lat_p99_ms`, `obj_miss_ratio`,
  `goodput_mbps`, `redun_ratio`, `waste_ratio`.  Nine scenarios (seven main
  scenarios plus `tri` and `mixed`), 16 seeds.
- `mixed.json` — same schema as `results.json`; the complementary-impairment
  scope check (60 % Wi-Fi capacity removed, +150 ms LTE delay step).
- `sens3d.json` — `rows`: `dur` (blockage duration, s), `gap` (quiet gap, s),
  `mult` (residual rate fraction), `scheduler` (`ecf` / `ecf_copy`), `seed`,
  `lat_miss_ratio`, `lat_p99_ms`, `redun_ratio`.  432 rows (3x3x3 cells x 8
  seeds x 2 schedulers).
- `rate_copy.json` — rate sweep for the minimal policy: same fields as
  `ecf_copy.json` plus `lat_rate` (requests per second, 40-6000).

## CSV tables (`output/tables/`)

- `table1_positioning.csv`: `Work`, `Layer`, `What is duplicated`,
  `Class/budget`, `Decision`.
- `table2_scenarios.csv`: `Scenario`, `Paths`, `Impairment`, `Purpose`.
- `table3_main.csv`: `Scenario`, `Metric` (miss (%) / p_99 (ms)), one column
  per scheduler including `ECF+copy`, cells `mean±ci`.
- `table4_paired.csv`: `Scenario`, `dMiss_ECF_pp`, `dp99_ECF_ms`,
  `dMiss_minRTT_pp`, `dp99_minRTT_ms` (TRIDENT minus baseline; negative is
  better).
- `table5_ablation.csv`: `Scenario`, `Metric` (miss / p99 / object miss /
  redundancy), one column per TRIDENT variant.
- `table6_sensitivity.csv`: `duration_s`, `residual_2%`, `residual_10%`,
  `residual_25%`; each cell is the miss-ratio reduction of ECF+copy over ECF
  in percentage points at a 3 s quiet gap.

## `INDEX.csv`

Produced by `code/00_clean.py`: one row per archived JSON file.

| Column | Meaning |
|---|---|
| `file` | archive file name under `data/processed/` |
| `records` | number of run records in the file |
| `fields` | pipe-separated list of the fields present in the first record |
| `status` | `ok`, or the names of the expected fields that are missing |
