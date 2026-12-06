# One command: sweep -> analysis -> figures (Windows).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = if ($env:PY) { $env:PY } else { "python" }
$seeds = if ($env:SEEDS) { $env:SEEDS } else { "16" }
& $py code/00_make_config.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $py code/01_run_experiments.py --seeds $seeds
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $py code/02_analysis.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $py code/03_figures.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "done -> output/ ; compare with output/EXPECTED.md"
