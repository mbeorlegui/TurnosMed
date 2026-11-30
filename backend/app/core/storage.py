import time
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings, get_settings


def create_s3_client(settings: Settings | None = None, *, public: bool = False) -> Any:
    """Create a boto3 S3 client compatible with both MinIO (local) and Supabase Storage S3."""
    cfg = settings or get_settings()
    endpoint = cfg.s3_public_endpoint_url if public else cfg.s3_endpoint_url
    addressing_style = "path" if cfg.s3_force_path_style else "virtual"

    return boto3.client(
        "s3",
        endpoint_url=endpoint or None,
        region_name=cfg.s3_region,
        aws_access_key_id=cfg.s3_access_key_id,
        aws_secret_access_key=cfg.s3_secret_access_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": addressing_style},
            connect_timeout=2,
            read_timeout=3,
            retries={"max_attempts": 1},
        ),
    )


def ensure_private_buckets(
    settings: Settings | None = None,
    *,
    max_attempts: int = 8,
    retry_delay_seconds: float = 1.0,
) -> dict[str, str]:
    """Ensure private S3/MinIO buckets exist (with startup retry for cold containers)."""
    cfg = settings or get_settings()
    attempts = max(1, max_attempts)
    last_error = "UnknownError"

    for attempt in range(1, attempts + 1):
        results: dict[str, str] = {}
        try:
            client = create_s3_client(cfg, public=False)
            for bucket_name in (cfg.s3_bucket_attachments, cfg.s3_bucket_backups):
                try:
                    client.head_bucket(Bucket=bucket_name)
                    results[bucket_name] = "exists"
                except ClientError:
                    client.create_bucket(Bucket=bucket_name)
                    results[bucket_name] = "created"
            return results
        except (BotoCoreError, Exception) as exc:
            last_error = type(exc).__name__
            if attempt < attempts and retry_delay_seconds > 0:
                time.sleep(retry_delay_seconds)

    return {"_error": last_error}


def check_storage_health(settings: Settings | None = None) -> dict[str, Any]:
    """Check availability of private S3/MinIO buckets for attachments and encrypted backups."""
    cfg = settings or get_settings()
    started = time.perf_counter()
    buckets_status: dict[str, str] = {}

    try:
        client = create_s3_client(cfg, public=False)
        for label, bucket_name in (
            ("attachments", cfg.s3_bucket_attachments),
            ("backups", cfg.s3_bucket_backups),
        ):
            try:
                client.head_bucket(Bucket=bucket_name)
                buckets_status[label] = "ok"
            except ClientError:
                buckets_status[label] = "missing_or_denied"

        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        overall = "ok" if all(v == "ok" for v in buckets_status.values()) else "degraded"
        return {
            "status": overall,
            "latency_ms": latency_ms,
            "buckets": buckets_status,
        }
    except (BotoCoreError, Exception) as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "status": "unavailable",
            "latency_ms": latency_ms,
            "buckets": buckets_status,
            "error": type(exc).__name__,
        }
