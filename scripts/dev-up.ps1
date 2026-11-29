# TurnosMed — Levanta el entorno local completo con Docker Compose
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Write-Host "[TurnosMed] .env no existe. Creando copia local desde .env.example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "[TurnosMed] Revisá .env si necesitás configurar claves locales (GROQ_API_KEY, etc.)." -ForegroundColor Cyan
}

Write-Host "[TurnosMed] Levantando PostgreSQL, MinIO, FastAPI y Vite..." -ForegroundColor Green
docker compose up --build
