# trident-mpquic

**Paper.** Blind-Window Redundancy for Deadline-Critical Requests in Multipath QUIC
**Authors.** Junyi Wu, Wenhao Li, Jiayang Chen, Lei He, Bingli Hu
**Venue.** Wireless Networks (Springer), 2026, under review.
**Manuscript version.** v1.2.0 — corresponds to the manuscript of 2026-12-06
(ECF+copy minimal policy, three-path and mixed scope checks, 3-D impairment-shape
sensitivity; 21 pages).
**Code license.** MIT · **Data license.** CC-BY-4.0
**Artifact version.** v1.2.0 · **Corresponds to manuscript** v1.2.0
(2026-12-06; 21 pages, source hash 085c2f53).

This repository contains the deterministic MPQUIC simulator, the archived run
records and the analysis/figure scripts needed to reproduce every table and
figure in the paper.  Re-running the ns-3 cross-check is optional and needs a
separate ns-3.33 tree (see `ns3/`).

---

## 0. Verify in five minutes

```bash
python -m pip install -r requirements.txt
bash run_all.sh          # Windows: .\run_all.ps1
```

`run_all.sh` executes steps 1-3 below (16 seeds).  It prints, at the end of
step 2, the paired differences for the blocked scenario; the numbers are
compared against `output/EXPECTED.md`:

```text
mmWave blockage  ECF+copy miss 1.16 % / p99 112.7 ms
                 TRIDENT  miss 1.22 % / p99 121.0 ms
                 ECF      miss 1.79 % / p99 173.5 ms
                 minRTT   miss 3.45 % / p99 270.9 ms
```

With 16 seeds the run takes about 40 minutes on one core; `--seeds 4` gives a
quick smoke test (the numbers then differ slightly).

---

## 1. Repository structure

```text
trident-mpquic/
├── README.md
├── LICENSE              # code, MIT
├── LICENSE-DATA         # data, CC-BY-4.0
├── CITATION.cff
├── CHANGELOG.md
├── requirements.txt
├── run_all.sh / run_all.ps1
├── data/
│   ├── raw/README.md    # what is not in the repo and how to obtain it
│   ├── processed/       # archived run records (JSON / JSONL)
│   └── DATA_DICTIONARY.md
├── code/
│   ├── 01_run_experiments.py   # 7 scenarios x 6 baselines + 4 ablations
│   ├── 02_analysis.py          # means, 95 % CIs, paired differences
│   ├── 03_figures.py           # Fig. 2, 3, 4
│   ├── 04_extra_sweeps.py      # optional: rate sweep, cap sweep, gated variant
│   ├── 05_ns3_check.py         # optional: ns-3 trace analysis (Section 5.1)
│   ├── mpquic/                 # simulator: model, sim, schedulers, detector, CUBIC
│   └── ...                     # the individual scripts the wrappers call
├── ns3/                 # ns-3.33 harness: scenario file, patch, run notes
└── output/
    ├── tables/          # table1_positioning.csv .. table6_sensitivity.csv
    ├── figures/         # fig2_timeline.pdf, fig3_cdf.pdf, fig4_sensitivity.pdf
    └── EXPECTED.md
```

## 2. Data

| Directory | Content | Source | License |
|---|---|---|---|
| `data/processed/` | archived run records: one record per (scenario, scheduler, seed) plus the supplementary sweeps and ns-3 logs | produced by `code/01_run_experiments.py` (and `04_extra_sweeps.py`) | CC-BY-4.0 |
| `data/raw/` | not included (the simulator is deterministic and generates its own traces; the only external trace is the public Verizon-LTE trace from the Mahimahi collection) | see `data/raw/README.md` | CC-BY-4.0 |

Variable definitions, units and aggregates: `data/DATA_DICTIONARY.md`.

## 2b. Data sources

All records are produced by the deterministic simulator in `code/mpquic/`
(no third-party dataset is redistributed).  The only external input is the
public Verizon-LTE throughput trace from the Mahimahi collection, which is
resampled inside `code/mpquic/model.py`; see `data/raw/README.md` for its
citation and licence.  The ns-3 records under `data/processed/ns3_*` come
from the harness in `ns3/` and are optional for reproducing the paper.

## 3. Reproduction steps

| Step | Command | Produces | Paper items |
|---|---|---|---|
| 1 | `python code/01_run_experiments.py --seeds 16` | `data/processed/results.json` | Table 3, Table 4, Table 5 |
| 2 | `python code/02_analysis.py` | `data/processed/summary.json`, `output/tables/table3_main.csv`, `table4_paired.csv` | Tables 3-4 |
| 3 | `python code/03_figures.py` | `data/processed/timeline.json`, `output/figures/fig2_timeline.pdf`, `fig3_cdf.pdf`, `fig4_sensitivity.pdf` | Figs. 2-4 |
| 4 | `python code/04_extra_sweeps.py --only all` | `extra2.json`, `sweep_redun.json`, `ecf_copy.json`, `mixed.json`, `sens3d.json`, `rate_copy.json` | Section 6.1-6.5, Fig. 4(a-b) |
| 5 | `python code/05_ns3_check.py` | ns-3 summary printed to stdout | Section 5.1 |

## 3b. Expected outputs

`output/EXPECTED.md` lists every paper item with the file that reproduces
it and the numbers to compare against.  The four headline numbers are:

```text
mmWave blockage  ECF+copy miss 1.16 % / p99 112.7 ms
                 TRIDENT  miss 1.22 % / p99 121.0 ms
                 ECF      miss 1.79 % / p99 173.5 ms
                 minRTT   miss 3.45 % / p99 270.9 ms
```

## 3c. Script index

| Script | Role |
|---|---|
| `code/00_clean.py` | validate the archived records, write `data/processed/INDEX.csv` |
| `code/00_make_config.py` | write `data/raw/config.json` (paths + seeds for the runs) |
| `code/01_run_experiments.py` | main grid: 7 scenarios x 6 baselines + 4 ablations, 16 seeds |
| `code/02_analysis.py` | means, 95 % CIs, paired differences, LaTeX/CSV tables |
| `code/03_figures.py` | Fig. 2, Fig. 3, Fig. 4 |
| `code/04_extra_sweeps.py` | cap sweep, rate sweep, gated variant, ECF+copy, mixed, 3-D sensitivity |
| `code/05_ns3_check.py` | analyse the ns-3 records (optional) |
| `code/run_ecf_copy.py`, `run_ecf_copy2.py` | the ECF+copy minimal policy over nine scenarios |
| `code/run_mixed.py` | complementary-impairment scope check |
| `code/run_sens3d.py` | 3 x 3 impairment-shape sweep (Table 6) |
| `code/run_rate_copy.py` | rate sweep for the minimal policy (Fig. 4b) |
| `code/analysis.py` | table generation (used by `02_analysis.py`) |
| `code/figures.py`, `figures_new.py` | figure generation |
| `code/make_paired_table.py`, `make_timeline.py` | Table 4 and Fig. 2 helpers |
| `code/exact_stats.py`, `compare_gated.py`, `dump_sweeps.py`, `check_prose.py` | auditing helpers (optional) |
| `code/mpquic/model.py` | path models, impairment generators, the nine scenarios |
| `code/mpquic/sim.py` | packet-level discrete-event engine and metrics |
| `code/mpquic/sched.py` | minRTT, RR, BLEST, ECF, ECF+2TS, UCB, ECF+copy, TRIDENT + ablations |
| `code/mpquic/detect.py` | two-timescale evidence, CUSUM, state machine, taxonomy |
| `code/mpquic/cc.py` | CUBIC growth, RTT/rate estimators |
| `code/run_experiments.py`, `run_extra.py`, `run_extra2.py` | main grid and supplementary sweeps |
| `code/run_fulldup.py`, `run_ucb.py`, `run_tax.py` | full-duplication, UCB-bandit and taxonomy baselines |
| `code/sweep_redun.py`, `sweep_blockage.py`, `sweep_outage.py` | cap, blockage-duration and outage sweeps |
| `code/analyze_ns3.py`, `diag_asym_mechanism.py`, `test_rto.py` | ns-3 analysis and diagnostics (optional) |

All scripts resolve paths relative to the repository root.  Random seeds are
`1000..1015` for the main suite; `--seeds` changes the count, not the base.

## 4. Figures and tables

| Paper item | File |
|---|---|
| Table 1 positioning | `output/tables/table1_positioning.csv` |
| Table 2 scenarios | `output/tables/table2_scenarios.csv` |
| Table 3 main results | `output/tables/table3_main.csv` |
| Table 4 paired differences | `output/tables/table4_paired.csv` |
| Table 5 mechanism ablation | `output/tables/table5_ablation.csv` |
| Table 6 impairment-shape sensitivity | `output/tables/table6_sensitivity.csv` |
| Fig. 1 (architecture) | TikZ in the manuscript source, no bitmap |
| Fig. 2 timeline | `output/figures/fig2_timeline.pdf` |
| Fig. 3 CCDF | `output/figures/fig3_cdf.pdf` |
| Fig. 4 sensitivity | `output/figures/fig4_sensitivity.pdf` |

## 5. ns-3 cross-check (optional)

`ns3/trident_rtt.cc` is the scenario used for the consistency check of
Section 5.1; `ns3/B_FULL_PATCH.diff` is the patch against the ns-3.33
`contrib/quic` module.  It needs a separate ns-3.33 build; see
`ns3/README.md`.  The ns-3 run is *not* needed to reproduce Tables 3-6.

## 6. Ethics

No human subjects, no personal data, no animals.  All records are simulator
output.  Ethics approval: **not applicable** — no approval number is required
for simulation-only work.  See `docs/ETHICS.md`.

## 7. Citation

```bibtex
@article{wu2026trident,
  title   = {Blind-Window Redundancy for Deadline-Critical Requests in Multipath QUIC},
  author  = {Junyi Wu and Wenhao Li and Jiayang Chen and Lei He and Bingli Hu},
  journal = {Wireless Networks},
  year    = {2026},
  note    = {Manuscript under review; artifact v1.2.0, code and data:
             https://github.com/w768357429-lang/trident-mpquic}
}
```

## 8. License

Code: MIT (`LICENSE`).  Data and figures: CC-BY-4.0 (`LICENSE-DATA`).
