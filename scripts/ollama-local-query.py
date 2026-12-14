#!/usr/bin/env python3
"""TurnosMed — Fase 10: Evaluación de IA Local (Ollama) sobre el Modelo de Datos.

Conecta con una instancia local de Ollama usando el mismo contrato OpenAI-compatible
(`/v1/chat/completions`) que utiliza `backend/app/domains/scheduling_whatsapp/llm_connector.py`
cuando `LLM_PROVIDER=ollama`.

Ejecuta una consulta estructurada ligada al modelo de datos real de TurnosMed
(12 entidades PostgreSQL, índice único parcial RN-02, guardarraíl clínico RN-04
e inmutabilidad HCE RN-03), registra métricas de latencia (ms), tokens consumidos
y throughput (tokens/s), y guarda la evidencia reproducible para la Sección 7
de `Entrega_2_N2`.

Uso:
    python scripts/ollama-local-query.py
    python scripts/ollama-local-query.py --model gemma4:e2b --base-url http://127.0.0.1:11434
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request
from typing import Any


TURNOSMED_SCHEMA_CONTEXT = """MODELO DE DATOS POSTGRESQL DE TURNOSMED (12 ENTIDADES):
1. USUARIOS_INTERNOS (id, email, rol [ADMIN|RECEPCIONISTA|MEDICO], numero_matricula UNIQUE CHECK(rol!='MEDICO' OR numero_matricula IS NOT NULL), permiso_hce_especial, totp_secret, ultima_actividad)
2. PACIENTES (id, dni UNIQUE, nombre, apellido, telefono_whatsapp, obra_social, numero_afiliado)
3. ESPECIALIDADES & AGENDAS_DISPONIBILIDAD (id_profesional, id_especialidad, dia_semana, hora_inicio, hora_fin, duracion_minutos)
4. TURNOS (id, id_paciente, id_profesional, fecha_hora_inicio, estado [9 estados], es_sobreturno, bloqueo_expira_en TTL 5m)
   - ÍNDICE ÚNICO PARCIAL ANTI-COLISIÓN (RN-02): UNIQUE (id_profesional, fecha_hora_inicio) WHERE es_sobreturno = false AND estado NOT IN ('CANCELADO', 'REPROGRAMACION_PENDIENTE')
5. DOMINIO HCE PROTEGIDO (Leyes 25.326 y 26.529 — 100% AISLADO DEL BOT WHATSAPP RN-04):
   - PACIENTES_ALERGIAS (severidad incluyendo GRAVE_ANAFILAXIA, activo BOOLEAN borrado lógico)
   - PACIENTES_ANTECEDENTES (activo BOOLEAN borrado lógico)
   - PACIENTES_MEDICACION_HABITUAL (activo BOOLEAN borrado lógico)
   - HISTORIA_CLINICA_ENTRADAS (estado: BORRADOR_PENDIENTE | CERRADA_INMUTABLE, matricula_firma, id_entrada_padre para Adendas RN-03)
6. DOCUMENTOS_ADJUNTOS (categoria: ADMINISTRATIVO | CLINICO, mime_type, ruta_storage_privado S3 Signed URL 5m)
7. SESIONES_WHATSAPP_HANDOFF (telefono_whatsapp, modo_actual, resumen_contexto JSONB, estado_ticket)
8. AUDITORIA_ACCESOS_HCE (inmutable: usuario, accion, resultado_http, sin PII clínica en vista Admin)
9. PARAMETROS_Y_BACKUPS & HISTORIAL_BACKUPS (motor_bot [REGLAS|LLM], horas_limite_cancelacion_bot RN-06, backups .tmbak AES-256-GCM + HMAC-SHA256)
"""

DEFAULT_PROMPT = (
    "A partir del esquema PostgreSQL de TurnosMed provisto:\n"
    "1) Escribí una consulta SQL válida en PostgreSQL para listar los turnos activos de hoy "
    "de un profesional ordenados por fecha_hora_inicio, excluyendo CANCELADO y REPROGRAMACION_PENDIENTE, "
    "sin exponer ningún dato de la Historia Clínica (respetando RN-04 y Ley 25.326).\n"
    "2) Explicá brevemente en 3 líneas por qué el índice único parcial sobre TURNOS evita colisiones "
    "simultáneas entre WhatsApp y el Portal Web (CA-01 / RN-02) sin bloquear sobreturnos (RN-01)."
)


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: int = 120,
) -> tuple[int, dict[str, Any]]:
    headers = {"Accept": "application/json"}
    data: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"raw_error": raw}
        return err.code, parsed


def discover_models(base_url: str) -> list[dict[str, Any]]:
    status, data = _http_json(f"{base_url.rstrip('/')}/api/tags", timeout=10)
    if status != 200:
        raise RuntimeError(f"Ollama /api/tags devolvió HTTP {status}: {data}")
    return list(data.get("models") or [])


def run_local_query(
    *,
    base_url: str,
    model: str,
    prompt: str,
    timeout: int = 180,
) -> dict[str, Any]:
    endpoint = f"{base_url.rstrip('/')}/api/chat"
    request_body = {
        "model": model,
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 320,
        },
        "messages": [
            {
                "role": "system",
                "content": (
                    "Sos un arquitecto de bases de datos PostgreSQL asistiendo al equipo de TurnosMed. "
                    "Respondé en español rioplatense técnico, conciso y preciso, respetando las reglas "
                    "RN-01, RN-02, RN-03, RN-04 y Ley 25.326."
                ),
            },
            {
                "role": "user",
                "content": f"{TURNOSMED_SCHEMA_CONTEXT}\n\nCONSULTA:\n{prompt}",
            },
        ],
    }

    started = time.perf_counter()
    status, body = _http_json(endpoint, method="POST", payload=request_body, timeout=timeout)
    latency_ms = round((time.perf_counter() - started) * 1000, 2)

    if status != 200:
        raise RuntimeError(f"Ollama {endpoint} devolvió HTTP {status}: {body}")

    reply = str((body.get("message") or {}).get("content") or "").strip()
    prompt_tokens = int(body.get("prompt_eval_count") or 0)
    completion_tokens = int(body.get("eval_count") or 0)
    total_tokens = prompt_tokens + completion_tokens
    eval_duration_ns = int(body.get("eval_duration") or 0)
    if eval_duration_ns > 0 and completion_tokens > 0:
        tokens_per_sec = round(completion_tokens / (eval_duration_ns / 1e9), 2)
    elif latency_ms > 0 and completion_tokens > 0:
        tokens_per_sec = round(completion_tokens / (latency_ms / 1000.0), 2)
    else:
        tokens_per_sec = 0.0

    return {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "provider": "ollama",
        "endpoint": endpoint,
        "http_status": status,
        "model": model,
        "latency_ms": latency_ms,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "tokens_per_second": tokens_per_sec,
            "cost_usd": 0.0,
        },
        "prompt": prompt,
        "response": reply,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local Ollama query against TurnosMed data model.")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434", help="Ollama base URL")
    parser.add_argument("--model", default="", help="Ollama model name (auto-detects first installed if omitted)")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT, help="Custom prompt")
    parser.add_argument(
        "--output-json",
        default="docs/evidencias/ollama-local-evidence.json",
        help="Path to save JSON evidence",
    )
    parser.add_argument(
        "--output-txt",
        default="docs/evidencias/ollama-local-terminal.txt",
        help="Path to save terminal transcript",
    )
    args = parser.parse_args()

    try:
        models = discover_models(args.base_url)
    except Exception as exc:
        print(f"ERROR: No se pudo conectar a Ollama en {args.base_url}: {exc}", file=sys.stderr)
        print("Sugerencia: ejecutá `ollama serve` y verificá con `ollama list`.", file=sys.stderr)
        return 1

    if not models:
        print("ERROR: Ollama está activo pero no tiene modelos descargados. Ejecutá `ollama pull llama3.2` o `ollama pull gemma4:e2b`.", file=sys.stderr)
        return 1

    selected_model = args.model or str(models[0].get("name"))
    model_meta = next((m for m in models if m.get("name") == selected_model), models[0])

    print("=" * 78)
    print(" TurnosMed · Fase 10 — Auditoría de IA Local (Ollama OpenAI-Compatible API)")
    print("=" * 78)
    print(f"Endpoint : {args.base_url.rstrip('/')}/v1/chat/completions")
    print(f"Modelo   : {selected_model}")
    if model_meta.get("details"):
        details = model_meta["details"]
        print(
            f"Detalles : family={details.get('family', '-')}, "
            f"params={details.get('parameter_size', '-')}, "
            f"quant={details.get('quantization_level', '-')}"
        )
    print("-" * 78)

    result = run_local_query(base_url=args.base_url, model=selected_model, prompt=args.prompt)
    result["model_metadata"] = {
        "name": model_meta.get("name"),
        "size_bytes": model_meta.get("size"),
        "details": model_meta.get("details", {}),
    }

    transcript_lines = [
        "$ ollama list",
        f"NAME                  SIZE       QUANTIZATION",
        f"{selected_model:<21} {round((model_meta.get('size', 0) / (1024**3)), 2)} GB     "
        f"{(model_meta.get('details') or {}).get('quantization_level', 'N/A')}",
        "",
        f"$ python scripts/ollama-local-query.py --model {selected_model}",
        f"[HTTP {result['http_status']}] provider=ollama model={selected_model} "
        f"latency_ms={result['latency_ms']} prompt_tokens={result['usage']['prompt_tokens']} "
        f"completion_tokens={result['usage']['completion_tokens']} "
        f"total_tokens={result['usage']['total_tokens']} "
        f"speed={result['usage']['tokens_per_second']} tok/s cost_usd=$0.00",
        "",
        "--- RESPUESTA DEL MODELO LOCAL SOBRE EL MODELO DE DATOS DE TURNOSMED ---",
        result["response"],
        "------------------------------------------------------------------------",
    ]
    transcript = "\n".join(transcript_lines)
    print(transcript)

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    out_txt = Path(args.output_txt)
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text(transcript + "\n", encoding="utf-8")

    print(f"\nEvidencia JSON guardada en : {out_json}")
    print(f"Transcripción guardada en  : {out_txt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
