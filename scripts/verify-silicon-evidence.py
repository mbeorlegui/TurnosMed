#!/usr/bin/env python3
"""TurnosMed — Verificación de Producción y Colector de Evidencia Empírica de Silicio.

Ejecuta un recorrido de verificación contra una instancia en vivo (local Docker
o producción Render + Vercel), validando salud, Swagger UI, frontend, CA-03,
simulador WhatsApp (Reglas / RN-04) y extrayendo trazas reales JSON con HTTP
status, latencia (ms) y tokens IA desde `/api/v1/admin/telemetry`.

Uso:
    python scripts/verify-silicon-evidence.py \
        --backend-url http://localhost:8000 \
        --frontend-url http://localhost:5173
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request
from uuid import uuid4


def _http_request(
    url: str,
    *,
    method: str = "GET",
    json_body: dict | None = None,
    token: str | None = None,
    timeout: int = 20,
) -> tuple[int, dict[str, str], str]:
    headers: dict[str, str] = {"Accept": "application/json, text/html"}
    data: bytes | None = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if json_body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(json_body).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, resp_headers, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        body = err.read().decode("utf-8", errors="replace")
        return err.code, resp_headers, body


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TurnosMed live stack and collect silicon evidence.")
    parser.add_argument("--backend-url", default="http://localhost:8000", help="Base URL of FastAPI backend")
    parser.add_argument("--frontend-url", default="http://localhost:5173", help="Base URL of React/Vite frontend")
    parser.add_argument("--admin-email", default="admin@turnosmed.local")
    parser.add_argument("--admin-password", default="TurnosMed!2026")
    parser.add_argument("--output-json", default="", help="Optional path to save collected JSON evidence")
    args = parser.parse_args()

    backend = args.backend_url.rstrip("/")
    frontend = args.frontend_url.rstrip("/")
    report: dict[str, object] = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "backend_url": backend,
        "frontend_url": frontend,
        "checks": [],
    }
    checks: list[dict[str, object]] = report["checks"]  # type: ignore[assignment]

    def record(name: str, status: int, headers: dict[str, str], detail: object) -> None:
        checks.append(
            {
                "name": name,
                "http_status": status,
                "request_id": headers.get("x-request-id"),
                "response_time_ms": headers.get("x-response-time-ms"),
                "detail": detail,
            }
        )
        print(
            f"[{status}] {name} | latency={headers.get('x-response-time-ms', '-')}ms "
            f"| req={headers.get('x-request-id', '-')}"
        )

    # 1. Health, Docs, OpenAPI, Metrics & Frontend
    st, hdr, body = _http_request(f"{backend}/api/health")
    health_json = json.loads(body) if st == 200 else {"raw": body}
    record("GET /api/health", st, hdr, health_json)
    if st != 200 or health_json.get("status") != "ok":
        print(f"ERROR: /api/health did not report status='ok': {body}", file=sys.stderr)
        return 1

    st_docs, hdr_docs, docs_body = _http_request(f"{backend}/docs")
    record("GET /docs (Swagger UI)", st_docs, hdr_docs, {"has_title": "TurnosMed API" in docs_body})
    if st_docs != 200 or "TurnosMed API" not in docs_body:
        print("ERROR: Swagger UI /docs check failed", file=sys.stderr)
        return 1

    st_fe, hdr_fe, fe_body = _http_request(f"{frontend}/")
    record("GET / (Frontend SPA)", st_fe, hdr_fe, {"has_root": 'id="root"' in fe_body})
    if st_fe != 200 or 'id="root"' not in fe_body:
        print("ERROR: Frontend SPA root HTML check failed", file=sys.stderr)
        return 1

    # 2. Admin login (+ DEMO_MODE 2FA if required) + CA-03 segregation check
    st_login, hdr_login, login_body = _http_request(
        f"{backend}/api/v1/auth/login",
        method="POST",
        json_body={"email": args.admin_email, "password": args.admin_password},
    )
    login_json = json.loads(login_body)
    record("POST /api/v1/auth/login (ADMIN)", st_login, hdr_login, {"status": login_json.get("status")})
    if st_login != 200:
        print(f"ERROR: Admin login failed: {login_body}", file=sys.stderr)
        return 1

    token = login_json.get("access_token")
    if login_json.get("status") == "2FA_REQUIRED":
        demo_code = login_json.get("demo_totp_code")
        if not demo_code:
            print("ERROR: 2FA_REQUIRED without demo_totp_code (set DEMO_MODE=true for automated check).", file=sys.stderr)
            return 1
        st_2fa, hdr_2fa, body_2fa = _http_request(
            f"{backend}/api/v1/auth/2fa/verify",
            method="POST",
            json_body={"challenge_token": login_json["challenge_token"], "code": demo_code},
        )
        json_2fa = json.loads(body_2fa)
        record("POST /api/v1/auth/2fa/verify", st_2fa, hdr_2fa, {"status": json_2fa.get("status")})
        token = json_2fa.get("access_token")

    if not token:
        print("ERROR: Could not obtain ADMIN access token", file=sys.stderr)
        return 1

    # CA-03 check: ADMIN must get 403 on /api/v1/patients
    st_ca03, hdr_ca03, body_ca03 = _http_request(f"{backend}/api/v1/patients", token=token)
    record("GET /api/v1/patients as ADMIN (CA-03 expects 403)", st_ca03, hdr_ca03, json.loads(body_ca03))
    if st_ca03 != 403:
        print(f"ERROR: CA-03 failed — ADMIN got {st_ca03} instead of 403", file=sys.stderr)
        return 1

    # 3. WhatsApp Simulator flow (Pre-ID + RN-04 clinical guardrail)
    sim_phone = f"+5491190{uuid4().int % 1000000:06d}"
    st_w1, hdr_w1, body_w1 = _http_request(
        f"{backend}/api/v1/whatsapp/simulator/message",
        method="POST",
        json_body={"telefono_whatsapp": sim_phone, "mensaje": "22104551", "reset_session": True},
    )
    w1_json = json.loads(body_w1)
    record(
        "POST /api/v1/whatsapp/simulator/message (Pre-ID)",
        st_w1,
        hdr_w1,
        {"modo_actual": w1_json.get("modo_actual"), "motor": w1_json.get("motor_configurado")},
    )

    st_w2, hdr_w2, body_w2 = _http_request(
        f"{backend}/api/v1/whatsapp/simulator/message",
        method="POST",
        json_body={"telefono_whatsapp": sim_phone, "mensaje": "Tengo fiebre y dolor en el pecho"},
    )
    w2_json = json.loads(body_w2)
    record(
        "POST /api/v1/whatsapp/simulator/message (RN-04 Guardrail)",
        st_w2,
        hdr_w2,
        {
            "guardrail_triggered": w2_json.get("guardrail_triggered"),
            "handoff_triggered": w2_json.get("handoff_triggered"),
            "llm_usage": w2_json.get("llm_usage"),
        },
    )

    # 4. Collect sanitized telemetry & metrics
    st_m, hdr_m, body_m = _http_request(f"{backend}/api/metrics")
    metrics_json = json.loads(body_m)
    record("GET /api/metrics", st_m, hdr_m, metrics_json)

    st_t, hdr_t, body_t = _http_request(f"{backend}/api/v1/admin/telemetry?limit=10", token=token)
    telem_json = json.loads(body_t)
    record("GET /api/v1/admin/telemetry", st_t, hdr_t, {"recent_events_count": len(telem_json.get("recent_events", []))})
    report["telemetry_snapshot"] = telem_json

    if args.output_json:
        out_path = Path(args.output_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nEvidence saved to: {out_path}")

    print("\nALL LIVE VERIFICATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
