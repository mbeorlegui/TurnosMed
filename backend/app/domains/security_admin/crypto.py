"""Cryptographic primitives for `security_admin`: Argon2id, AES-256-GCM 2FA secrets, TOTP, JWT."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import os
import re
from threading import Lock
import time
from typing import Any
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import jwt
import pyotp

from app.core.config import get_settings

_password_hasher = PasswordHasher()
_ENC_PREFIX = "enc:v1:"
_TOTP_REPLAY_LOCK = Lock()
_USED_TOTP_CODES: dict[tuple[str, str], float] = {}
_TOTP_REPLAY_WINDOW_SECONDS = 120.0

# Argentina calendar timezone (UTC-3, no DST) for daily 2FA checks (00:00-23:59).
ARGENTINA_TZ = timezone(timedelta(hours=-3))


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def validate_password_strength(password: str) -> None:
    """Enforce baseline password complexity for staff credentials."""
    if len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("La contraseña debe incluir al menos una letra mayúscula.")
    if not re.search(r"[a-z]", password):
        raise ValueError("La contraseña debe incluir al menos una letra minúscula.")
    if not re.search(r"\d", password):
        raise ValueError("La contraseña debe incluir al menos un número.")


def _derive_secret_key() -> bytes:
    master = get_settings().app_master_key.encode("utf-8")
    return hashlib.sha256(b"turnosmed:secret_2fa:" + master).digest()


def encrypt_totp_secret(secret: str) -> str:
    """Encrypt TOTP secret at rest with AES-256-GCM derived from APP_MASTER_KEY."""
    aesgcm = AESGCM(_derive_secret_key())
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, secret.encode("utf-8"), None)
    return _ENC_PREFIX + base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_totp_secret(stored_value: str) -> str:
    """Decrypt AES-256-GCM stored TOTP secret (accepts raw base32 fallback for legacy seeds)."""
    if not stored_value.startswith(_ENC_PREFIX):
        return stored_value
    raw = base64.urlsafe_b64decode(stored_value[len(_ENC_PREFIX) :].encode("ascii"))
    nonce, ciphertext = raw[:12], raw[12:]
    aesgcm = AESGCM(_derive_secret_key())
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def verify_totp_code(secret_plain: str, code: str) -> bool:
    cleaned = code.strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret_plain).verify(cleaned, valid_window=1))


def verify_and_consume_totp_code(user_id: UUID, secret_plain: str, code: str) -> bool:
    """Verify TOTP code and block replay of the same 6-digit code within the validity window."""
    cleaned = code.strip().replace(" ", "")
    if not verify_totp_code(secret_plain, cleaned):
        return False
    now_mono = time.monotonic()
    key = (str(user_id), cleaned)
    with _TOTP_REPLAY_LOCK:
        expired = [k for k, ts in _USED_TOTP_CODES.items() if now_mono - ts > _TOTP_REPLAY_WINDOW_SECONDS]
        for k in expired:
            del _USED_TOTP_CODES[k]
        if key in _USED_TOTP_CODES:
            return False
        _USED_TOTP_CODES[key] = now_mono
    return True


def reset_totp_replay_cache() -> None:
    with _TOTP_REPLAY_LOCK:
        _USED_TOTP_CODES.clear()


def get_current_totp_code(secret_plain: str) -> str:
    return pyotp.TOTP(secret_plain).now()


def get_totp_provisioning_uri(secret_plain: str, email: str) -> str:
    return pyotp.TOTP(secret_plain).provisioning_uri(name=email, issuer_name="TurnosMed")


def create_jwt_token(
    *,
    user_id: UUID,
    rol: str,
    permiso_hce_especial: bool,
    token_type: str,
    expires_minutes: int,
    issued_at: datetime | None = None,
) -> str:
    settings = get_settings()
    now = issued_at or datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "rol": rol,
        "permiso_hce_especial": permiso_hce_especial,
        "typ": token_type,
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "iat_ts": now.timestamp(),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_jwt_token(token: str, *, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("typ") != expected_type:
        raise jwt.InvalidTokenError(f"Tipo de token inválido (se esperaba {expected_type}).")
    return payload
