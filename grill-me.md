# TurnosMed — Registro de Entrevista Técnica (`/grill-me`) y Decisiones Confirmadas

> **Fecha:** 29 de noviembre de 2026  
> **Propósito:** Documentar todas las preguntas, opciones evaluadas, respuestas elegidas y decisiones técnicas confirmadas para la implementación de **TurnosMed** (Entrega 2 — Nivel 2: Desarrollo de Software en Co-Work).

---

## 1. Preguntas y Respuestas de la Entrevista

### Pregunta 1 · Stack de Backend (Monolito Modular)
- **Pregunta:** ¿Qué stack de Backend elegimos para el Monolito Modular de TurnosMed?
- **Opciones evaluadas:**
  1. **(Recomendada)** Python + FastAPI + SQLAlchemy/Alembic (Swagger `/docs` automático, Pydantic, async nativo, librerías sólidas para `AES-256-GCM` y 2FA).
  2. Node.js + TypeScript + Fastify/Express + Prisma.
  3. Node.js + TypeScript + NestJS + Prisma.
- **Respuesta elegida:** **Python + FastAPI + SQLAlchemy/Alembic**.

---

### Pregunta 2 · Stack de Frontend
- **Pregunta:** Con FastAPI confirmado en Backend, ¿qué stack elegimos para el Frontend (Paneles Recepción, Médico, Admin, Portal Público y Simulador WhatsApp)?
- **Opciones evaluadas:**
  1. **(Recomendada)** React + TypeScript + Vite + Tailwind CSS (SPA rápida, ideal para los 4 roles con timers en vivo de `5m` y `28m/30m`, deploy simple en Vercel).
  2. Next.js (App Router) + TypeScript + Tailwind CSS.
  3. Templates Jinja2 + HTMX + Tailwind CSS.
- **Respuesta elegida:** **React + TypeScript + Vite + Tailwind CSS**.

---

### Pregunta 3 · Arquitectura de Hosting y Producción
- **Pregunta:** Para cumplir con el despliegue obligatorio en producción (30% de la nota) y tener Postgres + S3 + Swagger activos en vivo, ¿qué arquitectura de Hosting preferís?
- **Opciones evaluadas:**
  1. **(Recomendada)** Vercel (Frontend) + Render (Backend FastAPI) + Supabase (PostgreSQL + Storage S3) — 100% viable en capa gratuita, CI/CD automático desde GitHub y Postgres persistente sin vencimiento a 30 días.
  2. Vercel (Frontend) + Railway (Backend + PostgreSQL + Storage).
  3. Render (Frontend + Backend) + Neon (PostgreSQL) + Cloudflare R2 (S3).
  4. Google Cloud Run o AWS (contenedores Docker).
- **Respuesta elegida:** **Vercel (Frontend) + Render (Backend FastAPI) + Supabase (PostgreSQL + Storage S3)**.

---

### Pregunta 4 · Proveedor de IA (LLM) para el Orquestador de WhatsApp
- **Pregunta:** Para el motor LLM del Orquestador de WhatsApp (con guardarraíl clínico `RN-04` y métricas reales de tokens/latencia), ¿qué proveedor de IA vamos a integrar?
- **Opciones evaluadas:**
  1. **(Recomendada)** Google Gemini API (`gemini-2.5-flash`) con orquestación propia + adaptador opcional a Ollama local.
  2. OpenAI API (`gpt-4o-mini`) con SDK oficial y orquestación propia.
  3. **Groq API (Llama 3.x)** compatible con SDK OpenAI — capa gratuita muy rápida y útil para contrastar nube vs. Llama local en Ollama.
- **Respuesta elegida:** **Groq API (Llama 3.x) compatible con SDK OpenAI**.

---

### Pregunta 5 · Canal de WhatsApp en Producción y Auditoría Docente
- **Pregunta:** ¿Cómo resolvemos el canal de WhatsApp en producción para que funcione tanto técnicamente como en la auditoría en vivo del docente?
- **Opciones evaluadas:**
  1. **(Recomendada)** Webhook real de Meta WhatsApp Cloud API (con firma verificable) + Simulador Interactivo de WhatsApp en el Frontend.
  2. Integración exclusiva con Meta WhatsApp Cloud API real.
  3. Solo Simulador Web de WhatsApp en el Frontend.
- **Respuesta elegida:** **Webhook real de Meta WhatsApp Cloud API (con firma verificable) + Simulador Interactivo de WhatsApp en el Frontend**.

---

### Pregunta 6 · 2FA Diario y Autoguardado ante Timeout de 30 Minutos (`H-01` / `CA-04`)
- **Pregunta:** Para que el 2FA diario y el autoguardado ante timeout de 30 min sean 100% reales pero también auditables en vivo por el docente en pocos minutos, ¿cómo preferís manejarlos?
- **Opciones evaluadas:**
  1. **(Recomendada)** 2FA TOTP real (`pyotp`) y reloj real de 30 min + modo `DEMO` configurable por `.env` (muestra código OTP/QR de prueba para cuentas seed y permite disparar simulación de timeout `28m/30m` en Visor Médico).
  2. 2FA TOTP estricto sin ayudas en pantalla y timeout solo por espera real de 30 min.
  3. 2FA por código OTP enviado por email (SMTP/Resend).
- **Respuesta elegida:** **2FA TOTP real (`pyotp`) y reloj real de 30 min + modo `DEMO` configurable por `.env`**.

---

### Pregunta 7 · Almacenamiento de la Bóveda de Backups Cifrados (`H-02` / `H-04`)
- **Pregunta:** En Render (capa gratuita) el disco del contenedor es efímero: ¿dónde almacenamos la Bóveda de Backups Cifrados (`.tmbak` con `AES-256-GCM` + `HMAC-SHA256` + `Recovery Key`)?
- **Opciones evaluadas:**
  1. **(Recomendada)** Guardar paquetes cifrados (`.tmbak`) en un bucket privado de Supabase Storage / S3 (`MinIO` en local) + carga manual de archivo para Modo 1 / Modo 2.
  2. Guardar en disco local del contenedor + descarga/subida por archivo.
  3. Guardar los paquetes cifrados en una tabla `BYTEA` de PostgreSQL.
- **Respuesta elegida:** **Bucket privado de Supabase Storage / S3 (`MinIO` en local) + carga manual de archivo para Modo 1 / Modo 2**.

---

### Pregunta 8 · Observabilidad, Swagger y Logs en Producción
- **Pregunta:** La consigna pide un enlace verificable a "Consola / Logs / Swagger / Dashboards" y trazas reales (`JSON`, `HTTP 200`, `ms` y `tokens`). ¿Cómo exponemos la observabilidad en producción?
- **Opciones evaluadas:**
  1. **(Recomendada)** Swagger UI (`/docs`) + Vista de Telemetría y Logs Técnicos en vivo dentro del Panel Admin (sin datos de pacientes) + `/api/health` y `/api/metrics` públicos.
  2. Solo Swagger UI (`/docs`) + capturas de los logs de consola de Render en el informe final.
  3. Integrar Grafana Cloud / Prometheus externo.
- **Respuesta elegida:** **Swagger UI (`/docs`) + Vista de Telemetría y Logs Técnicos en vivo dentro del Panel Admin (sin datos de pacientes) + `/api/health` y `/api/metrics` públicos**.

---

### Pregunta 9 · Organización del Repositorio y Entorno Local
- **Pregunta:** Dado que tenés Docker instalado pero no Python ni Node nativos en PATH, ¿cómo organizamos el repositorio y el entorno local?
- **Opciones evaluadas:**
  1. **(Recomendada)** Monorepo único (`/backend`, `/frontend`) + `docker-compose.yml` (`PostgreSQL` + `MinIO` + `FastAPI` + `Vite`) + `render.yaml`.
  2. Monorepo único con Python 3.12 y Node 20 instalados nativamente en Windows + Docker solo para PostgreSQL y MinIO.
  3. Dos repositorios separados en GitHub (backend y frontend).
- **Respuesta elegida:** **Monorepo único (`/backend`, `/frontend`) + `docker-compose.yml` + `render.yaml`**.

---

### Pregunta 10 · Integración de IA Local (Ollama) para la Sección 7
- **Pregunta:** Como tenés Ollama instalado en tu PC y la Sección 7 otorga puntos extra por una captura de Ollama consultando el modelo de datos, ¿cómo lo integramos?
- **Opciones evaluadas:**
  1. **(Recomendada)** Soportar `LLM_PROVIDER=groq` (producción) y `LLM_PROVIDER=ollama` (local) usando el mismo SDK OpenAI-compatible + script para capturar Ollama en terminal sobre el modelo de datos de TurnosMed.
  2. Conectar el backend solo a Groq y ejecutar Ollama por separado en terminal únicamente para la captura opcional.
  3. No usar Ollama en absoluto y responder solo las 4 preguntas analíticas de la Sección 7.
- **Respuesta elegida:** **Soportar `LLM_PROVIDER=groq` (producción) y `LLM_PROVIDER=ollama` (local) usando el mismo SDK OpenAI-compatible + script para capturar Ollama en terminal sobre el modelo de datos**.

---

### Pregunta 11 · Flujo de Git y Commits Progresivos
- **Pregunta:** Para cumplir con la directiva obligatoria de "commits progresivos reales" en GitHub, ¿cómo preferís manejar los commits y pushes?
- **Opciones evaluadas:**
  1. Hacer un commit claro y pushear a `main` al cerrar cada fase/hito del `ROADMAP.md`.
  2. **Usar ramas por fase (`feature/fase-1`, `feature/fase-2`...) y mergear a `main` al completar cada fase.**
  3. Solo hacer commits locales y pushear cuando vos me lo pidas explícitamente.
- **Respuesta elegida:** **Usar ramas por fase (`feature/fase-1`, `feature/fase-2`...) y mergear a `main` al completar cada fase**.

---

## 2. Resumen de Decisiones Técnicas Confirmadas

| Área | Decisión Confirmada |
| :--- | :--- |
| **Arquitectura** | Monolito Modular (`/backend` + `/frontend` en monorepo único) con 3 dominios aislados: `security_admin`, `scheduling_whatsapp`, `clinical_hce`. |
| **Backend** | **Python + FastAPI + SQLAlchemy + Alembic** (OpenAPI/Swagger en `/docs`, Pydantic, `cryptography`, `pyotp`, `boto3`). |
| **Frontend** | **React + TypeScript + Vite + Tailwind CSS** (4 paneles segregados + Portal Público Web + Simulador WhatsApp). |
| **Base de Datos** | **PostgreSQL** (Supabase en producción; Docker en local). |
| **Object Storage & Bóveda** | **Supabase Storage S3** en producción / **MinIO** en local (bucket privado para adjuntos clínicos/administrativos con Signed URLs 5m + bucket privado separado para backups `.tmbak`). |
| **Hosting / CI-CD** | **Vercel** (Frontend) + **Render** (`render.yaml`, Backend) + **Supabase** (DB + Storage). |
| **Entorno Local** | **`docker-compose.yml`** (`PostgreSQL` + `MinIO` + `FastAPI` + `Vite`). |
| **IA / LLM** | **Groq API (Llama 3.x)** en producción + **Ollama** en local (`LLM_PROVIDER=groq\|ollama`) vía SDK OpenAI-compatible, orquestación propia con guardarraíl `RN-04` y fallback automático. |
| **Canal WhatsApp** | Webhook real **Meta WhatsApp Cloud API** (firma HMAC) + **Simulador Interactivo** en Frontend. |
| **Seguridad & Auditoría** | `2FA` diario (`pyotp`) + timeout `30m` (aviso `28m` + autoguardado `BORRADOR_PENDIENTE`) + `DEMO_MODE` por `.env` + `AES-256-GCM`/`HMAC-SHA256`/`Recovery Key` + Swagger (`/docs`) + Vista de Telemetría en Panel Admin. |
| **Flujo Git** | Ramas por fase (`feature/fase-1`, `feature/fase-2`, ...) con merge a `main` y actualización de `ROADMAP.md` al cerrar cada fase. |
