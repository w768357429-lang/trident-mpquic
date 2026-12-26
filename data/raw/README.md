# Raw inputs

`config.json` is the run grid for the main single-flow experiment: seven
scenarios, scheduler lists, ablation scenarios and seeds 1000 to 1015.
`code/00_make_config.py` can rewrite it from the scenario definitions in
`code/mpquic/model.py`.

The simulator is deterministic given `(scenario, scheduler, seed)`. The
external trace inputs are:

- `data/traces/verizon_lte_short.csv`: 142 samples (columns `timestamp_s` and
  `bandwidth_bytes_per_s`), derived from the public Verizon LTE trace and
  scaled to a 30 kB/s mean. Used by the `trace` scenario after rescaling to
  the scenario mean rate.
- `data/traces/lumos5g_mmwave.csv`: 60 samples (index and rate) from the public
  Lumos5G walking trace (trace 114, seconds 489--548). This is the default
  mmWave trace for the `mmwave_trace` scenario, rescaled to a 60 Mb/s mean; it
  is not used by the blockage or rate sweeps.
- `experiments/traces/lumos5g_multi/`: the four 60 s Lumos5G walking windows
  (traces 114, 54, 101 and 75) and their `segments.json`. `code/run_trace_multi.py`
  reads this manifest, overrides the `mmwave_trace` path and scale for each
  segment, and writes `data/trace_multi.json`. The 114 segment is identical to
  `data/traces/lumos5g_mmwave.csv`.

All traces come from public data sets described in the paper. See
`data/DATA_DICTIONARY.md` for the processed record fields.
