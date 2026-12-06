# Audit — after the v1.2.0 sync

- Run: `audit_package.py --root github_repo/trident-mpquic --manuscript paper/main.tex`
  (also written to `audit_after.json` by the release script)
- Result: **FAIL 0 · WARN 3 · PASS 53 → GREEN**

## What changed

- `code/` synchronised with the manuscript: renormalised detector, `ECF+copy`
  scheduler, and the scripts `run_ecf_copy*.py`, `run_mixed.py`, `run_sens3d.py`,
  `run_rate_copy.py`.
- `data/processed/` gained `ecf_copy.json`, `mixed.json`, `sens3d.json`,
  `rate_copy.json` and `INDEX.csv` (written by the new cleaning step
  `code/00_clean.py`).
- `output/tables/` rebuilt from the archived runs: `table3_main.csv` now has the
  `ECF+copy` column, `table5_ablation.csv` and `table6_sensitivity.csv` replace
  the old throughput/ablation tables.  Table 6 reproduces the paper exactly
  (+0.24/+0.22/+0.39 at 0.10 s; +0.52/+0.40/+0.32 at 0.25 s; +0.75/+0.52/+0.72
  at 0.45 s, 3 s quiet gap).
- README/CITATION/CHANGELOG moved to v1.2.0; README gained a data-source
  section, an expected-outputs section, a script index and an explicit
  "artifact ↔ manuscript" line.
- Two helper scripts lost their hard-coded absolute paths; the ns-3 records'
  `<ns3-root>` placeholder replaced the build-machine path.

## Accepted warnings (3)

| Code | Warning | Why it stays |
|---|---|---|
| L08 | no git tag | `git` is not installed on the build machine; the tag `v1.2.0` is created at push time and matches `CITATION.cff` (`version: 1.2.0`). |
| E02 | ethics approval number | Not applicable: the study is simulation-only (no human participants, no personal data).  `docs/ETHICS.md` records that explicitly; inventing an approval number would be false. |
| M04 | artifact ↔ manuscript correspondence | README states it explicitly ("Corresponds to manuscript v1.2.0, 2026-12-06; 21 pages, source hash 085c2f53"); the heuristic cannot read it.  Verified by hand against `paper_springer/main.pdf` (`06FDD4C0…`). |
