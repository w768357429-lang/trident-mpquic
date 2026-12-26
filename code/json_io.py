"""Shared JSON and CSV writers for experiment result records.

The archived result files are written as indented, multi-line JSON so that they
render cleanly in web viewers and diffs, with numeric arrays wrapped at a fixed
number of entries per line. By default ``results.json`` omits ``sent_bins`` (the
per-bin sent-byte arrays, which no analysis script reads); pass ``--keep-sent-bins``
to ``code/run_experiments.py`` to retain them. ``deliv_bins`` is kept because
``code/analysis.py`` uses it to compute recovery time for the ``recovery`` runs.
"""
from __future__ import annotations

import argparse
import json
import os


def _is_scalar(v) -> bool:
    return v is None or isinstance(v, (bool, int, float, str))


def _format_value(v, indent: int = 0, step: int = 2,
                  max_inline: int = 72, per_line: int = 16) -> str:
    pad = " " * indent
    child_pad = " " * (indent + step)
    if isinstance(v, dict):
        if not v:
            return "{}"
        lines = []
        for k, val in v.items():
            rendered = _format_value(val, indent + step, step, max_inline, per_line)
            lines.append(f'{child_pad}{json.dumps(str(k), ensure_ascii=False)}: {rendered}')
        return "{\n" + ",\n".join(lines) + "\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        items = list(v)
        if not items:
            return "[]"
        if all(_is_scalar(x) for x in items):
            compact = "[" + ", ".join(json.dumps(x, ensure_ascii=False) for x in items) + "]"
            if len(compact) <= max_inline:
                return compact
            chunks = []
            for i in range(0, len(items), per_line):
                part = items[i:i + per_line]
                chunks.append(child_pad + ", ".join(json.dumps(x, ensure_ascii=False) for x in part))
            return "[\n" + ",\n".join(chunks) + "\n" + pad + "]"
        rendered_items = [_format_value(x, indent + step, step, max_inline, per_line) for x in items]
        return "[\n" + ",\n".join(child_pad + r for r in rendered_items) + "\n" + pad + "]"
    return json.dumps(v, ensure_ascii=False)


def compact_deliv_bins(record: dict) -> dict:
    """Return a shallow copy with exact integral bin values stored as ints."""
    out = dict(record)
    db = out.get("deliv_bins")
    if isinstance(db, dict) and isinstance(db.get("data"), list):
        db_new = dict(db)
        db_new["data"] = [
            [int(x) if isinstance(x, float) and x.is_integer() else x for x in row]
            for row in db["data"]
        ]
        out["deliv_bins"] = db_new
    return out


def write_results_json(path: str, doc: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(_format_value(doc, 0) + "\n")


def scalar_columns(runs: list) -> list:
    cols = []
    for r in runs:
        for k, v in r.items():
            if _is_scalar(v) and k not in cols:
                cols.append(k)
    return cols


def write_runs_summary_csv(path: str, runs: list) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    cols = scalar_columns(runs)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        import csv
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in runs:
            w.writerow({k: r.get(k) for k in cols})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in", dest="src", required=True, help="input results JSON")
    ap.add_argument("--out", dest="dst", default=None,
                    help="output results JSON (default: overwrite --in)")
    ap.add_argument("--csv-out", default=None, help="optional scalar summary CSV path")
    ap.add_argument("--keep-sent-bins", action="store_true")
    args = ap.parse_args()
    with open(args.src, encoding="utf-8") as fh:
        doc = json.load(fh)
    dst = args.dst or args.src
    runs = []
    for r in doc["runs"]:
        r = dict(r)
        if not args.keep_sent_bins:
            r.pop("sent_bins", None)
        r = compact_deliv_bins(r)
        runs.append(r)
    write_results_json(dst, {**doc, "runs": runs})
    print(f"wrote {dst}: {len(runs)} runs")
    if args.csv_out:
        write_runs_summary_csv(args.csv_out, runs)
        print(f"wrote {args.csv_out}")


if __name__ == "__main__":
    main()
