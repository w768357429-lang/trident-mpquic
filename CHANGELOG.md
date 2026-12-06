# Changelog

## v1.2.0 — 2026-12-06
- Matches the current manuscript (21 pages): the ECF+copy minimal policy, the
  three-path and mixed scope checks, and the 3-D impairment-shape sensitivity.
- `data/processed/` gains `ecf_copy.json`, `mixed.json`, `sens3d.json`,
  `rate_copy.json`; `code/` gains `run_ecf_copy.py`, `run_ecf_copy2.py`,
  `run_mixed.py`, `run_sens3d.py`, `run_rate_copy.py`, and the renormalised
  detector in `code/mpquic/detect.py` (log-ratio capacity term, 0.35/0.50/0.15).
- `output/tables/table3_main.csv` now carries the eighth column `ECF+copy`;
  `table5_ablation.csv` and `table6_sensitivity.csv` replace the previous
  throughput/ablation tables.
- Numbers in `output/EXPECTED.md` re-derived from the v1.2.0 manuscript.

## v1.1.0 — 2026-12-05
- Matches the revised manuscript (Section 5.1 ns-3 consistency check; figure fixes
  in Fig. 2 and Fig. 4).
- Adds the ns-3.33 harness under `ns3/` and the archived ns-3 records.
- Adds numbered entry points 01-05 and `output/EXPECTED.md`.

## v1.0.0 — 2026-11-30
- Initial artifact: simulator, 16-seed main suite, analysis and figures.
