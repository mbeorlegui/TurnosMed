# TurnosMed — Evidencia Empírica de Silicio (Sección 3 · Fases 9 y 10)

> **Estado:** **Verificado en Producción** (`2026-12-10`) sobre **Netlify** (`https://turnosmed-utn.netlify.app`), **Render** (`https://turnosmed-backend-yenu.onrender.com`) y **Supabase** (PostgreSQL 16 + Object Storage S3 privado), complementado con ejecución real de **IA Local (Ollama `gemma4:e2b`)**.

---

## 1. Verificación Técnica en Vivo (Ejecución Real en Producción)

Comandos de auditoría reproducibles:
```bash
# Python (Linux / macOS / CI)
python scripts/verify-silicon-evidence.py \
  --backend-url https://turnosmed-backend-yenu.onrender.com \
  --frontend-url https://turnosmed-utn.netlify.app \
  --output-json docs/silicon-evidence-prod.json

# Windows PowerShell nativo
powershell -ExecutionPolicy Bypass -File .\scripts\collect-prod-evidence.ps1
```

### Resumen de Verificación en Vivo (`2026-12-10T00:27:54Z`)

| Verificación | Endpoint / Recurso | HTTP | Latencia Servidor (`ms`) | Request ID | Resultado |
| :--- | :--- | :---: | :---: | :--- | :--- |
| Salud Integral + DB + S3 | `GET /api/health` | `200` | `1097.86` | `4d0d8667-6c8d-4d9d-814e-3002ef4f71a3` | `status: "ok"`, PostgreSQL `ok` (`548.23 ms`), S3 buckets `attachments` & `backups` `ok` (`547.45 ms`) |
| Documentación OpenAPI | `GET /docs` | `200` | `0.16` | `99ed430b-4841-4a9b-99db-02222e870175` | Swagger UI `"TurnosMed API"` activo |
| Frontend SPA en Vivo | `GET /` (Netlify) | `200` | — | — | SPA React 18 / Vite activa (`id="root"`) |
| Autenticación Admin | `POST /api/v1/auth/login` | `200` | `3214.37` | `943d5a07-bd51-4d57-ac43-40a995298ce3` | `status: "AUTHENTICATED"` |
| Segregación `CA-03` | `GET /api/v1/patients` (como `ADMIN`) | `403` | `576.90` | `1cbdfab1-106c-4f84-9a74-7164f3cbd3ee` | Bloqueado con `403 Forbidden` (CA-03) |
| WhatsApp Pre-ID (`RF-03`) | `POST /api/v1/whatsapp/simulator/message` | `200` | `1717.85` | `8c572fb3-68ae-4f17-9125-90310ca3737a` | Paciente identificado por DNI (`Roberto Díaz`) |
| Guardarraíl Clínico (`RN-04`) | `POST /api/v1/whatsapp/simulator/message` | `200` | `1515.77` | `85952b48-085a-4bf7-bc98-aa31996cf8e0` | `guardrail_triggered: true`, `handoff_triggered: true`, `0 tokens` |
| Fallback Automático LLM | `POST /api/v1/whatsapp/simulator/message` (`LLM`) | `200` | `768.59` *(LLM)* | `2817e0fb-d4e2-40fa-ad02-d949f01fc1d8` | `fallback_triggered: true`, degradación controlada a Menú de Reglas |
| Métricas Técnicas Públicas | `GET /api/metrics` | `200` | `0.72` | `bb90d24a-08b8-4af9-b0b3-1b604b497124` | `394` reqs (`390` 2xx), `p95 = 1710.15 ms`, `0` PII expuesta |
| Telemetría Admin | `GET /api/v1/admin/telemetry?limit=15` | `200` | `1388.39` | `749bebd4-395c-482d-a9a5-bbc6b1e20499` | Payloads sanitizados + eventos HTTP/LLM |

---

## 2. Capturas Obligatorias del Frontend en Producción (3 Capturas Reales)

1. **Captura 1 — Login / Pantalla Principal (`https://turnosmed-utn.netlify.app/login`):**
   - *Archivo:* [`docs/evidencias/01_login_principal_prod.png`](./evidencias/01_login_principal_prod.png)
   - *Contenido verificado:* Acceso institucional, enlaces a Portal Público Web (`/reservar`) y Simulador WhatsApp Híbrido (`/whatsapp-sim`), y accesos rápidos de auditoría para los 4 roles segregados.
2. **Captura 2 — Flujo Central de Reserva con Contador `TTL 05:00` (`https://turnosmed-utn.netlify.app/reservar`):**
   - *Archivo:* [`docs/evidencias/02_flujo_central_reserva_prod.png`](./evidencias/02_flujo_central_reserva_prod.png)
   - *Contenido verificado:* Paso 4 de reserva pública con bloqueo atómico activo (`Horario pre-reservado para 10/12/2026, 14:00 con Dra. Valeria Paz`), contador regresivo en vivo `TTL 04:53` (`RN-02`) y botón explícito `Omitir y Confirmar Turno` (`RN-05`).
3. **Captura 3 — Salida Procesada por el Orquestador / Guardarraíl `RN-04` (`https://turnosmed-utn.netlify.app/whatsapp-sim`):**
   - *Archivo:* [`docs/evidencias/03_salida_ia_whatsapp_prod.png`](./evidencias/03_salida_ia_whatsapp_prod.png)
   - *Contenido verificado:* Pre-identificación por DNI (`22104551` → `Roberto Díaz`) seguida de mensaje clínico (`"Tengo fiebre y dolor en el pecho"`), disparando el bloqueo `Guardarraíl RN-04 Activado` y derivación automática `Sesión: HANDOFF_RECEPCION`.

---

## 3. Trazas Reales de Producción (`HTTP 200`, `ms`, `tokens`)

Archivos JSON completos versionados en el repositorio:
- [`docs/silicon-evidence-prod.json`](./silicon-evidence-prod.json)
- [`docs/evidencias/prod-llm-silicon-evidence.json`](./evidencias/prod-llm-silicon-evidence.json)
- [`docs/evidencias/ollama-local-evidence.json`](./evidencias/ollama-local-evidence.json)

### Extracto Real de `/api/health` y `/api/metrics` en Producción (Render)

```json
{
  "service": "TurnosMed",
  "version": "0.1.0",
  "environment": "production",
  "status": "ok",
  "demo_mode": true,
  "llm_provider": "groq",
  "llm_model": "llama-3.3-70b-versatile",
  "dependencies": {
    "postgresql": { "status": "ok", "latency_ms": 548.23 },
    "object_storage": {
      "status": "ok",
      "latency_ms": 547.45,
      "buckets": { "attachments": "ok", "backups": "ok" }
    }
  }
}
```

### Extracto Real de Telemetría LLM (Guardarraíl `RN-04` + Fallback Automático)

```json
{
  "llm_rn04_guardrail_turn": {
    "modo_actual": "HANDOFF_RECEPCION",
    "guardrail_triggered": true,
    "handoff_triggered": true,
    "llm_usage": {
      "provider": "groq",
      "model": "llama-3.3-70b-versatile",
      "http_status": 200,
      "status": "blocked_rn04",
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "total_tokens": 0,
      "latency_ms": 0.0,
      "guardrail_triggered": true,
      "fallback_triggered": false
    }
  },
  "llm_scheduling_fallback_turn": {
    "modo_actual": "BOT_REGLAS",
    "fallback_triggered": true,
    "llm_usage": {
      "provider": "groq",
      "model": "llama-3.3-70b-versatile",
      "http_status": 503,
      "status": "fallback_rules",
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "total_tokens": 0,
      "latency_ms": 768.59,
      "fallback_triggered": true
    }
  }
}
```
