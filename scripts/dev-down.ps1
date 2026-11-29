# TurnosMed — Detiene los servicios locales de Docker Compose
$ErrorActionPreference = "Stop"
Write-Host "[TurnosMed] Deteniendo contenedores locales..." -ForegroundColor Yellow
docker compose down
