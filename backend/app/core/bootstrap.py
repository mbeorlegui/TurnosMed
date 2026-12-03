"""Idempotent production/staging startup bootstrapper.

Runs safely after `alembic upgrade head` in Render (`startCommand`) or Docker:
1. Seeds initial roles/specialties/patients ONLY if the database has zero internal users
   (or when `DEMO_MODE=true`, since `seed_database` is idempotent).
2. Attempts private S3 bucket initialization when allowed by the storage provider.

Usage:
    python -m app.core.bootstrap
"""

import logging

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging
from app.core.seed import seed_database
from app.core.storage import ensure_private_buckets
from app.domains.security_admin.models import UsuarioInterno


def run_bootstrap() -> dict[str, object]:
    configure_logging()
    logger = logging.getLogger("turnosmed.bootstrap")
    settings = get_settings()
    settings.validate_production_secrets()

    summary: dict[str, object] = {"seeded": False}
    with SessionLocal() as db:
        user_count = db.scalar(select(func.count()).select_from(UsuarioInterno)) or 0
        if user_count == 0 or settings.demo_mode:
            seed_result = seed_database(db)
            summary["seeded"] = True
            summary["seed_summary"] = seed_result

    bucket_status = ensure_private_buckets(settings, max_attempts=2, retry_delay_seconds=0.5)
    summary["buckets"] = bucket_status

    logger.info(
        "TurnosMed bootstrap finished",
        extra={"event": "app.bootstrap", "context": summary},
    )
    return summary


if __name__ == "__main__":
    run_bootstrap()
