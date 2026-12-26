# Changelog

## v1.3.4 - 2026-12-26

- Reformats `data/processed/results.json` as indented multi-line JSON and omits
  `sent_bins` from archived runs by default (`--keep-sent-bins` on
  `code/run_experiments.py` retains it); scalar fields are also written to
  `data/processed/results_runs_summary.csv`.
- Clarifies run-record fields in `README.md` and `data/DATA_DICTIONARY.md` and
  syncs `CITATION.cff` and `data/processed/INDEX.csv`.

## v1.3.3 - 2026-12-26

- Adds the four-segment Lumos5G replay: the four 60 s walking segments and
  `segments.json` under `experiments/traces/lumos5g_multi/`, the replay runner
  `code/run_trace_multi.py`, the segment builder `code/make_multi_lumos.py`
  and the archived 256-run records `data/trace_multi.json`.
- Adds the Linux kernel-stack UDP echo harness under `code/realstack/` and its
  archived two-replicate result `data/processed/realstack.json`.
- Fixes the picoquic harness notes (Section 6.8 and the output filenames
  expected by `analyze.py`) and the `lumos5g_mmwave.csv` description in
  `data/raw/README.md`.
- Updates `README.md`, `code/README.md`, `data/DATA_DICTIONARY.md` and
  `data/processed/INDEX.csv`.

## v1.3.2 - 2026-12-20

- Adds the archived oracle-gate run records (`data/processed/oracle_gate.json`,
  112 runs, all seven scenarios with the LTE trace applied) and its runner
  `code/run_oracle_gate.py`.
- Adds the sender-side repair probe scripts and archived records:
  `run_s1.py`, `run_s1b.py`, `probe_cap.py`, `probe_headroom.py`,
  `probe_headroom2.py`, `probe_borrow.py`, `probe_oracle.py`,
  `archive_probe.py`, and `data/processed/{s1_variants,s1b_tri,probe_cap,probe_headroom,probe_borrow,probe_oracle}.json`.
- Adds the held-out blocked-scenario rerun on seeds 2000-2015 with fixed
  defaults (`code/run_heldout_blocked.py`, `data/processed/heldout_blocked.json`)
  and the held-out detector-threshold check on seeds 2000-2007
  (`code/run_heldout_detector_sweep.py`, `data/processed/heldout_detector_sweep.json`).
- Updates `README.md`, `code/README.md`, `data/DATA_DICTIONARY.md` and
  `data/processed/INDEX.csv`; updates the `improve.py` docstring.

## v1.3.1 - 2026-12-16

- Adds the picoquic timing harness under `code/picoquic/` and its result
  files under `data/raw/realstack/`.
- Renames the paper figures to `Fig2.pdf`, `Fig3.pdf` and `Fig4.pdf` and
  updates the plotting scripts.

## v1.3.0 - 2026-12-16

- Matches the Telecommunication Systems version of the paper (29 pages).
- Adds the multi-flow simulator code, experiments and archived records
  (`multiflow_*.json`).
- Bundles the Verizon LTE and Lumos5G mmWave trace excerpts under
  `data/traces/`.
- Renames the ablation labels to `toMinimal`, `noStateMachine` and
  `noProbeGuard` to match the paper.
- Updates table numbering and regenerates the CSV tables from the archived
  records.
- Fixes script output paths so commands can be run from the repository root.

## v1.2.0 - 2026-12-06

- First public package: deterministic MPQUIC simulator, main scenario matrix,
  ECF+copy control, ns-3 cross-check patch, figures and tables.