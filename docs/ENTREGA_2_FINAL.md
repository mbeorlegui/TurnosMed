# TurnosMed — Trabajo de Fin de Ciclo · Entrega 2 (Nivel 2: Desarrollo de Software en Co-Work)

> **Institución:** Universidad Tecnológica Nacional · Facultad Regional Buenos Aires (UTN FRBA) · Centro de e-Learning  
> **Curso:** Inteligencia Artificial para Programadores  
> **Entrega:** Entrega 2 — Aplicación Real, Repositorio y Auditoría de Silicio  
> **Fecha:** Diciembre 2026  

![Ingeniería en Producción TurnosMed](./evidencias/portada_ingenieria_turnosmed.jpg)

---

## Portada Formal y Ficha Técnica

| Campo de Ficha Técnica | Especificación del Equipo |
| :--- | :--- |
| **Nombre del Proyecto** | **TurnosMed** — Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica |
| **Integrantes y Roles** | **Matías Beorlegui** (Arquitectura, Lógica Backend & Cómputo/DevOps) · **Nicolás Biancaniello** (Frontend, UX/UI & CI/CD) · **Nicolás Eduardo Pérez** (Modelo de Datos & Reglas de Negocio) · **Guillermo Scatturice** (Seguridad, Auditoría & Análisis Funcional) |
| **Área / Dominio de Aplicación** | Salud — Gestión Clínica, Turnos Multicanal e Historia Clínica Electrónica (Marco Legal Argentino: Ley 25.326 y Ley 26.529) |
| **Organización Destinataria** | Consultorios Médicos Multiprofesionales y Policonsultorios Privados (PyMEs de Salud en Argentina) |
| **Resumen Ejecutivo (Abstract)** | Los consultorios multiprofesionales sufren fragmentación operativa cuando las reservas ingresan en simultáneo por WhatsApp, web y recepción sin sincronización atómica con la sala de espera ni aislamiento de la Historia Clínica Electrónica (HCE). **TurnosMed** resuelve este problema mediante un **Monolito Modular** en producción (React/Vite en Netlify, FastAPI en Render y PostgreSQL 16 + Storage S3 privado en Supabase) dividido en tres dominios con fronteras estrictas: `security_admin`, `scheduling_whatsapp` y `clinical_hce`. El sistema implementa bloqueo temporal atómico de 5 minutos (`RN-02`) con índice único parcial anti-colisión, calendario mensual interactivo con autogestión de horarios médicos y excepciones por fecha, un **Orquestador Híbrido de WhatsApp** conmutable en vivo entre Motor de Reglas y LLM (**Groq `llama-3.3-70b-versatile`** en nube / **Ollama `gemma4:e2b`** en local) blindado por el guardarraíl clínico `RN-04` y defensa `OWASP LLM01`, segregación estricta de funciones (`CA-03`: `ADMIN` bloqueado con `403` en datos clínicos y consola técnica de métricas), 2FA diario TOTP anti-replay, evolución clínica inmutable con Adendas (`RN-03`), autoguardado por inactividad (`CA-04`) y backups cifrados `.tmbak` (`AES-256-GCM` + `HMAC-SHA256`). Desarrollado mediante Co-Work asistido por IA con historial progresivo de commits y CI/CD automatizado, elimina colisiones de agenda, protege datos sensibles de salud y habilita operación híbrida con IA local a costo cero por token. *(224 palabras)* |

---

## Tabla Obligatoria de Acceso Directo (Primera Página)

| Recurso Obligatorio | URL / Enlace Directo | Criterio de Auditoría Docente |
| :--- | :--- | :--- |
| **Repositorio de Código (GitHub)** | https://github.com/mbeorlegui/TurnosMed | Repositorio público con historial progresivo real (`80+` commits en ramas por fase y PRs de QA, seguridad, Core Web Vitals, dashboard técnico, identidad visual y calendario interactivo), CI/CD en GitHub Actions y cero archivos `.zip`/`.rar`. |
| **Aplicación en Vivo (Producción)** | https://turnosmed-utn.netlify.app | Frontend SPA React 18 / Vite activo en Netlify (optimizado en Core Web Vitals/Lighthouse + identidad visual Custodia) conectado al backend en producción (`DEMO_MODE=true` para auditoría en vivo de 2FA, Portal Público `/reservar` y Simulador `/whatsapp-sim`). |
| **Consola / Logs / Swagger / Dashboards** | **Swagger UI:** https://turnosmed-backend-yenu.onrender.com/docs<br>**Health Check:** https://turnosmed-backend-yenu.onrender.com/api/health<br>**Métricas en Vivo:** https://turnosmed-backend-yenu.onrender.com/api/metrics | Documentación OpenAPI 3 interactiva, chequeo en tiempo real de PostgreSQL + buckets S3 privados y métricas técnicas sanitizadas (HTTP, latencia `p95` en `ms` y telemetría LLM sin PII). *(Nota operativa: la instancia gratuita de Render hiberna tras ~15 min sin tráfico, por lo que la primera solicitud puede demorar ~30–50 s en cold start).* |
| **Video Demo Demostrativo (Opcional)** | *No requerido — la aplicación se encuentra 100% activa y accesible públicamente en vivo.* | Todos los flujos (Login, 2FA, Portal Público TTL 5m con calendario, Simulador WhatsApp RN-04, Agenda con horarios médicos, HCE y Panel Admin de Métricas) son verificables en directo desde los enlaces anteriores. |

---

## Sección 1 · Arquitectura Técnica Definitiva y Modelo UML

### 1.1. Diagrama de Arquitectura Completo en Producción

TurnosMed adopta una arquitectura de **Monolito Modular** desplegado en tres plataformas cloud gratuitas con fronteras explícitas de seguridad y cumplimiento regulatorio (**Leyes 25.326 y 26.529**):

![Diagrama de Arquitectura Definitiva en Producción](./evidencias/diagrama_arquitectura_prod.png)

```mermaid
flowchart LR
    subgraph Client["Frontend SPA (Netlify CDN)"]
        PUB["Portal Público /reservar\n(TTL 05:00 + Adjunto Opcional)"]
        SIM["Simulador WhatsApp /whatsapp-sim"]
        REC["Panel Recepcionista\n(Agenda + Sala + Handoff)"]
        MED["Visor Médico HCE\n(Banner Alergias + RN-03)"]
        ADM["Panel Admin Técnico\n(CA-03: 403 en Pacientes/HCE)"]
    end

    WA["Meta WhatsApp Cloud API\n(Webhook HMAC-SHA256)"]

    subgraph Backend["Backend FastAPI — Monolito Modular (Render)"]
        MW["Middleware Pipeline:\nCORS -> Logger JSON Sanitizado -> RateLimit (API4) -> CA-03"]
        D1["Dominio 1: security_admin\nAuth Argon2id, 2FA TOTP, RBAC/ABAC,\nBackups .tmbak AES-256-GCM"]
        D2["Dominio 2: scheduling_whatsapp\nAgendas, TTL 5m RN-02, Sala Espera,\nOrquestador Híbrido WA (RN-04)"]
        D3["Dominio 3: clinical_hce\nPerfil Basal (activo=false),\nEvoluciones RN-03, Adendas, S3"]
    end

    subgraph Data["Persistencia & Storage (Supabase)"]
        PG[("PostgreSQL 16 ACID\n12 Entidades + Índice Parcial RN-02")]
        S3[("Object Storage S3 Privado\nturnosmed-attachments (Signed URL 5m)\nturnosmed-backups (.tmbak)")]
    end

    subgraph AI["Inferencia IA (SDK OpenAI-Compatible)"]
        GROQ["Groq API (Prod)\nllama-3.3-70b-versatile"]
        OLLAMA["Ollama (Local SLM)\ngemma4:e2b / llama3.2"]
    end

    Client -->|HTTPS + JWT| MW
    WA -->|Webhook Firmado| MW
    MW --> D1 & D2 & D3
    D1 & D2 & D3 -->|SQLAlchemy ACID| PG
    D1 & D3 -->|boto3 S3| S3
    D2 -->|Solo Grilla Anónima| AI
    D3 -.->|BLOQUEADO RN-04| AI
```

### 1.2. Diagrama UML de Secuencia (Concurrencia `RN-02` y Orquestador Híbrido `RN-04`)

El siguiente diagrama detalla la interacción exacta de métodos, serialización de contratos JSON, manejo de excepciones (`409 Conflict`, fallback `503`) y bloqueo preventivo de seguridad (`OWASP LLM01` / `RN-04`):

![Diagrama UML de Secuencia](./evidencias/uml_secuencia_turnos_wa.png)

```mermaid
sequenceDiagram
    autonumber
    actor P as Paciente (Web / WA)
    participant API as FastAPI (scheduling_whatsapp)
    participant GUARD as LLM Connector (RN-04 / LLM01)
    participant LLM as Groq / Ollama (OpenAI SDK)
    participant DB as PostgreSQL 16 (TURNOS / HANDOFF)

    rect rgb(14, 42, 71)
        Note over P,DB: Flujo A — Reserva Multicanal Atómica con TTL 5m (CA-01 / RN-02)
        P->>API: POST /api/v1/public/appointments/hold {dni, slot}
        API->>DB: INSERT TURNOS (estado='SOLICITADO', bloqueo_expira_en=now+5m)
        alt Slot libre
            DB-->>API: Commit ACID OK
            API-->>P: HTTP 201 {hold_id, ttl_seconds: 300}
        else Colisión simultánea (Índice Único Parcial RN-02)
            DB-->>API: IntegrityError (UniqueViolation)
            API-->>P: HTTP 409 Conflict + próximos horarios alternativos
        end
    end

    rect rgb(12, 56, 46)
        Note over P,DB: Flujo B — Orquestador Híbrido WhatsApp + Guardarraíl RN-04 / OWASP LLM01
        P->>API: POST /api/v1/whatsapp/simulator/message {telefono, mensaje}
        API->>DB: Pre-ID DNI en PACIENTES + lectura grilla horaria anónima
        API->>GUARD: analyze_message_with_llm(sanitized_msg, anonymous_slots)
        alt Mensaje con síntomas/medicación (RN-04) o Prompt Injection (LLM01)
            GUARD-->>API: BLOCKED PRE-LLM (0 tokens) -> intent="DERIVAR"
            API->>DB: UPSERT SESIONES_WHATSAPP_HANDOFF (ticket Recepción)
            API-->>P: HTTP 200 (Derivación inmediata a Recepción)
        else Consulta administrativa válida
            GUARD->>LLM: POST /v1/chat/completions (<paciente_mensaje> delimitado)
            alt Respuesta HTTP 200 válida
                LLM-->>GUARD: JSON {intent, slot_index, reply} + usage(tokens, ms)
                GUARD-->>API: LLMDecision + telemetría sanitizada
                API-->>P: HTTP 200 respuesta estructurada
            else Error/Timeout API externa (HTTP 503)
                LLM-->>GUARD: Timeout / Error
                GUARD-->>API: fallback_triggered=true -> Motor de Reglas
                API-->>P: HTTP 200 (Degradación controlada a menú estructurado)
            end
        end
    end
```

---

## Sección 2 · Stack Tecnológico Justificado (Tabla Obligatoria)

| Componente | Tecnología Seleccionada | Justificación Técnica (Por qué esta y no otra) |
| :--- | :--- | :--- |
| **Frontend** | **React 18 + TypeScript + Vite + Tailwind CSS** | Frente a Next.js o templates Jinja2/HTMX, una SPA pura ofrece latencia mínima en transiciones entre vistas clínicas, tipado estricto de contratos API y control preciso de estados temporales en vivo (contador `TTL 05:00` en `/reservar`, reloj de inactividad `28m/30m` con autoguardado `CA-04` en el Visor Médico y chat reactivo en `/whatsapp-sim`). |
| **Backend** | **Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic** | Frente a Node.js/Express o Go, FastAPI genera automáticamente **OpenAPI 3 / Swagger UI (`/docs`)**, valida contratos estrictos con Pydantic v2, soporta E/S asíncrona hacia APIs LLM y cuenta con librerías auditadas para seguridad clínica (`argon2-cffi`, `PyJWT`, `pyotp`, `cryptography` para `AES-256-GCM`/`HMAC-SHA256` y `boto3`). |
| **Base de Datos** | **PostgreSQL 16 (Supabase en prod / Docker en local)** | Frente a MongoDB, SQLite o bases vectoriales (ChromaDB/Pinecone), PostgreSQL garantiza transacciones **ACID**, `CHECK CONSTRAINTS` (`RN-07` matrícula obligatoria), `JSONB` para sesiones WhatsApp y sobre todo **índices únicos parciales** (`RN-02`), imposibles en SQLite simple o NoSQL sin bloqueos distribuidos complejos. Las bases vectoriales se descartaron por sobreingeniería: el LLM tiene prohibido hacer RAG sobre la HCE (`RN-04`). |
| **Object Storage & Bóveda** | **Supabase Storage S3 (prod) / MinIO (local)** vía `boto3` | Frente a guardar binarios en `BYTEA` o disco local efímero de Render, S3 desacopla adjuntos (`JPG`/`PNG`/`PDF` ≤ 10 MB) en buckets estrictamente privados con **Signed URLs de 5 minutos** (`RN-05`) y resguarda los paquetes cifrados `.tmbak` fuera del contenedor efímero. |
| **Modelo de IA** | **Groq API (`llama-3.3-70b-versatile`) en prod + Ollama (`gemma4:e2b` / `llama3.2`) en local** | Frente a APIs cerradas más costosas o modelos gigantes innecesarios para clasificación de intención administrativa, Groq aporta latencia sub-segundo en capa gratuita con contrato OpenAI-compatible, permitiendo alternar mediante una sola variable (`LLM_PROVIDER=groq\|ollama`) hacia un SLM local (`gemma4:e2b` cuantizado `Q4_K_M`) con costo `$0.00/token` y soberanía total de datos. |
| **Orquestación** | **Orquestador Híbrido Propio (`whatsapp_orchestrator.py` + `llm_connector.py`)** | Frente a LangChain o n8n, la orquestación propia elimina dependencias infladas, permite conmutar en tiempo real entre **Motor de Reglas** y **LLM**, garantiza determinismo en la máquina de estados, impone el guardarraíl clínico `RN-04` antes y después de la inferencia y ejecuta fallback automático ante caídas externas. |
| **Despliegue / Hosting** | **Netlify (`netlify.toml`) + Render (`render.yaml`) + Supabase + GitHub Actions CI/CD** | Frente a AWS/Cloud Run (mayor complejidad y costos fijos) o hosts sin PostgreSQL persistente, esta tríada opera en capa gratuita real con TLS automático, headers de seguridad OWASP en CDN, migraciones Alembic en arranque y pipeline CI/CD que ejecuta `ruff`, `pytest`, `tsc`, `vitest`, auditoría OWASP API3 y smoke E2E antes de desplegar. |

---

## Sección 3 · Evidencia Empírica de Silicio (Obligatorio)

### 3.1. Capturas de Pantalla del Frontend en Producción (`https://turnosmed-utn.netlify.app`)

#### Captura 1 — Pantalla Principal / Login y Accesos Multicanal (`/login`)
![Captura 1 Login Principal en Producción](./evidencias/01_login_principal_prod.png)

#### Captura 2 — Flujo Central de Reserva Pública con Bloqueo Atómico `TTL 05:00` y Adjunto Opcional (`/reservar`)
![Captura 2 Flujo Central de Reserva en Producción](./evidencias/02_flujo_central_reserva_prod.png)

#### Captura 3 — Salida Procesada por el Orquestador WhatsApp con Guardarraíl Clínico `RN-04` y Handoff (`/whatsapp-sim`)
![Captura 3 Salida IA y Guardarraíl RN-04 en Producción](./evidencias/03_salida_ia_whatsapp_prod.png)

### 3.2. Trazas de Terminal y Logs Reales de Producción (`HTTP 200`, `ms`, `tokens`)

Verificación ejecutada en vivo el `2026-12-10T00:27:54Z` contra `https://turnosmed-backend-yenu.onrender.com` y `https://turnosmed-utn.netlify.app` (evidencia completa en [`docs/silicon-evidence-prod.json`](./silicon-evidence-prod.json) y [`docs/evidencias/prod-llm-silicon-evidence.json`](./evidencias/prod-llm-silicon-evidence.json)):

```text
[200] GET /api/health                                        | server=1097.86ms | req=4d0d8667-6c8d-4d9d-814e-3002ef4f71a3
[200] GET /docs (Swagger UI)                                 | server=0.16ms    | req=99ed430b-4841-4a9b-99db-02222e870175
[200] GET / (Frontend SPA Netlify)                           | client=1155.50ms | has_root=true
[200] POST /api/v1/auth/login (ADMIN)                        | server=3214.37ms | req=943d5a07-bd51-4d57-ac43-40a995298ce3
[403] GET /api/v1/patients as ADMIN (CA-03 expects 403)      | server=576.90ms  | req=1cbdfab1-106c-4f84-9a74-7164f3cbd3ee
[200] POST /api/v1/whatsapp/simulator/message (Pre-ID)       | server=1717.85ms | req=8c572fb3-68ae-4f17-9125-90310ca3737a
[200] POST /api/v1/whatsapp/simulator/message (RN-04 Guard)  | server=1515.77ms | req=85952b48-085a-4bf7-bc98-aa31996cf8e0
[200] GET /api/metrics                                       | server=0.72ms    | req=bb90d24a-08b8-4af9-b0b3-1b604b497124
[200] GET /api/v1/admin/telemetry?limit=15                   | server=1388.39ms | req=749bebd4-395c-482d-a9a5-bbc6b1e20499
```

**Payload JSON real de `/api/metrics` en producción + telemetría LLM (guardarraíl `RN-04` y fallback controlado):**
```json
{
  "service": "TurnosMed",
  "environment": "production",
  "http": {
    "total_requests": 394,
    "status_codes": { "200": 389, "201": 1, "403": 2, "405": 2 },
    "latency": { "avg_ms": 1181.18, "min_ms": 0.28, "max_ms": 4535.38, "p95_ms": 1710.15 }
  },
  "llm": {
    "total_calls": 2,
    "guardrail_blocks": 1,
    "fallback_triggers": 1,
    "by_provider": { "groq": 2 },
    "latency": { "avg_ms": 384.3, "min_ms": 0.0, "max_ms": 768.59, "p95_ms": 768.59 }
  },
  "ollama_local_benchmark": {
    "provider": "ollama",
    "model": "gemma4:e2b",
    "http_status": 200,
    "latency_ms": 87556.24,
    "prompt_tokens": 432,
    "completion_tokens": 283,
    "total_tokens": 715,
    "tokens_per_second": 3.65,
    "cost_usd": 0.0
  }
}
```

---

## Sección 4 · Evaluación UX/UI y Heurísticas de Nielsen

### 4.1. Contraste contra las Heurísticas de Nielsen

| Heurística de Nielsen | ¿Cumple? | Evidencia Concreta en el Sistema |
| :--- | :---: | :--- |
| **1. Visibilidad del estado del sistema** | **Sí** | Contador regresivo visible `TTL 04:53` y calendario mensual coloreado en reserva pública (`PublicBookingPage.tsx`); mini-calendario interactivo en sidebar/popover con indicadores por día (ocupados, libres, especiales y bloqueos) y grilla cronológica unificada en `ReceptionAgendaView.tsx`; badges en vivo `Motor`, `Modo`, `Sesión: HANDOFF_RECEPCION` y `Guardarraíl RN-04 Activado` en `WhatsAppSimulatorPage.tsx`; reloj de sesión `30m` con alerta modal a los `28m` (`AppShell.tsx`) y dashboard técnico en vivo `Métricas y Servidor` para `ADMIN`. |
| **2. Coincidencia con el mundo real** | **Sí** | Vocabulario clínico-administrativo argentino (`DNI`, `Obra Social / Prepaga`, `Sobreturno`, `Matrícula MN/MP`, `Sala de Espera`, `Adenda`), identidad visual institucional (`TurnosMedLogo`) y traducción de excepciones HTTP (`401`, `403`, `409`, `429`, `500`) mediante `extractFriendlyError` en `frontend/src/lib/api.ts`, sin filtrar jamás stacktraces de Python ni códigos crudos. |
| **3. Control y libertad del usuario** | **Sí** | Botón explícito **`Omitir y Confirmar Turno`** en la carga opcional de adjuntos (`RN-05`); botón `Reiniciar conversación` en el Simulador WhatsApp; autogestión de horarios generales y excepciones por fecha extendibles desde **`Mi Horario`** (`DoctorSchedulePanel.tsx`); confirmación previa a cierre definitivo inmutable (`RN-03`) y recuperación voluntaria de borradores tras timeout (`CA-04`). |
| **5. Prevención de errores** | **Sí** | Validación previa en frontend de tipo MIME (`JPG`/`PNG`/`PDF`) y tamaño `≤ 10 MB` antes de subir archivos; validación de matrícula médica obligatoria (`RN-07`), contador de 1000 caracteres en Handoff y validación de fechas en HCE/Reservas; ocultamiento de menús ajenos al rol (`CA-03`) y filtro pre-LLM de entradas inválidas o clínicas para evitar gasto innecesario de tokens. |
| **9. Ayuda para reconocer, diagnosticar y recuperarse de errores** | **Sí** | Ante colisión `409 Conflict` (`CA-01`), la interfaz explica que el turno acaba de ocuparse y ofrece los próximos horarios libres para reintentar en un clic; ante indisponibilidad de Groq (`HTTP 503`), el orquestador informa la degradación controlada y continúa la atención sin pérdida de estado mediante el Menú de Reglas. |

### 4.2. Prueba con Usuario Real (Protocolo y Hallazgos)

Se diseñó y documentó el guion estructurado de evaluación en [`docs/PRUEBA_USUARIO_REAL.md`](./PRUEBA_USUARIO_REAL.md) cubriendo las 4 tareas críticas (Reserva Web con `TTL 05:00`, Simulador WhatsApp con síntoma `RN-04`, toma de ticket en Bandeja Handoff y revisión de Banner de Alergias + Adenda en HCE). Durante las sesiones de validación funcional y auditoría QA sobre el despliegue vivo en Netlify + Render se detectaron y resolvieron fricciones reales de usabilidad:
- **UX-01 (Bandeja Handoff WhatsApp):** Inicialmente los nombres de remitentes aparecían como códigos internos (`BOT`/`USER`) y el divisor de reinicio de sesión era poco visible → **Ajuste implementado** (commits `9676f14` y `69975cc`): se mapearon etiquetas humanas, se ajustó la altura del drawer de adjuntos y se agregó divisor visual de reinicio.
- **UX-02 (Tabla de Usuarios Admin):** Los roles `ADMIN`, `MEDICO` y `RECEPCIONISTA` se distinguían solo por texto plano → **Ajuste implementado** (commit `56e92f3`): se incorporaron íconos y badges diferenciados por rol, facilitando la auditoría visual de matrículas `RN-07`.
- **UX-03 (Simulación de Timeout `28m/30m` en HCE):** El botón de simulación de expiración de sesión para auditoría docente presentaba un problema de disparo de estado → **Ajuste implementado** (commit `402bc94`): se corrigió el disparador garantizando la transición limpia a `BORRADOR_PENDIENTE` (`CA-04`).
- **UX-04 (QA Integral, Accesibilidad Lighthouse e Identidad Visual):** Se corrigieron 29 hallazgos funcionales, responsive y de seguridad (`PR #16`), se optimizaron Core Web Vitals, SEO y accesibilidad Lighthouse + manifiestos agénticos `llms.txt`/`ard.json` (`PR #15`, `#21`, `#23`) y se integró el kit oficial de logotipo Custodia (`PR #24`).
- **UX-05 (Calendario Interactivo y Autogestión de Horarios Médicos):** Se reemplazó el selector de fecha nativo por un mini-calendario mensual coloreado (sidebar, popover `Fecha` y `/reservar`), grilla unificada de turnos libres/ocupados con `+ Asignar`, selección rápida por médico en Recepción y panel `Mi Horario` con excepciones por fecha extendibles (`PR #22`).

---

## Sección 5 · Log de Ciberseguridad OWASP (5 Controles Mitigados en Código)

| Riesgo Identificado | Tipo / Estándar | Medida Implementada en Código |
| :--- | :--- | :--- |
| **Inyección de Prompt (Prompt Injection) y Evasión de Rol Clínico** | **OWASP LLM01** | En `backend/app/domains/scheduling_whatsapp/llm_connector.py`: sanitización de caracteres de control (`MAX_USER_MESSAGE_LENGTH = 600`), detección pre-LLM de patrones de jailbreak/exfiltración (`_INJECTION_PATTERNS`) y síntomas/medicación (`_CLINICAL_PATTERNS` — `RN-04`), delimitación estricta de entrada con `<paciente_mensaje>...</paciente_mensaje>`, aislamiento físico del módulo `clinical_hce` y filtro post-LLM de salida. |
| **Exposición de Secretos y API Keys** | **OWASP API3** | Configuración 100% basada en variables de entorno (`backend/app/core/config.py`), validación fail-fast en producción (`validate_production_secrets()` exige `>= 32 chars` sin placeholders), `.gitignore` bloqueando `.env` y `*.tmbak`, contenedor backend no-root (`appuser`), headers HTTP endurecidos (`netlify.toml` + `middleware.py`) y escáner automático `scripts/audit-secrets.py` en GitHub Actions (`security-hygiene`). |
| **Fuga de Privacidad y Datos Sensibles de Salud** | **Ley 25.326 / Ley 26.529 / GDPR** | Anonimización obligatoria de grilla y calendario público antes de invocar LLMs externos o exponer disponibilidad (`privacy.py`, `/api/v1/public/availability/calendar` con 0 PII), sanitización recursiva `[REDACTED]` en el logger JSON (`logging.py`), enmascarado de DNI y compuerta `DEMO_MODE` en simulador WA, buckets S3 privados con **Signed URLs de 5 min** (`RN-05`) y backups `.tmbak` con **`AES-256-GCM` + `HMAC-SHA256` + `Recovery Key`** (`H-02`). |
| **Denegación de Servicio por Cuota / Abuso de Endpoints (DoS)** | **OWASP API4** | Middleware `RateLimitMiddleware` (`backend/app/core/rate_limit.py`) con cuotas diferenciadas por IP (`120 req/min`), usuario autenticado (`180 req/min`) y endpoints de autenticación (`20 req/min`), poda acotada `max_keys` contra *memory exhaustion*, control `trust_proxy_headers`, lectores de carga en chunks de 64 KB con rechazo `413` (`<= 10 MB` adjuntos / `<= 100 MB` backups) y timeout de `15s` en llamadas LLM. |
| **Escalada de Privilegios / Ruptura de Segregación de Funciones** | **OWASP API1 / API5 (`CA-03`)** | Middleware dedicado `AdminSegregationMiddleware` (`middleware.py`) con verificación en base de datos + dependencias RBAC/ABAC: `ADMIN` recibe `403 Forbidden` auditado en pacientes, agenda, calendario, sala de espera, handoff y HCE; revocación inmediata de JWT (`iat_ts`) en logout/cambio de clave, TOTP anti-replay, aislamiento cruzado entre médicos en borradores HCE, bloqueos y horarios propios (`RN-07`), y escritura HCE exclusiva de `MEDICO`. |

---

## Sección 6 · Registro Crítico de Co-Work en el Desarrollo

| Herramienta IA | Para qué se utilizó | Evaluación Crítica (Aporte vs. Fallos Corregidos) |
| :--- | :--- | :--- |
| **Gemini (Antigravity Agent)** | Entrevista técnica (`/grill-me`), implementación iterativa por fases (Backend FastAPI, migraciones Alembic, Frontend React/TS, cifrado `.tmbak`, calendario interactivo, tests `pytest`/`Vitest`, CI/CD GitHub Actions y despliegue en Netlify/Render). | Aceleró drásticamente el diseño modular, la cobertura de pruebas de aceptación (`CA-01` a `CA-04`), la auditoría de 29 bugfixes QA/Seguridad y el hardening OWASP. Requirió corrección humana en entorno Windows (UTF-8/PowerShell), calibración de estados UI (timer `28m/30m`, etiquetas Handoff) y manejo de zona horaria Argentina bajo runners UTC. |
| **Groq (`llama-3.3-70b-versatile`)** | Inferencia en nube del Orquestador Híbrido de WhatsApp para clasificación de intención sobre grilla horaria anónima. | Excelente compatibilidad con el SDK OpenAI y baja latencia; demostró en producción la necesidad crítica de implementar fallback automático a Motor de Reglas ante respuestas `503` o indisponibilidad de cuota externa. |
| **Ollama Local (`gemma4:e2b` Q4_K_M)** | Auditoría de inferencia 100% local sobre el modelo de datos PostgreSQL de TurnosMed (Sección 7). | Confirmó viabilidad operativa a costo `$0.00/token` y privacidad absoluta sin salida a Internet, pero evidenció latencias altas en CPU (`~3.65 tok/s`), consumo de tokens en modo pensamiento si no se desactiva `think: false` y omisión de filtros de borde en SQL (`id_profesional` y límite superior del día) que exigieron revisión del desarrollador. |
| **GitHub Actions + Ruff + Vitest** | Validación automatizada de calidad, tipos, migraciones PostgreSQL (`68` tests Pytest + `35` tests Vitest), Smoke E2E Docker y detección de secretos en cada PR. | Actuó como red de seguridad indispensable del Co-Work: detectó un error real de poda `max_keys` en el rate limiter, una diferencia de zona horaria UTC vs. Argentina en frontend e impidió regresiones o exposición accidental de credenciales en `main`. |

### Reflexión Obligatoria de Co-Work (1 párrafo)
La construcción coordinada del Monolito Modular con 13 entidades relacionales (incluyendo `AGENDA_EXCEPCIONES_DIA`), 4 paneles segregados por rol en React/TypeScript con calendario mensual interactivo y dashboard técnico, criptografía híbrida `.tmbak` (`AES-256-GCM` + `HMAC-SHA256` con restauración diferencial Modo 2) y la batería completa de pruebas automatizadas (`68` Pytest + `35` Vitest cubriendo `CA-01` a `CA-04`, `RN-01` a `RN-08` y 29 bugfixes QA/Seguridad) hubiera demorado fácilmente el triple sin la asistencia de IA en Co-Work. Sin embargo, el criterio del programador fue determinante para evitar fallos silenciosos críticos que habrían comprometido producción: por ejemplo, garantizar que la protección anti-colisión `CA-01` recayera en un **índice único parcial real en PostgreSQL** (y no en un simple `SELECT` previo susceptible a *race conditions*), verificar que el middleware `AdminSegregationMiddleware` validara el rol en base de datos antes de los routers sin ser evadido por rutas prefijadas, detectar y corregir la poda `max_keys` del rate limiter y el formateo de zona horaria Argentina bajo runners UTC, y auditar manualmente las consultas generadas por el modelo local para evitar filtros SQL incompletos.

---

## Sección 7 · Parte 2: IA Local en tu Proyecto (LLMs / SLMs)

### 1. Sustitución de Componentes
En TurnosMed, el componente candidato inmediato para migrar de la nube (Groq API) a un **Small Language Model (SLM)** local ejecutado con Ollama (`gemma4:e2b`, `llama3.2:3b` o `phi3:mini`) es el **clasificador de intenciones y extractor de slots del Orquestador Híbrido de WhatsApp** (`backend/app/domains/scheduling_whatsapp/llm_connector.py`). Esta llamada realiza una tarea estrictamente acotada: recibir una grilla horaria anónima en JSON (≤ 10 opciones) más el mensaje delimitado del paciente (`<paciente_mensaje>`) y emitir un objeto JSON pequeño (`intent`, `slot_index`, `specialty_hint`, `reply`). Como TurnosMed ya desacopla el proveedor mediante el SDK OpenAI-compatible (`LLM_PROVIDER=groq|ollama`), sustituir esta inferencia por Ollama local reduce el **costo marginal por token a `$0.00`**, eliminando la dependencia de cuotas o facturación por volumen en consultorios con alto tráfico diario de mensajes, manteniendo intactos los guardarraíles determinísticos `RN-04` y `OWASP LLM01` en el backend.

### 2. Aporte al Negocio
Para una PyME de salud en Argentina (policonsultorio o clínica privada), operar con IA local transforma radicalmente la viabilidad comercial y el cumplimiento regulatorio. En primer lugar, bajo la **Ley 25.326 de Protección de Datos Personales** y la **Ley 26.529 de Derechos del Paciente**, garantizar por arquitectura que ningún dato conversacional ni metadato operativo salga del servidor on-premise de la institución elimina objeciones legales y auditorías de transferencia internacional de datos. En segundo lugar, convierte un costo variable impredecible en dólares (tokens en APIs cloud) en un costo fijo predecible en infraestructura propia, a la vez que otorga **resiliencia ante cortes de enlace a Internet** o caídas de proveedores externos: la recepción, la sala de espera, la HCE y el asistente conversacional interno pueden seguir operando en red local sin interrumpir la atención de pacientes.

### 3. Transformación Profesional
Gestionar inferencia local en hardware propio obliga al desarrollador de software a trascender el rol de "consumidor de APIs REST" y dominar restricciones físicas reales de cómputo. En concreto, exige dimensionar la **VRAM/RAM disponible** frente al tamaño del modelo (por ejemplo, `gemma4:e2b` de `4.6B` parámetros en cuantización **`Q4_K_M`** ocupa **`4.27 GB`** en disco/memoria), comprender el impacto de la **cuantización** (`Q4_K_M` vs. `Q8_0` vs. `FP16`) en la precisión de salidas estructuradas JSON, administrar la **ventana de contexto (`context length`)** y el *KV-cache* para evitar degradación o *out-of-memory*, y controlar comportamientos específicos de modelos modernos —como comprobamos empíricamente con `gemma4:e2b`, donde el modo de razonamiento interno (`think`) consumía todo el presupuesto de tokens hasta desactivarlo explícitamente (`think: false`) para obtener respuestas directas.

### 4. Limitaciones Concretas
La ejecución real de nuestra prueba de silicio local expuso con claridad los *trade-offs* frente a la nube. En una estación de trabajo sin GPU dedicada de alta gama, `gemma4:e2b (Q4_K_M)` procesó `715` tokens totales (`432` prompt + `283` completion) en **`87.55 segundos`** (**`3.65 tokens/seg`**), una latencia aceptable para consultas batch o asistentes internos asincrónicos, pero inadecuada para responder chats de WhatsApp en tiempo real si concurren múltiples pacientes simultáneos (donde se requeriría GPU dedicada con ≥ 8–16 GB VRAM para alcanzar > 40 tok/s). Además, se verificó degradación en el rigor sobre restricciones finas: aunque el SLM generó un `JOIN` válido entre `TURNOS` y `PACIENTES` respetando el aislamiento de la HCE (`RN-04`), omitió filtrar por `id_profesional = $1` y la cota superior `< CURRENT_DATE + INTERVAL '1 day'`. Esto demuestra que los SLMs locales son ideales para clasificación y extracción acotada detrás de validaciones Pydantic estrictas, pero no reemplazan la verificación determinística del backend ni la supervisión del ingeniero en lógica crítica.

### Entregable Opcional (Suma Puntos): Ejecución Real de Ollama sobre el Modelo de Datos de TurnosMed

Evidencia capturada en terminal ejecutando `gemma4:e2b` (`4.6B`, cuantización `Q4_K_M`, `4.27 GB`) sobre las 12 entidades PostgreSQL de TurnosMed mediante [`scripts/ollama-local-query.py`](../scripts/ollama-local-query.py) (JSON completo en [`docs/evidencias/ollama-local-evidence.json`](./evidencias/ollama-local-evidence.json)):

![Captura de Ollama Local sobre Modelo de Datos TurnosMed](./evidencias/04_ollama_local_terminal.png)

---

## Sección 8 · Matriz de Evaluación Final (Checklist de Cumplimiento)

| Criterio Evaluado | Peso | Mínimo para Aprobar | Estado TurnosMed |
| :--- | :---: | :--- | :---: |
| **App Funcionando y Enlaces Verificables** | **30%** | Sitio activo en vivo y repositorio público con commits progresivos reales (sin `.zip`). | **Cumplido** (`turnosmed-utn.netlify.app` + `turnosmed-backend-yenu.onrender.com/docs` + `github.com/mbeorlegui/TurnosMed`, `80+` commits) |
| **Arquitectura y Stack Técnico Justificado** | **20%** | Diagramas completos (Arquitectura + UML) y tabla justificando cada componente frente a alternativas. | **Cumplido** (Secciones 1 y 2 + diagramas PNG y Mermaid) |
| **Evaluación UX/UI (Nielsen + Usuarios)** | **20%** | ≥ 5 heurísticas contrastadas con evidencia y prueba con usuario real. | **Cumplido** (Sección 4 + `docs/PRUEBA_USUARIO_REAL.md` + ajustes UX-01 a UX-05) |
| **Reflexión Crítica IA Local (SLMs)** | **20%** | 4 preguntas respondidas con criterio técnico sólido (+ captura opcional de Ollama). | **Cumplido + Bonus** (Sección 7 + ejecución real de Ollama `gemma4:e2b` y captura terminal) |
| **Ciberseguridad y Riesgos OWASP** | **10%** | Log de mínimo 4 riesgos mitigados en código. | **Cumplido** (Sección 5 — 5 riesgos OWASP/Regulatorios mitigados y testeados en CI) |
