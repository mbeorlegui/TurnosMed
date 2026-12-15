# TurnosMed — Tabla de Stack Tecnológico Justificado

> **Documento de soporte técnico (Fase 1 · Sección 2 de `Entrega_2_N2.docx`)**  
> **Fuentes:** [Design.md](../Design.md) · [grill-me.md](../grill-me.md) · [ROADMAP.md](../ROADMAP.md)

---

## 1. Arquitectura General: Monolito Modular

TurnosMed adopta una arquitectura de **Monolito Modular** en un único monorepo (`/backend` + `/frontend`), separando estrictamente tres dominios de negocio y límites de confianza dentro del backend:

| Dominio | Ruta | Responsabilidad y Aislamiento |
| :--- | :--- | :--- |
| **1. Seguridad y Admin** | `backend/app/domains/security_admin` | Autenticación, 2FA TOTP diario, timeout 30m, vencimiento de contraseñas, RBAC/ABAC estricto (`403` a `ADMIN` sobre datos clínicos/pacientes), parámetros del consultorio, telemetría técnica sin PII y backups cifrados `.tmbak` (Modos 1 y 2). |
| **2. Turnos y WhatsApp** | `backend/app/domains/scheduling_whatsapp` | Agendas multiprofesionales, especialidades, bloqueos, reserva multicanal con bloqueo atómico `TTL 5m` (`RN-02`), máquina de 9 estados, sobreturnos exclusivos (`RN-01`), sala de espera, `Cancelar Jornada (H-03)`, recordatorios y Orquestador Híbrido WhatsApp (Reglas vs. LLM con guardarraíl `RN-04` y Handoff). |
| **3. Clínico (HCE) y Adjuntos** | `backend/app/domains/clinical_hce` | Perfil Clínico Basal Estructurado (Alergias, Antecedentes, Medicación Habitual con borrado lógico), Evoluciones Episódicas inmutables (`RN-03`), borradores automáticos (`H-01`/`RN-08`), Adendas vinculadas y gestión de adjuntos privados S3/MinIO (`ADMINISTRATIVO` vs. `CLINICO`, Signed URLs 5 min). |

**Por qué Monolito Modular y no Microservicios:** Para la escala operativa de un consultorio multiprofesional, un monolito modular brinda transacciones **ACID inmediatas** sobre una única base PostgreSQL (clave para evitar colisiones de turnos entre Web, WhatsApp y Recepción), menor latencia y menor complejidad operativa, manteniendo fronteras estrictas de módulos que permitirían extraer el Orquestador de WhatsApp a futuro si escalara a una red multi-clínica.

---

## 2. Tabla de Stack Tecnológico Justificado

| Capa / Componente | Tecnología Elegida | Alternativas Evaluadas y Descartadas | Justificación Técnica y Regulatoria |
| :--- | :--- | :--- | :--- |
| **Frontend (SPA)** | **React 18 + TypeScript + Vite + Tailwind CSS** | Next.js (App Router), Jinja2 + HTMX | SPA reactiva de muy baja latencia, ideal para sostener los 4 paneles segregados por rol con contadores en vivo (`TTL 05:00` en Portal Web y reloj de inactividad `28m/30m` con autoguardado en Visor Médico), tipado estricto en TypeScript y despliegue continuo en Netlify (`netlify.toml` con headers OWASP y fallback SPA). |
| **Backend (API & Dominios)** | **Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic** | Node.js + Fastify/Express + Prisma, NestJS + Prisma | Generación automática de **OpenAPI / Swagger UI (`/docs`)** exigida en la consigna, validación estricta de esquemas con Pydantic, soporte nativo `async`, migraciones determinísticas con Alembic y ecosistema maduro para criptografía (`cryptography`), 2FA (`pyotp`) e integración IA. |
| **Base de Datos Principal** | **PostgreSQL 16** (Docker en local / **Supabase** en producción) | MongoDB / NoSQL documental, Bases Vectoriales, Bases de Grafos | Garantiza transacciones **ACID** y soporte para **índices únicos parciales** (`UNIQUE (id_profesional, fecha_hora_inicio) WHERE es_sobreturno = false AND estado NOT IN ('CANCELADO', 'REPROGRAMACION_PENDIENTE')`), `CHECK CONSTRAINTS` (`RN-07` matrícula obligatoria) y columnas `JSONB` para sesiones/logs de WhatsApp. Las bases vectoriales y de grafos se descartaron por sobreingeniería (`Design.md` §3.3): el LLM nunca hace RAG sobre la HCE. |
| **Object Storage & Bóveda de Backups** | **MinIO** (local) / **Supabase Storage S3** (producción) vía `boto3` | Guardar binarios en `BYTEA` de PostgreSQL; disco local efímero de Render | Desacopla binarios pesados (`JPG`, `PNG`, `PDF` ≤ 10 MB de órdenes, carnets y estudios clínicos) de la base transaccional, permite buckets estrictamente privados con **Signed URLs temporales de 5 minutos** (`RN-05`) y persiste paquetes de backup cifrados `.tmbak` fuera del disco efímero del contenedor. |
| **Modelo IA (LLM) & Orquestación** | **Groq API (Llama 3.x)** en producción + **Ollama** en local (`LLM_PROVIDER=groq\|ollama`) vía **SDK OpenAI-compatible** + **Orquestador Híbrido Propio** | Google Gemini API, OpenAI API, SaaS externo de turnos, Bot solo reglas o solo LLM | Permite conmutar en tiempo real entre **Motor de Reglas** y **Asistente LLM** desde el Panel Admin, aplicando guardarraíl clínico estricto (`RN-04` y OWASP `LLM01`), aislamiento total respecto de la HCE, fallback automático ante fallos y métricas reales de `tokens` y `ms`. El mismo cliente OpenAI-compatible habilita contraste directo entre Groq (nube) y Ollama (SLM local, Sección 7). |
| **Canal WhatsApp** | **Webhook Meta WhatsApp Cloud API** (validación firma HMAC) + **Simulador Interactivo en Frontend** | Solo Meta Cloud API; solo simulador web | Cumple la integración real de producción con verificación criptográfica de firma de webhook y, a la vez, permite auditoría en vivo sin fricción desde el navegador utilizando exactamente el mismo orquestador backend. |
| **Seguridad, 2FA y Backups Cifrados** | **Argon2id (`argon2-cffi`) + JWT (`PyJWT`) + TOTP (`pyotp`) + `AES-256-GCM` / `HMAC-SHA256` / KDF (`cryptography`)** | Bcrypt sin política de vencimiento; 2FA solo por email; dumps SQL en texto plano | Garantiza el marco regulatorio argentino (**Ley 25.326** y **Ley 26.529**): 2FA diario obligatorio (más `DEMO_MODE` por `.env`), expiración por inactividad de 30m con autoguardado, y backups `.tmbak` ilegibles fuera de la aplicación (cifrado híbrido con contraseña Admin + `APP_MASTER_KEY` + `Recovery Key`). |
| **Observabilidad y Auditoría** | **Swagger UI (`/docs`) + Logger JSON Estructurado Sanitizado + `/api/health` + `/api/metrics` + Vista de Telemetría Admin** | Solo logs de consola sin estructura; stack externo Prometheus/Grafana | Entrega trazabilidad verificable en producción (`HTTP`, `ms`, `tokens`, payloads JSON sanitizados sin PII/datos clínicos) cumpliendo la Evidencia Empírica de Silicio y la segregación del rol `ADMIN` sin agregar infraestructura redundante. |
| **Hosting, CI/CD y Entorno Local** | **Netlify** (`netlify.toml`, Frontend) + **Render** (`render.yaml`, Backend) + **Supabase** (PostgreSQL + Storage S3) + **GitHub Actions** + **Docker Compose** local | Vercel, Railway, Render full-stack + Neon + R2, AWS / Cloud Run | 100% viable en capa gratuita, con despliegue automático desde GitHub, headers de seguridad OWASP en CDN, PostgreSQL persistente sin caducidad de 30 días y entorno local reproducible en un solo comando (`docker compose up --build`) sin requerir Python ni Node nativos en el host. |

---

## 3. Controles de Seguridad Integrados desde Fase 1 (OWASP)

- **OWASP API3 (Protección de Secretos):** Ninguna clave o credencial se almacena en el código fuente; toda configuración sensible proviene de variables de entorno documentadas en [.env.example](../.env.example) y protegidas por [.gitignore](../.gitignore).
- **Privacidad / Ley 25.326:** El logger estructurado (`backend/app/core/logging.py`) aplica sanitización recursiva obligatoria (`[REDACTED]`) sobre campos sensibles, credenciales, PII de pacientes y contenido clínico antes de emitir cualquier evento JSON o almacenarlo en telemetría técnica.
- **Límites de Confianza por Dominio:** La estructura de paquetes bajo `backend/app/domains/` separa explícitamente `security_admin`, `scheduling_whatsapp` y `clinical_hce` para reforzar la segregación de funciones (`CA-03`) y el aislamiento clínico del LLM (`RN-04`).
