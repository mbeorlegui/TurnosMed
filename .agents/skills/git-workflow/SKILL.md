---
name: git-workflow
description: >-
  Enforces Git best practices and branch hygiene for TurnosMed, including
  blocking direct commits/pushes to main, branch naming, Conventional Commits,
  pre-commit secret checks (OWASP API3), and safe merge/PR workflows. Use this
  skill whenever creating branches, staging, committing, pushing, merging,
  rebasing, or opening pull requests.
---

# Git Workflow & Best Practices (TurnosMed)

Follow this runbook for every Git operation in this repository.

## Non-Negotiable Rules

1. **Never commit or push directly to `main`**
   - Always check the active branch before staging or committing:
     ```powershell
     git branch --show-current
     ```
   - If on `main`, stop and create/switch to a working branch first (`git checkout -b <branch>`).
   - Changes reach `main` only through a Pull Request or a verified phase-completion merge.

2. **Branch Naming**
   - Phase branches (per `ROADMAP.md` / `AGENTS.md`): `feature/fase-1`, `feature/fase-2`, etc.
   - Task-specific branches:
     - `feature/<short-topic>` — new functionality
     - `fix/<short-topic>` — bug fix
     - `chore/<short-topic>` — tooling, config, skills, dependencies
     - `docs/<short-topic>` — documentation only
   - Keep branch names lowercase, short, and hyphenated.

3. **Atomic, Progressive Commits (Conventional Commits)**
   - Make small, logical, verifiable commits as work progresses (never bundle an entire phase into one giant commit).
   - Format: `<type>(<scope>): <imperative summary>`
     - Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `security`
     - Scopes (optional, aligned with modular domains): `security_admin`, `scheduling_whatsapp`, `clinical_hce`, `frontend`, `infra`, `skills`
     - Example: `feat(security_admin): enforce 403 RBAC guard for ADMIN role`
   - Keep the subject line under 72 characters.

4. **Pre-Commit Security & Hygiene Check (`OWASP API3`)**
   - Never run `git add -A` or `git add .` blindly without inspecting `git status`.
   - Never commit secrets or sensitive files: `.env`, API keys (`GROQ_API_KEY`, `APP_MASTER_KEY`, Supabase/MinIO keys), private keys, `.tmbak` backups, or real clinical/patient data.
   - Never commit build artifacts, caches, or archives (`node_modules/`, `__pycache__/`, `.venv/`, `dist/`, `*.zip`, `*.rar`).

5. **No Destructive History Commands Without Explicit Approval**
   - Never run `git push --force` (or `--force-with-lease`) on `main`.
   - Never run `git reset --hard`, `git clean -fd`, `git checkout -- .`, or delete remote branches unless the user explicitly asks for it.

## Standard Commit & Push Procedure

1. **Verify branch:**
   ```powershell
   git branch --show-current
   ```
   Confirm it is **not** `main`.
2. **Inspect working tree:**
   ```powershell
   git status --short
   git diff --stat
   ```
3. **Verify no secrets or unintended files** are included (check staged diff for tokens, keys, `.env`, or passwords).
4. **Stage explicitly and confirm:**
   ```powershell
   git add <paths>
   git diff --staged --stat
   ```
5. **Commit with a Conventional Commit message:**
   ```powershell
   git commit -m "<type>(<scope>): <summary>"
   ```
6. **Push the working branch (never `main`):**
   ```powershell
   git push -u origin <branch-name>
   ```
7. **Verify clean state** (`git status --short`) and share the Pull Request URL when pushing a new branch.

## Merging a Completed Phase to `main`

- Verify all phase items in `ROADMAP.md` are checked `[x]` and tests pass.
- Open a Pull Request from `feature/fase-N` into `main` (preferred), or merge into `main` only after explicit user confirmation.
- Keep `main` always deployable.
