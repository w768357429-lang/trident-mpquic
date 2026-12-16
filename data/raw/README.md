# Raw inputs

`config.json` is the run grid for the main single-flow experiment: seven
scenarios, scheduler lists, ablation scenarios and seeds 1000 to 1015.
`code/00_make_config.py` can rewrite it from the scenario definitions in
`code/mpquic/model.py`.

The simulator is deterministic given `(scenario, scheduler, seed)`. The only
external inputs are the trace excerpts under `data/traces/`:

- `verizon_lte_short.csv`: 142 samples (columns `timestamp_s` and
  `bandwidth_bytes_per_s`), derived from the public Verizon LTE trace and
  scaled to a 30 kB/s mean. Used by the `trace` scenario after rescaling to
  the scenario mean rate.
- `lumos5g_mmwave.csv`: 60 samples (index and rate) from the public Lumos5G
  mmWave trace. Used as the mmWave rate envelope in the blockage and rate
  sweeps.

Both traces come from public data sets described in the paper. See
`data/DATA_DICTIONARY.md` for the processed record fields.