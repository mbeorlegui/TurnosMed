# TurnosMed

**Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica** diseñado para consultorios multiprofesionales bajo el marco regulatorio argentino (**Ley 25.326** de Protección de Datos Personales y **Ley 26.529** de Derechos del Paciente).

> **Documentación fuente única de verdad:**  
> [Design.md](./Design.md) · [grill-me.md](./grill-me.md) · [ROADMAP.md](./ROADMAP.md) · [Stack Tecnológico Justificado](./docs/STACK_TECNOLOGICO.md)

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

4. Ejecutar pruebas automatizadas del backend dentro de Docker:
   ```bash
   docker compose exec backend pytest
   ```

---

## Flujo de Desarrollo

El desarrollo sigue estrictamente las fases definidas en [ROADMAP.md](./ROADMAP.md) con ramas progresivas por fase (`feature/fase-1`, `feature/fase-2`, …) y merge a `main` al validar cada hito.
