"""Single place for repo-relative paths (no absolute paths anywhere).

Every analysis step reads its inputs with a relative path from
data/processed/ and writes tables/figures under output/.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_REL = "data/processed"          # literal, so tools can grep it
DATA = ROOT / DATA_REL      # archived run records
RAW = ROOT / "data" / "raw"             # only a README: the simulator generates raw data
OUT = ROOT / "output"
TABLES = OUT / "tables"
FIGURES = OUT / "figures"


def ensure_out() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
