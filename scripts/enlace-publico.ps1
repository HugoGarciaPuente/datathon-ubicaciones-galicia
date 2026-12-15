# Enlace público temporal y gratuito a la web que corre en este equipo.
#
# Levanta la pila de Docker (db + api) y abre un túnel HTTPS hacia http://127.0.0.1:PUERTO_WEB:
#   - con cloudflared, si está instalado (Cloudflare Quick Tunnel, *.trycloudflare.com);
#   - si no, con el ssh de Windows contra localhost.run (*.lhr.life), sin instalar nada.
# Ninguno de los dos pide cuenta. La dirección cambia en cada arranque y deja de funcionar al cerrar
# esta ventana (Ctrl+C) o apagar el equipo. Mientras está abierta, cualquiera con el enlace puede usar la web.
#
# Uso:  .\scripts\enlace-publico.ps1            (elige el túnel solo)
#       .\scripts\enlace-publico.ps1 -Tunel ssh  (fuerza localhost.run)

param(
    [ValidateSet("auto", "cloudflared", "ssh")]
    [string]$Tunel = "auto"
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

if (-not (Test-Path ".env")) {
    throw "Falta .env. Cópialo de .env.example y pon una contraseña: Copy-Item .env.example .env"
}
$puerto = 8090
$linea = Select-String -Path ".env" -Pattern '^\s*PUERTO_WEB\s*=\s*(\d+)' | Select-Object -First 1
if ($linea) { $puerto = [int]$linea.Matches[0].Groups[1].Value }
$origen = "http://127.0.0.1:$puerto"

Write-Host "Levantando la base de datos y la API (docker compose)..."
docker compose up -d --wait db api
if ($LASTEXITCODE -ne 0) { throw "docker compose no pudo levantar la pila. Mira: docker compose logs api" }

try {
    $salud = Invoke-RestMethod "$origen/api/v1/salud" -TimeoutSec 10
} catch {
    throw "La API no responde en $origen. Mira: docker compose logs api"
}
$rutas = Invoke-RestMethod "$origen/api/v1/rutas" -TimeoutSec 10
if (-not $rutas -or @($rutas).Count -eq 0) {
    Write-Warning "La base de datos está vacía. Carga los datos una vez con: docker compose --profile carga run --rm carga"
}
Write-Host "Web en local: $origen"

$hayCloudflared = [bool](Get-Command cloudflared -ErrorAction SilentlyContinue)
if ($Tunel -eq "cloudflared" -and -not $hayCloudflared) {
    throw "cloudflared no está instalado. Instálalo con: winget install --id Cloudflare.cloudflared"
}

if ($Tunel -ne "ssh" -and $hayCloudflared) {
    Write-Host ""
    Write-Host "Abriendo Cloudflare Quick Tunnel. El enlace público es la línea https://....trycloudflare.com de abajo."
    Write-Host "Ctrl+C para cerrarlo."
    cloudflared tunnel --no-autoupdate --url $origen
} else {
    Write-Host ""
    Write-Host "Abriendo túnel con localhost.run por ssh. El enlace público es la línea https://....lhr.life de abajo."
    Write-Host "Ctrl+C para cerrarlo."
    # nokey@: entrada anónima, sin clave ni cuenta. ServerAlive evita que el túnel se caiga por inactividad.
    ssh -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes `
        -R "80:127.0.0.1:$puerto" nokey@localhost.run
}
