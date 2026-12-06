# Expected outputs

Reproduction succeeded when every file below exists and the key numbers match
the paper within tolerance (last-digit differences are fine).

| Paper item | File | Key numbers (paper) | Tolerance |
|---|---|---|---|
| Table 3 | `output/tables/table3_main.csv` | mmWave blockage: ECF+copy miss 1.16 %, p99 112.7 ms; TRIDENT 1.22 %, 121.0 ms; ECF 1.79 %, 173.5 ms; minRTT 3.45 %, 270.9 ms | ±0.05 pp / ±2 % |
| Table 3 | same | asymmetric: TRIDENT 14.7 %, ECF 15.0 %, BLEST 14.4 % | ±0.2 pp |
| Table 3 | same | homogeneous: all 0.0 % miss, p99 75.0-85.8 ms | ±0.1 pp / ±2 % |
| Table 4 | `output/tables/table4_paired.csv` | mmWave TRIDENT vs ECF: Δmiss −0.57 pp [−0.77, −0.36]; vs minRTT −2.22 pp [−2.56, −1.89]; Δp99 vs ECF −52.5 ms [−68.1, −36.8] | ±0.05 pp / ±1 ms |
| Table 4 | same | minimal policy vs ECF (reported in text): −0.63 pp [−0.85, −0.41] | ±0.05 pp |
| Table 5 | `output/tables/table5_ablation.csv` | noRed: miss 1.8 % / p99 172.9 ms (TRIDENT 1.2 % / 121.0 ms); state-machine ablations within 0.1 pp / 9 ms | ±0.1 pp / ±2 % |
| Table 6 | `output/tables/table6_sensitivity.csv` | 3 s gap, residual 2 %: +0.24 / +0.52 / +0.75 pp for 0.10 / 0.25 / 0.45 s | ±0.03 pp |
| Fig. 2 | `output/figures/fig2_timeline.pdf` | rate drops at ~8.9 s, detector reacts ~9.3 s, copies stop and resume | qualitative |
| Fig. 3 | `output/figures/fig3_cdf.pdf` | CCDF separates above the 100 ms deadline | qualitative |
| Fig. 4 | `output/figures/fig4_sensitivity.pdf` | cap curve flat beyond 0.5 %; rate sweep 1.22 %→0.92 % (40→2000 s⁻¹), ECF+copy 0.53 % at 6000 s⁻¹ | ±0.05 pp |

## Self-check

- [ ] `run_all.sh` exits 0
- [ ] every file above exists
- [ ] key numbers within tolerance
- [ ] no absolute paths appear in the output

## Known environment notes

- 16 seeds take ~40 min; `--seeds 4` gives a smoke test with slightly
  different numbers.
- Python 3.12 with the pinned versions in `requirements.txt`.
- The supplementary runs (`04_extra_sweeps.py`) take another ~25 min; the
  archived JSONs in `data/processed/` let you skip step 4 and go straight to
  the tables.
