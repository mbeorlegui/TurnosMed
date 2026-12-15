#!/usr/bin/env python3
"""TurnosMed — Fase 10: Verificador Final Pre-Entrega (Entrega_2_N2).

Valida automáticamente los requisitos críticos de la consigna UTN FRBA:
1. Enlaces públicos activos en producción (Frontend Netlify, Backend Render, Swagger UI, Metrics).
2. Historial progresivo de commits en Git (prohibido un único commit final).
3. Ausencia de archivos comprimidos (.zip, .rar, .7z) en el repositorio.
4. Auditoría OWASP API3 (sin secretos reales ni archivos .env/.tmbak trackeados).
5. Presencia de los entregables obligatorios de Fase 10 (Documento Final, Evidencias de Silicio e IA Local).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import urllib.error
import urllib.request


REQUIRED_DELIVERABLES = [
    "README.md",
    "Design.md",
    "ROADMAP.md",
    "docs/STACK_TECNOLOGICO.md",
    "docs/EVIDENCIA_SILICIO.md",
    "docs/PRUEBA_USUARIO_REAL.md",
    "docs/ENTREGA_2_FINAL.md",
    "docs/Entrega_2_N2_TurnosMed.docx",
    "scripts/ollama-local-query.py",
    "scripts/verify-silicon-evidence.py",
]


def _check_url(url: str, timeout: int = 20) -> tuple[bool, int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "TurnosMed-Entrega2-Verifier/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200, resp.status, "OK"
    except urllib.error.HTTPError as err:
        return False, err.code, str(err)
    except Exception as exc:
        return False, 0, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TurnosMed final submission readiness (Entrega 2 N2).")
    parser.add_argument("--backend-url", default="https://turnosmed-backend-yenu.onrender.com")
    parser.add_argument("--frontend-url", default="https://turnosmed-utn.netlify.app")
    parser.add_argument("--skip-network", action="store_true", help="Skip live HTTP checks (offline CI mode)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    failures: list[str] = []

    print("=== TurnosMed · Verificación Final Pre-Entrega (Fase 10) ===\n")

    # 1. Progressive Git history
    commit_count_out = subprocess.check_output(
        ["git", "rev-list", "--count", "HEAD"], cwd=repo_root, text=True
    ).strip()
    commit_count = int(commit_count_out)
    print(f"[{'OK' if commit_count >= 10 else 'FAIL'}] Historial progresivo de commits: {commit_count} commits")
    if commit_count < 10:
        failures.append(f"Se esperan >= 10 commits progresivos, encontrados: {commit_count}")

    # 2. No .zip / .rar / .7z tracked
    tracked_files = subprocess.check_output(["git", "ls-files"], cwd=repo_root, text=True).splitlines()
    archives = [f for f in tracked_files if f.lower().endswith((".zip", ".rar", ".7z"))]
    print(f"[{'OK' if not archives else 'FAIL'}] Cero archivos .zip/.rar/.7z en el repo (encontrados: {len(archives)})")
    if archives:
        failures.append(f"Archivos comprimidos prohibidos en repo: {archives}")

    # 3. Required deliverables
    missing = [rel for rel in REQUIRED_DELIVERABLES if not (repo_root / rel).exists()]
    print(f"[{'OK' if not missing else 'FAIL'}] Entregables obligatorios de documentación ({len(REQUIRED_DELIVERABLES) - len(missing)}/{len(REQUIRED_DELIVERABLES)})")
    if missing:
        failures.append(f"Entregables faltantes: {missing}")

    # 4. OWASP API3 secret audit
    audit_script = repo_root / "scripts" / "audit-secrets.py"
    if audit_script.exists():
        audit_proc = subprocess.run([sys.executable, str(audit_script)], cwd=repo_root, capture_output=True, text=True)
        print(f"[{'OK' if audit_proc.returncode == 0 else 'FAIL'}] Auditoría de secretos OWASP API3")
        if audit_proc.returncode != 0:
            failures.append(f"audit-secrets.py falló:\n{audit_proc.stdout}\n{audit_proc.stderr}")

    # 5. Live production URLs
    if not args.skip_network:
        urls = [
            ("Frontend en Vivo (Netlify)", f"{args.frontend_url.rstrip('/')}/"),
            ("Backend Health (Render)", f"{args.backend_url.rstrip('/')}/api/health"),
            ("Swagger UI (OpenAPI)", f"{args.backend_url.rstrip('/')}/docs"),
            ("Métricas Técnicas", f"{args.backend_url.rstrip('/')}/api/metrics"),
        ]
        for label, url in urls:
            ok, status, msg = _check_url(url)
            print(f"[{'OK' if ok else 'FAIL'}] {label}: {url} -> HTTP {status} ({msg})")
            if not ok:
                failures.append(f"URL no disponible: {url} (HTTP {status}: {msg})")

    print()
    if failures:
        print("VERIFICACIÓN FALLIDA:")
        for item in failures:
            print(f"  - {item}")
        return 1

    print("VERIFICACIÓN FINAL APROBADA: TurnosMed listo para Entrega 2 (Nivel 2).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
