# Pushing this update to GitHub

The package is a drop-in replacement for the repository contents (the
manuscript's data/code availability points at
https://github.com/w768357429-lang/trident-mpquic).

## Fresh repository

```bash
cd trident-mpquic
git init
git add .
git commit -m "TRIDENT v1.1.0: revised manuscript (ns-3 check, figure fixes)"
git branch -M main
git remote add origin https://github.com/w768357429-lang/trident-mpquic.git
git push -u origin main
git tag -a v1.1.0 -m "artifact for the revised manuscript (2026-12-05)"
git push origin v1.1.0
```

## Existing repository with an older version

```bash
# unzip this package over the existing clone (keep .git)
unzip TRIDENT_github_update_v1.1.0.zip -d /path/to/trident-mpquic
cd /path/to/trident-mpquic
git add -A
git commit -m "TRIDENT v1.1.0: revised manuscript (ns-3 check, figure fixes)"
git tag -a v1.1.0 -m "artifact for the revised manuscript (2026-12-05)"
git push && git push --tags
```

## After pushing

1. Check that the link in the manuscript (`https://github.com/w768357429-lang/trident-mpquic`)
   resolves and shows the v1.1.0 tree.
2. Make the repository public (or keep it private until acceptance and use the
   anonymous link the journal accepts).
3. Optional: mint a DOI with Zenodo (Settings -> GitHub -> Zenodo) and put the
   DOI in the manuscript's Code availability section.

## What changed in v1.1.0

- Section 5.1 consistency check (ns-3 harness under `ns3/` + archived records).
- Fig. 2 / Fig. 4 layout fixes; Eq. (2) indicator glyph.
- Numbered entry points `code/00`-`05`, `output/EXPECTED.md`, data dictionary,
  CITATION, CHANGELOG.
