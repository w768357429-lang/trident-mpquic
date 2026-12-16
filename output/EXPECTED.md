# Expected outputs

`python code/02_analysis.py` and `python code/export_csv_tables.py` should
reproduce the following values from the archived records.

## Main table (16 seeds)

| Scenario | Scheduler | Request miss (%) | p99 (ms) |
|---|---|---:|---:|
| mmWave blockage | ECF | 1.79 | 173.5 |
| mmWave blockage | ECF+copy | 1.16 | 112.7 |
| mmWave blockage | TRIDENT | 1.22 | 121.0 |
| mmWave blockage | minRTT | 3.45 | 270.9 |
| Wi-Fi bursts | TRIDENT | 4.16 | 111.5 |
| LTE trace | ECF+copy | 0.25 | 43.7 |
| LTE trace | TRIDENT | 0.27 | 44.3 |

These appear in `output/tables/table4_main.csv`. Last-digit differences from
rounding are expected.

## Paired differences: TRIDENT minus ECF

| Scenario | Miss difference (pp) | p99 difference (ms) |
|---|---:|---:|
| mmWave blockage | -0.57 | -52.5 |
| Wi-Fi bursts | +0.08 | -0.09 |
| LTE trace | -0.02 | -4.7 |

These appear in `output/tables/table5_paired.csv`.

## Multi-flow check

`output/tables/table13_multiflow.csv` should list `miss/p99` pairs:

| Configuration | ECF | ECF+copy | TRIDENT |
|---|---|---|---|
| 1 flow, 40 Mb/s | 2.55/220.6 | 1.57/158.1 | 1.66/161.5 |
| 2 flows, 40 Mb/s | 1.96/187.3 | 0.99/103.9 | 1.14/115.0 |
| 4 flows, 40 Mb/s | 1.38/148.8 | 0.34/42.0 | 1.76/185.5 |
| 4 flows, 80 Mb/s | 1.13/121.1 | 0.76/74.9 | 0.62/68.6 |

## One-run check

A single mmWave run with seed 1000 and TRIDENT should match the archived
record for the same configuration (`lat_miss_ratio` 0.01768 and
`lat_p99_ms` 159.01). The archived value can be read from
`data/processed/results.json`.