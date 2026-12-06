#!/usr/bin/env bash
# One command: sweep -> analysis -> figures. Optional ns-3 check is separate.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PY:-python}"
SEEDS="${SEEDS:-16}"

echo "== 0/3 config     ==" && "$PY" code/00_make_config.py
echo "== 1/3 main sweep ==" && "$PY" code/01_run_experiments.py --seeds "$SEEDS"
echo "== 2/3 analysis   ==" && "$PY" code/02_analysis.py
echo "== 3/3 figures    ==" && "$PY" code/03_figures.py

echo "done -> output/ ; compare with output/EXPECTED.md"
