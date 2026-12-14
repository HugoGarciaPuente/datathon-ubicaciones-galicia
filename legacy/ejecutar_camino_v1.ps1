# Regenerates the Camino de Santiago project from data/raw: stretches and businesses -> models -> map (docs/index.html).
$ErrorActionPreference = "Stop"
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
foreach ($step in @("datos", "modelo", "mapa")) {
    Write-Host "== camino/$step.py" -ForegroundColor Cyan
    & $py -I -X utf8 (Join-Path $PSScriptRoot "camino\$step.py")
    if ($LASTEXITCODE -ne 0) { throw "Error en camino/$step.py" }
}
Write-Host "Listo: docs\index.html" -ForegroundColor Green
