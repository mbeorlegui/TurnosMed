<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/brand/svg/turnosmed-horizontal-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./docs/brand/svg/turnosmed-horizontal-color.svg" />
    <img alt="TurnosMed" src="./docs/brand/svg/turnosmed-horizontal-color.svg" height="52" />
  </picture>
</p>

# TurnosMed

[![TurnosMed CI](https://github.com/mbeorlegui/TurnosMed/actions/workflows/ci.yml/badge.svg)](https://github.com/mbeorlegui/TurnosMed/actions/workflows/ci.yml)

**Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica** diseñado para consultorios multiprofesionales bajo el marco regulatorio argentino (**Ley 25.326** de Protección de Datos Personales y **Ley 26.529** de Derechos del Paciente).

> **Documentación fuente única de verdad:**  
> [Design.md](./Design.md) · [grill-me.md](./grill-me.md) · [ROADMAP.md](./ROADMAP.md) · [Stack Tecnológico Justificado](./docs/STACK_TECNOLOGICO.md) · [Guía de Marca](./docs/brand/BRAND_GUIDELINES.md)

---

## Arquitectura del Monolito Modular

```text
TurnosMed/
├── backend/                     # Python 3.12 + FastAPI + SQLAlchemy + Alembic
│   └── app/
│       ├── core/                # Config (.env), DB, S3/MinIO, Logger JSON sanitizado, Telemetría
│       └── domains/
│           ├── security_admin/       # Auth, 2FA, RBAC/ABAC, Parámetros, Backups, Auditoría
│           ├── scheduling_whatsapp/  # Agendas, Turnos, TTL 5m, Sala de Espera, Orquestador WA
│           └── clinical_hce/         # Perfil Basal, Evoluciones Inmutables, Adendas, Adjuntos S3
├── frontend/                    # React 18 + TypeScript + Vite + Tailwind CSS
├── docs/                        # Documentación técnica complementaria (Stack, Evidencias)
├── docker-compose.yml           # Entorno local: PostgreSQL + MinIO + FastAPI + Vite
└── render.yaml                  # Blueprint de despliegue backend en Render
```

---

## Ejecución Local con Docker Compose

No requiere instalar Python ni Node.js localmente; solo **Docker Desktop** (en ejecución / *Engine running*) y los puertos `5173`, `8000`, `5432`, `9000` y `9001` disponibles.

1. Copiá la plantilla de entorno (sin commitear `.env`):
   - **Windows (PowerShell):**
     ```powershell
     Copy-Item .env.example .env
     ```
   - **macOS / Linux / Git Bash:**
     ```bash
     cp .env.example .env
     ```
2. Levantá todos los servicios (`PostgreSQL`, `MinIO`, `FastAPI` y `Vite`):
   ```bash
   docker compose up --build
   ```
   *(En Windows PowerShell también podés usar `.\scripts\dev-up.ps1`, que crea `.env` automáticamente si no existe, y `.\scripts\dev-down.ps1` para apagarlo.)*
3. Verificá los accesos locales:
   - **Frontend (Vite):** http://localhost:5173
   - **Backend Swagger UI (OpenAPI):** http://localhost:8000/docs
   - **Backend ReDoc:** http://localhost:8000/redoc
   - **Health Check:** http://localhost:8000/api/health
   - **Métricas Técnicas:** http://localhost:8000/api/metrics
   - **Consola MinIO (S3 local):** http://localhost:9001 (ingresá con `S3_ACCESS_KEY_ID` y `S3_SECRET_ACCESS_KEY` de tu `.env`, o `turnosmed_minio` / `turnosmed_minio_pwd` si ejecutás sin `.env`).

4. Ejecutar pruebas y controles de calidad dentro de Docker:
   ```bash
   # Backend: linting, migraciones y suite pytest con cobertura
   docker compose exec backend ruff check app tests alembic
   docker compose exec backend pytest --cov=app

   # Frontend: typecheck estricto, tests unitarios (Vitest) y build de producción
   docker compose exec frontend npm run typecheck
   docker compose exec frontend npm test
   docker compose exec frontend npm run build
   ```

---

## Integración Continua (GitHub Actions CI/CD)

El workflow [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) se ejecuta automáticamente en cada `push` (`main`, `feature/**`, `fix/**`, `chore/**`), en cada Pull Request y bajo demanda (`workflow_dispatch`), controlando 4 etapas:

1. **Seguridad & Higiene (`OWASP API3`):** Bloquea archivos sensibles (`.env`, `.tmbak`, claves privadas), escanea patrones de credenciales expuestas y valida `docker-compose.yml`.
2. **Backend CI (`Python 3.12` + `PostgreSQL 16`):** Ejecuta `ruff`, verifica bytecode, aplica migraciones `alembic upgrade head` sobre PostgreSQL real y corre `pytest` con cobertura y reporte JUnit.
3. **Frontend CI (`Node.js 20`):** Ejecuta `npm ci`, `tsc --noEmit`, tests de componentes y diagnóstico con `Vitest` y empaquetado productivo con `vite build`.
4. **Smoke E2E (`Docker Compose`):** Ejecuta [`scripts/ci-smoke-test.sh`](./scripts/ci-smoke-test.sh) para levantar `PostgreSQL + MinIO + FastAPI + Vite`, verificar que `/api/health` alcance `status: ok` (incluyendo buckets S3 privados), validar `/docs`, `/openapi.json`, `/api/metrics`, los 3 dominios del monolito modular, la respuesta del frontend y correr `pytest` dentro del contenedor activo.

---

## Flujo de Desarrollo

El desarrollo sigue estrictamente las fases definidas en [ROADMAP.md](./ROADMAP.md) con ramas progresivas por fase (`feature/fase-1`, `feature/fase-2`, …) y merge a `main` al validar cada hito.
