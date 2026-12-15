# TurnosMed — Guía de Despliegue en Producción (Fase 9)

> **Stack de producción:** **Supabase** (PostgreSQL 16 + Storage S3) + **Render** (Backend FastAPI vía [`render.yaml`](../render.yaml)) + **Netlify** (Frontend React/Vite vía [`netlify.toml`](../netlify.toml)) + **Groq API** (`llama-3.3-70b-versatile`).

---

## 1. Preparar Supabase (PostgreSQL + Object Storage S3)

1. Crear un proyecto nuevo en **Supabase**.
2. En **Project Settings → Database**, copiar la cadena **Session Pooler** (puerto `5432`, usuario `postgres.<project-ref>`) o Direct Connection (`postgresql://...`) para `DATABASE_URL`.
3. En **Storage → Buckets**, crear **2 buckets estrictamente privados** (`Public bucket = OFF`):
   - `turnosmed-attachments`
   - `turnosmed-backups`
4. En **Storage → S3 Access Keys** (Project Settings → Storage), generar un par de credenciales S3:
   - `S3_ENDPOINT_URL`: `https://<project-ref>.supabase.co/storage/v1/s3`
   - `S3_PUBLIC_ENDPOINT_URL`: `https://<project-ref>.supabase.co/storage/v1/s3`
   - `S3_REGION`: región del proyecto (ej. `us-east-1` o `sa-east-1`)
   - `S3_ACCESS_KEY_ID` y `S3_SECRET_ACCESS_KEY`
   - `S3_FORCE_PATH_STYLE=true`

---

## 2. Obtener Clave de IA (Groq API)

1. Crear una API Key en **Groq Console** (`gsk_...`).
2. Variables en el backend:
   - `LLM_PROVIDER=groq`
   - `GROQ_API_KEY=<tu-clave-groq>` *(cargar solo en el panel de Render, nunca en el repo)*
   - `GROQ_MODEL=llama-3.3-70b-versatile`

---

## 3. Desplegar Backend en Render (`render.yaml`)

1. En **Render Dashboard → New → Blueprint** (o Web Service), conectar el repositorio `mbeorlegui/TurnosMed` en la rama `main`.
2. Render detectará [`render.yaml`](../render.yaml):
   - `rootDir: backend`
   - `buildCommand: pip install --upgrade pip && pip install -r requirements.txt`
   - `startCommand: alembic upgrade head && python -m app.core.bootstrap && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - `healthCheckPath: /api/health`
3. Configurar las variables `sync: false` en Render:
   - `DATABASE_URL` *(URI de Supabase)*
   - `APP_MASTER_KEY` *(secreto aleatorio de al menos 64 caracteres hexadecimales)*
   - `CORS_ORIGINS` *(URL de producción de Netlify, ej. `https://turnosmed-utn.netlify.app`)*
   - `CORS_ORIGIN_REGEX` *(opcional para Deploy Previews, ej. `^https://[a-z0-9-]+--turnosmed-utn\.netlify\.app$`)*
   - `S3_ENDPOINT_URL`, `S3_PUBLIC_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
   - `GROQ_API_KEY`
   - `DEMO_MODE=true` *(habilita OTP visible para cuentas seed y botones de simulación `28m/30m` en auditoría docente)*
   - `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` *(si se conecta cuenta Meta Cloud API)*
4. Verificar que el servicio responda `200 OK` en:
   - `https://<tu-backend>.onrender.com/api/health` (`"status": "ok"`, PostgreSQL `"ok"` y Object Storage `"ok"`)
   - `https://<tu-backend>.onrender.com/docs` (Swagger UI)
   - `https://<tu-backend>.onrender.com/api/metrics`

---

## 4. Desplegar Frontend en Netlify (`netlify.toml`)

1. Sitio creado en Netlify: **`turnosmed-utn`** (`https://turnosmed-utn.netlify.app`).
2. [`netlify.toml`](../netlify.toml) en la raíz del repositorio ya declara automáticamente:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
   - **Node version:** `20`
   - **Rewrite SPA:** `/* -> /index.html` (`200`) para navegación directa en `/reservar`, `/whatsapp-sim`, `/login`, `/medico/...`, `/admin/...`
   - **Headers de seguridad:** `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` y caché inmutable en `/assets/*`.
3. Variables de entorno en Netlify (**Project configuration → Environment variables**):
   - `VITE_API_BASE_URL=https://<tu-backend>.onrender.com` *(sin barra final; al modificar cualquier variable `VITE_*` se requiere un redeploy porque se inyectan en build time)*
   - `VITE_DEMO_MODE=true`
4. **CI/CD automático (elegir una sola vía para evitar despliegues duplicados):**
   - **Opción A (GitHub CD nativo de Netlify):** en el dashboard de `turnosmed-utn` → *Project configuration → Continuous deployment → Link repository* (`mbeorlegui/TurnosMed`, rama `main`). Genera Deploy Previews automáticos en cada PR.
   - **Opción B (GitHub Actions gated por tests):** el workflow [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) incluye el job `deploy-netlify` tras `security-hygiene`, `backend-ci` y `frontend-ci`. Solo requiere agregar el secreto `NETLIFY_AUTH_TOKEN` (y opcionalmente las variables `VITE_API_BASE_URL` / `NETLIFY_SITE_ID`) en *GitHub → Settings → Secrets and variables → Actions*.
5. Actualizar `CORS_ORIGINS=https://turnosmed-utn.netlify.app` y `CORS_ORIGIN_REGEX=^https://[a-z0-9-]+--turnosmed-utn\.netlify\.app$` en Render y reiniciar el servicio.

---

## 5. Verificación Automática Post-Despliegue y Recolección de Evidencias

Ejecutar desde la raíz del repositorio una vez activos Frontend y Backend:

```bash
python scripts/verify-silicon-evidence.py \
  --backend-url https://turnosmed-backend-yenu.onrender.com \
  --frontend-url https://turnosmed-utn.netlify.app \
  --output-json docs/silicon-evidence-prod.json
```

> **Nota OWASP API3:** Nunca subas el archivo `.env` real ni `*.tmbak` al repositorio. Antes de cada push verificá con `python scripts/audit-secrets.py`.
