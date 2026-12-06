# Audit — before the v1.2.0 sync

- Run: `audit_package.py --root github_repo/trident-mpquic --manuscript paper/main.tex`
- Result: **FAIL 0 · WARN 9 · PASS 47 → GREEN**
- The audit passed, but the artifact was **v1.1.0** while the manuscript had moved to
  the ECF+copy / sensitivity-table version, i.e. it was stale (pitfall ④).
