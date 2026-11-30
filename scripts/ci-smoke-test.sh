#!/usr/bin/env bash
# ==============================================================================
# TurnosMed — Verificación Integral de Levantamiento y Smoke Test (CI / Local)
# ==============================================================================
# Levanta PostgreSQL + MinIO + FastAPI + Vite con Docker Compose, comprueba que
# todos los servicios respondan saludablemente (incluyendo buckets S3 privados,
# Swagger/OpenAPI, dominios del monolito modular y frontend) y ejecuta pytest
# dentro del contenedor backend en vivo.
# ==============================================================================
set -euo pipefail

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
BACKEND_URL="http://localhost:${BACKEND_PORT}"
FRONTEND_URL="http://localhost:${FRONTEND_PORT}"
KEEP_STACK="${CI_KEEP_STACK:-false}"
CREATED_TEMP_ENV="false"

cleanup() {
  local exit_code=$?
  if [ "$exit_code" -ne 0 ]; then
    echo "::error::Fallo en la verificación de levantamiento de TurnosMed (exit code: ${exit_code})."
    echo "=== Estado de contenedores (docker compose ps) ==="
    docker compose ps || true
    echo "=== Últimos logs del stack (docker compose logs) ==="
    docker compose logs --no-color --tail=120 || true
  fi

  if [ "$KEEP_STACK" != "true" ]; then
    echo "[CI Smoke] Apagando contenedores y limpiando volúmenes efímeros..."
    docker compose down -v --remove-orphans || true
    if [ "$CREATED_TEMP_ENV" = "true" ] && [ -f ".env" ]; then
      rm -f .env
    fi
  fi
}
trap cleanup EXIT

if [ ! -f ".env" ]; then
  echo "[CI Smoke] Creando .env temporal desde .env.example..."
  cp .env.example .env
  CREATED_TEMP_ENV="true"
fi

echo "[CI Smoke] Construyendo y levantando el stack completo con Docker Compose..."
docker compose up -d --build

echo "[CI Smoke] Esperando que Backend + PostgreSQL + MinIO reporten status='ok' en ${BACKEND_URL}/api/health..."
HEALTH_OK="false"
HEALTH_JSON=""
for attempt in $(seq 1 60); do
  if HEALTH_JSON="$(curl -fsS "${BACKEND_URL}/api/health" 2>/dev/null)"; then
    if echo "$HEALTH_JSON" | grep -qE '"status"[[:space:]]*:[[:space:]]*"ok"' \
      && ! echo "$HEALTH_JSON" | grep -qE '"status"[[:space:]]*:[[:space:]]*"(degraded|unavailable)"'; then
      HEALTH_OK="true"
      echo "[CI Smoke] /api/health operativo en intento ${attempt}: ${HEALTH_JSON}"
      break
    fi
  fi
  sleep 2
done

if [ "$HEALTH_OK" != "true" ]; then
  echo "ERROR: /api/health no alcanzó estado 'ok' tras 120s. Última respuesta: ${HEALTH_JSON:-sin respuesta}" >&2
  exit 1
fi

echo "[CI Smoke] Verificando documentación OpenAPI / Swagger UI y endpoints de observabilidad..."
DOCS_HTML="$(curl -fsS "${BACKEND_URL}/docs")"
echo "$DOCS_HTML" | grep -q "TurnosMed API"
curl -fsS "${BACKEND_URL}/openapi.json" | grep -q '"/api/health"'
curl -fsS "${BACKEND_URL}/api/metrics" | grep -q '"total_requests"'

echo "[CI Smoke] Verificando los 3 dominios aislados del Monolito Modular y headers de trazabilidad..."
for endpoint in \
  "/api/v1/security/status" \
  "/api/v1/scheduling/status" \
  "/api/v1/clinical/status"; do
  HEADERS="$(curl -fsS -D - -o /dev/null "${BACKEND_URL}${endpoint}")"
  echo "$HEADERS" | grep -qi "x-request-id:"
  echo "$HEADERS" | grep -qi "x-response-time-ms:"
done

echo "[CI Smoke] Esperando disponibilidad del Frontend (Vite) en ${FRONTEND_URL}..."
FRONTEND_OK="false"
for attempt in $(seq 1 30); do
  if FRONTEND_HTML="$(curl -fsS "${FRONTEND_URL}" 2>/dev/null)"; then
    if echo "$FRONTEND_HTML" | grep -q 'id="root"'; then
      FRONTEND_OK="true"
      echo "[CI Smoke] Frontend operativo en intento ${attempt}."
      break
    fi
  fi
  sleep 2
done

if [ "$FRONTEND_OK" != "true" ]; then
  echo "ERROR: El contenedor frontend no respondió HTML válido en ${FRONTEND_URL} tras 60s." >&2
  exit 1
fi

echo "[CI Smoke] Ejecutando migraciones Alembic y suite pytest dentro del contenedor backend en ejecución..."
docker compose exec -T backend alembic upgrade head
docker compose exec -T -e CI_VERIFY_POSTGRES=true backend pytest

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Smoke Test E2E (Docker Compose) — Superado"
    echo ""
    echo "| Componente / Verificación | Endpoint / Comando | Resultado |"
    echo "| :--- | :--- | :--- |"
    echo "| **FastAPI + PostgreSQL + MinIO (Buckets S3)** | \`GET /api/health\` | \`200 OK\` (\`status: ok\`) |"
    echo "| **Swagger UI & Esquema OpenAPI** | \`GET /docs\`, \`GET /openapi.json\` | \`200 OK\` |"
    echo "| **Telemetría Técnica Sanitizada** | \`GET /api/metrics\` | \`200 OK\` |"
    echo "| **Dominios Monolito Modular (3/3)** | \`/api/v1/{security,scheduling,clinical}/status\` | \`200 OK\` + \`X-Request-ID\` |"
    echo "| **Frontend React + Vite** | \`GET /\` (\`:5173\`) | \`200 OK\` |"
    echo "| **Tests en Contenedor Activo** | \`docker compose exec backend pytest\` | \`PASSED\` |"
  } >> "$GITHUB_STEP_SUMMARY"
fi

echo "[CI Smoke] Verificación integral completada exitosamente."
