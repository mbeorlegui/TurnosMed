"""Session-level pytest configuration for live PostgreSQL integration tests."""

import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.fixture(scope="session", autouse=True)
def _ensure_pg_migrations_at_head() -> None:
    """Ensure the PostgreSQL schema is upgraded to Alembic head when PG tests are enabled."""
    if os.getenv("CI_VERIFY_POSTGRES") != "true" and os.getenv("RUN_PG_TESTS") != "true":
        return

    backend_root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_root,
        check=True,
    )
