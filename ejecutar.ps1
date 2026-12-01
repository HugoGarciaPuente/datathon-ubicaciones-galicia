# Regenerates the Galicia demo from data/raw. Takes about 5 minutes (plus ~15 with -Seleccion).
# Order: EV charger feed and DGT registrations -> 1 km cell base -> [variable selection] -> gas station model
#        -> EV charger model -> robustness run without OSM features -> HTML map (output/mapa_galicia.html).
# -Seleccion re-runs the backward elimination of variables on the training periods; without it the saved
# lists in data/processed/seleccion_*.json are used.
param([switch]$Seleccion)
$ErrorActionPreference = "Stop"
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$src = Join-Path $PSScriptRoot "src"
$data = Join-Path $PSScriptRoot "data"

function Invoke-Step([string]$name, [string[]]$extra = @()) {
    Write-Host "== $name $extra $env:SIN_POIS" -ForegroundColor Cyan
    & $py -I -X utf8 (Join-Path $src "$name.py") @extra
    if ($LASTEXITCODE -ne 0) { throw "Error en $name.py" }
}

Invoke-Step "parse_electrolineras" @("$data\raw\ve", "$data\processed\ve")
Invoke-Step "ev_flota" @("$data\raw\dgt_mat", "$data\processed\ve\flota_municipio.parquet")
Invoke-Step "base"
if ($Seleccion) { Invoke-Step "gasolineras" @("--seleccion") }
Invoke-Step "gasolineras"
if ($Seleccion) { Invoke-Step "cargadores" @("--seleccion") }
Invoke-Step "cargadores"
$env:SIN_POIS = "1"                    # robustness run: both models again with the OSM features blanked
try { Invoke-Step "gasolineras"; Invoke-Step "cargadores" } finally { Remove-Item Env:SIN_POIS }
Invoke-Step "mapa"
Write-Host "Listo: output\mapa_galicia.html" -ForegroundColor Green
