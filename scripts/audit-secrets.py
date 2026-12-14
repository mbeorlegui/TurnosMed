#!/usr/bin/env python3
"""TurnosMed — OWASP API3 Secret & Sensitive Artifact Audit.

Audits both currently tracked files (`git ls-files`) and the full Git commit
history (`git log --all -p`) for accidentally committed credentials, private
keys, `.env` files, encrypted `.tmbak` vaults, or compressed archives.

Usage:
    python scripts/audit-secrets.py
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

FORBIDDEN_FILE_RE = re.compile(
    r"(^|/)\.env(\..+)?$|\.(tmbak|pem|key|p12|pfx|zip|rar)$",
    re.IGNORECASE,
)
ALLOWED_ENV_TEMPLATE_RE = re.compile(r"(^|/)\.env\.(example|sample|template)$", re.IGNORECASE)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Groq API Key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("OpenAI / Anthropic Key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Supabase Personal/Service Token", re.compile(r"\bsbp_[A-Za-z0-9]{20,}\b|\bsb_secret_[A-Za-z0-9_-]{15,}\b")),
    ("Render API Key", re.compile(r"\brnd_[A-Za-z0-9]{20,}\b")),
    ("Netlify Auth Token", re.compile(r"\bnfp_[A-Za-z0-9]{20,}\b")),
    ("Meta WhatsApp Access Token", re.compile(r"\bEAA[A-Za-z0-9]{20,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    (
        "Long Hardcoded JWT/Bearer Token",
        re.compile(r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\b"),
    ),
)

# Files that legitimately reference regex rules or fake test tokens in unit tests
REGEX_SELF_EXCLUDES = {
    "scripts/audit-secrets.py",
    ".githooks/pre-commit",
    ".github/workflows/ci.yml",
}


def _git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return proc.stdout


def audit_tracked_files(repo_root: Path) -> list[str]:
    findings: list[str] = []
    tracked = [line.strip() for line in _git("ls-files").splitlines() if line.strip()]

    for rel in tracked:
        if FORBIDDEN_FILE_RE.search(rel) and not ALLOWED_ENV_TEMPLATE_RE.search(rel):
            findings.append(f"[FORBIDDEN FILE] Tracked sensitive/prohibited file: {rel}")
            continue

        if rel in REGEX_SELF_EXCLUDES:
            continue

        path = repo_root / rel
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:4096]:
            continue  # Skip binary assets (PDF, DOCX, images)

        text = raw.decode("utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(f"[TRACKED SECRET] {label} in {rel}:{line_no}")

    return findings


def audit_git_history() -> list[str]:
    findings: list[str] = []
    # Check if any forbidden files ever existed in git history
    hist_files = _git("log", "--all", "--pretty=format:", "--name-only").splitlines()
    seen_forbidden: set[str] = set()
    for rel in (f.strip() for f in hist_files if f.strip()):
        if FORBIDDEN_FILE_RE.search(rel) and not ALLOWED_ENV_TEMPLATE_RE.search(rel):
            if rel not in seen_forbidden:
                seen_forbidden.add(rel)
                findings.append(f"[HISTORY FORBIDDEN FILE] {rel} appeared in Git history")

    # Scan added lines across git history for real secret patterns
    current_commit = ""
    current_file = ""
    diff_out = _git("log", "--all", "-p", "--no-color", "-U0")
    for line in diff_out.splitlines():
        if line.startswith("commit "):
            current_commit = line.split()[1][:10]
        elif line.startswith("+++ b/"):
            current_file = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            if current_file in REGEX_SELF_EXCLUDES:
                continue
            added = line[1:]
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(added):
                    findings.append(
                        f"[HISTORY SECRET] {label} in commit {current_commit} ({current_file})"
                    )

    return findings


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    print("[OWASP API3] TurnosMed Secret & Artifact Audit")
    print(f"Repository root: {repo_root}")

    tracked_findings = audit_tracked_files(repo_root)
    history_findings = audit_git_history()
    all_findings = tracked_findings + history_findings

    if all_findings:
        print("\nAUDIT FAILED — Findings detected:")
        for item in all_findings:
            print(f"  - {item}")
        return 1

    tracked_count = len([x for x in _git("ls-files").splitlines() if x.strip()])
    commit_count = _git("rev-list", "--count", "--all").strip()
    print(f"  - Tracked files scanned: {tracked_count} (0 forbidden files, 0 secret hits)")
    print(f"  - Git commits scanned across all refs: {commit_count} (0 secret hits)")
    print("AUDIT PASSED (OWASP API3 compliant).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
