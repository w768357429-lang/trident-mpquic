# Changelog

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