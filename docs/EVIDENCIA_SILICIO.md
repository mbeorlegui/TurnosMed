# TurnosMed — Evidencia Empírica de Silicio (Sección 3 · Fase 9)

> **Nota de estado:** Este documento registra las verificaciones ejecutadas en el entorno local (`Docker Compose`: PostgreSQL 16 + MinIO + FastAPI + Vite) y deja preparada la recolección para el entorno de **producción** (Render + Vercel + Supabase) una vez desplegado.

---

## 1. Verificación Técnica en Vivo (Ejecución Real Local)

Comando de auditoría ejecutado:
```bash
python scripts/verify-silicon-evidence.py \
  --backend-url http://localhost:8000 \
  --frontend-url http://localhost:5173
```

*(Completar debajo con el resumen de ejecución local y, tras desplegar en Render + Vercel, reemplazar/agregar la salida contra las URLs públicas de producción.)*

---

## 2. Capturas Obligatorias del Frontend en Producción (Mínimo 3)

1. **Captura 1 — Login / Pantalla Principal (y 2FA Diario / Portal Público):**
   - *Archivo:* `docs/evidencias/01_login_principal_prod.png` *(pendiente tras deploy en producción)*
2. **Captura 2 — Flujo Central (Reserva con `TTL 05:00` o Visor Médico HCE con Banner de Alergias):**
   - *Archivo:* `docs/evidencias/02_flujo_central_hce_o_reserva_prod.png` *(pendiente tras deploy en producción)*
3. **Captura 3 — Salida Procesada por la IA (Simulador WhatsApp / Guardarraíl `RN-04` + Telemetría):**
   - *Archivo:* `docs/evidencias/03_salida_ia_whatsapp_prod.png` *(pendiente tras deploy en producción)*

---

## 3. Trazas Reales de Terminal / Logs JSON (`HTTP 200`, `ms`, `tokens`)

Pegar debajo las líneas JSON reales emitidas por `turnosmed.http` / `turnosmed.llm` (o el resultado de `docs/silicon-evidence-prod.json`) obtenidas en producción mostrando:
- `http.status_code`: `200`
- `http.latency_ms`: tiempo de respuesta real en milisegundos
- `payload`: sanitizado (`[REDACTED]` en DNI/PII/claves — Ley 25.326)
- `ai_usage`: `provider`, `model`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `latency_ms`
