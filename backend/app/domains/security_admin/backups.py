"""Encrypted Hybrid Backups (.tmbak) & Dual Restore Engine (Phase 7 — RF-08, H-02, H-04, RN-03).

Cryptographic format (`TMBAK` v1):
  - Data payload (JSON snapshot of all 15 tables + private S3 attachment binaries) compressed with zlib
    and encrypted with AES-256-GCM using a fresh 256-bit random DEK.
  - Dual KDF key-wrapping of the DEK (PBKDF2-HMAC-SHA256, 200k iterations + AES-256-GCM):
      1. App wrap:      KDF(backup_password + ":" + APP_MASTER_KEY) -> same-instance Mode 2 / Mode 1.
      2. Recovery wrap: KDF(backup_password + ":" + recovery_key)   -> Disaster Recovery on new server (H-02).
  - Whole-package integrity tag: HMAC-SHA256(SHA256("tmbak:hmac:" + DEK), MAGIC + len + header + ciphertext).
  - Unreadable outside TurnosMed; ADMIN never receives plaintext dumps or patient/clinical records (CA-03).
"""

import base64
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
from typing import Any
from uuid import UUID, uuid4
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from fastapi import HTTPException, status
from sqlalchemy import Date, DateTime, Table, Time, desc, insert, select, text, update
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base
from app.core.storage import (
    delete_private_object,
    download_private_object,
    object_exists,
    upload_private_object,
)

# Ensure all domain tables are registered in Base.metadata before inspecting tables.
from app.domains.clinical_hce import models as _clinical_models  # noqa: F401
from app.domains.scheduling_whatsapp import models as _scheduling_models  # noqa: F401
from app.domains.security_admin.crypto import ARGENTINA_TZ, decrypt_totp_secret, encrypt_totp_secret
from app.domains.security_admin.models import HistorialBackup, UsuarioInterno
from app.domains.security_admin.schemas import (
    BackupExecutionResponse,
    BackupHistoryItemResponse,
    Mode1RestoreResponse,
    Mode2ApplyResponse,
    Mode2PreviewResponse,
    Mode2TableDiffResponse,
    RecoveryKeyInitResponse,
    RecoveryKeyStatusResponse,
    ScheduledBackupRunResponse,
)
from app.domains.security_admin.service import get_or_create_parameters, record_audit_event

TMBAK_MAGIC = b"TMBAK\x00\x01\x00"
KDF_ITERATIONS = 200_000
MAX_DECOMPRESSED_BACKUP_BYTES = 256 * 1024 * 1024  # 256 MB cap against zip-bomb DoS (OWASP API4)
_SAFE_ATTACHMENT_KEY_RE = re.compile(r"^patients/[A-Za-z0-9_-]+/(admin|clinical)/[A-Za-z0-9._-]+$")


def _is_safe_attachment_key(key: str) -> bool:
    return bool(key) and ".." not in key and bool(_SAFE_ATTACHMENT_KEY_RE.fullmatch(key))


def _verify_and_decode_attachment(key: str, att: dict[str, Any]) -> bytes | None:
    """Validate S3 attachment key prefix and SHA-256 integrity before restoring to private storage."""
    if not _is_safe_attachment_key(key):
        return None
    raw_obj = base64.b64decode(att["data_b64"])
    expected_sha = att.get("sha256")
    if expected_sha and not hmac.compare_digest(hashlib.sha256(raw_obj).hexdigest(), str(expected_sha)):
        return None
    return raw_obj

# Topological FK order for deterministic full restore and differential reconciliation.
# Tuple: (table_name, pk_col, timestamp_col, immutable_append_only)
BACKUP_TABLE_SPECS: tuple[tuple[str, str, str | None, bool], ...] = (
    ("parametros_y_backups", "id_parametro", "updated_at", False),
    ("usuarios_internos", "id_usuario", "updated_at", False),
    ("usuarios_password_historial", "id_historial", "fecha_registro", True),
    ("especialidades", "id_especialidad", None, False),
    ("agendas_disponibilidad", "id_agenda", "updated_at", False),
    ("agenda_excepciones_dia", "id_excepcion", "updated_at", False),
    ("bloqueos_agenda", "id_bloqueo", "created_at", False),
    ("pacientes", "id_paciente", "updated_at", False),
    ("turnos", "id_turno", "updated_at", False),
    ("sesiones_whatsapp_handoff", "id_sesion", "updated_at", False),
    ("pacientes_alergias", "id_alergia", "updated_at", False),
    ("pacientes_antecedentes", "id_antecedente", "updated_at", False),
    ("pacientes_medicacion_habitual", "id_medicacion", "updated_at", False),
    ("historia_clinica_entradas", "id_entrada", "updated_at", False),
    ("documentos_adjuntos", "id_documento", "updated_at", False),
    ("auditoria_accesos_hce", "id_auditoria", "fecha_hora", True),
)

_CLINICAL_TRIGGERS: tuple[tuple[str, str], ...] = (
    ("historia_clinica_entradas", "trg_hce_inmutable_update_delete"),
    ("pacientes_alergias", "trg_pacientes_alergias_no_delete"),
    ("pacientes_antecedentes", "trg_pacientes_antecedentes_no_delete"),
    ("pacientes_medicacion_habitual", "trg_pacientes_medicacion_habitual_no_delete"),
)


@dataclass
class UnpackedBackup:
    backup_id: str
    created_at: str
    hmac_hex: str
    unwrapped_via: str
    tables: dict[str, list[dict[str, Any]]]
    attachments: dict[str, dict[str, Any]]
    totp_secrets_plain: dict[str, str]


def _derive_kek(secret_material: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=KDF_ITERATIONS,
    )
    return kdf.derive(secret_material.encode("utf-8"))


def _compute_package_hmac(dek: bytes, body_without_mac: bytes) -> bytes:
    hmac_key = hashlib.sha256(b"tmbak:hmac:v1:" + dek).digest()
    return hmac.new(hmac_key, body_without_mac, hashlib.sha256).digest()


def generate_recovery_key() -> str:
    """Generate a high-entropy physical Recovery Key (H-02) formatted for safe medical-director storage."""
    raw = secrets.token_hex(24).upper()  # 192 bits of entropy
    chunks = [raw[i : i + 8] for i in range(0, len(raw), 8)]
    return "TMREC-" + "-".join(chunks)


def recovery_key_fingerprint(recovery_key: str) -> str:
    return hashlib.sha256(recovery_key.strip().encode("utf-8")).hexdigest()[:32]


def get_recovery_key_status(db: Session) -> RecoveryKeyStatusResponse:
    params = get_or_create_parameters(db)
    return RecoveryKeyStatusResponse(
        initialized=bool(params.recovery_key_encrypted),
        fingerprint=params.recovery_key_fingerprint,
        emitted_at=params.recovery_key_emitted_at,
        auto_backup_password_configured=bool(params.backup_auto_password_encrypted),
    )


def initialize_recovery_key(
    db: Session, *, actor: UsuarioInterno, force_rotate: bool = False
) -> RecoveryKeyInitResponse:
    """Emit the physical Recovery Key (H-02) once for the medical director's vault."""
    params = get_or_create_parameters(db)
    if params.recovery_key_encrypted and not force_rotate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="H-02: La Clave Maestra de Recuperación ya fue emitida. Usá force_rotate=true solo si necesitás rotarla.",
        )

    plain_key = generate_recovery_key()
    now_utc = datetime.now(timezone.utc)
    params.recovery_key_encrypted = encrypt_totp_secret(plain_key)
    params.recovery_key_fingerprint = recovery_key_fingerprint(plain_key)
    params.recovery_key_emitted_at = now_utc
    db.add(params)
    record_audit_event(
        db,
        accion="ADMIN_EMITIR_RECOVERY_KEY",
        id_usuario=actor.id_usuario,
        metadata={"fingerprint": params.recovery_key_fingerprint, "rotated": force_rotate},
    )
    db.refresh(params)

    return RecoveryKeyInitResponse(
        recovery_key=plain_key,
        fingerprint=str(params.recovery_key_fingerprint),
        emitted_at=now_utc,
        warning=(
            "Guardá esta Clave Maestra de Recuperación (H-02) en resguardo físico seguro junto a la dirección médica. "
            "No volverá a mostrarse en texto claro y es obligatoria para Restauración Modo 1 en un servidor nuevo."
        ),
    )


def configure_scheduled_backup_password(
    db: Session, *, backup_password: str, actor: UsuarioInterno
) -> RecoveryKeyStatusResponse:
    if len(backup_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña de cifrado de backup debe tener al menos 8 caracteres.",
        )
    params = get_or_create_parameters(db)
    params.backup_auto_password_encrypted = encrypt_totp_secret(backup_password)
    db.add(params)
    record_audit_event(
        db,
        accion="ADMIN_CONFIGURAR_PWD_BACKUP_AUTO",
        id_usuario=actor.id_usuario,
        metadata={"configured": True},
    )
    db.refresh(params)
    return get_recovery_key_status(db)


def _ensure_recovery_key_plain(db: Session) -> str:
    params = get_or_create_parameters(db)
    if not params.recovery_key_encrypted:
        plain_key = generate_recovery_key()
        params.recovery_key_encrypted = encrypt_totp_secret(plain_key)
        params.recovery_key_fingerprint = recovery_key_fingerprint(plain_key)
        params.recovery_key_emitted_at = datetime.now(timezone.utc)
        db.add(params)
        db.commit()
        return plain_key
    return decrypt_totp_secret(params.recovery_key_encrypted)


def _serialize_value(val: Any) -> Any:
    if isinstance(val, UUID):
        return str(val)
    if isinstance(val, (datetime, date, time)):
        return val.isoformat()
    return val


def _deserialize_row(table: Table, raw: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for col in table.columns:
        if col.name not in raw:
            continue
        val = raw[col.name]
        if val is None:
            result[col.name] = None
            continue
        col_type = col.type
        if isinstance(col_type, PGUUID):
            result[col.name] = UUID(str(val))
        elif isinstance(col_type, DateTime):
            dt = datetime.fromisoformat(str(val))
            result[col.name] = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
        elif isinstance(col_type, Date):
            result[col.name] = date.fromisoformat(str(val))
        elif isinstance(col_type, Time):
            result[col.name] = time.fromisoformat(str(val))
        else:
            result[col.name] = val
    return result


def _parse_iso_dt(val: Any) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo is not None else val.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(str(val))
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def encrypt_tmbak_package(
    *,
    payload_dict: dict[str, Any],
    backup_password: str,
    app_master_key: str,
    recovery_key: str,
    backup_id: UUID,
) -> tuple[bytes, str]:
    """Encrypt snapshot into proprietary .tmbak binary with dual KDF AES-256-GCM wrapping + HMAC-SHA256."""
    dek = os.urandom(32)
    compressed = zlib.compress(json.dumps(payload_dict, ensure_ascii=False).encode("utf-8"), level=6)

    # Wrap A: backup_password + APP_MASTER_KEY
    salt_app = os.urandom(16)
    nonce_app = os.urandom(12)
    kek_app = _derive_kek(f"{backup_password}:{app_master_key}", salt_app)
    wrapped_dek_app = AESGCM(kek_app).encrypt(nonce_app, dek, b"tmbak:wrap:app")

    # Wrap B: backup_password + Recovery Key (H-02)
    salt_rec = os.urandom(16)
    nonce_rec = os.urandom(12)
    kek_rec = _derive_kek(f"{backup_password}:{recovery_key.strip()}", salt_rec)
    wrapped_dek_rec = AESGCM(kek_rec).encrypt(nonce_rec, dek, b"tmbak:wrap:rec")

    nonce_data = os.urandom(12)
    header = {
        "format": "TMBAK",
        "version": 1,
        "backup_id": str(backup_id),
        "created_at": payload_dict["created_at"],
        "kdf": "PBKDF2-HMAC-SHA256",
        "kdf_iterations": KDF_ITERATIONS,
        "cipher": "AES-256-GCM",
        "mac": "HMAC-SHA256",
        "salt_app": base64.b64encode(salt_app).decode("ascii"),
        "nonce_app": base64.b64encode(nonce_app).decode("ascii"),
        "wrapped_dek_app": base64.b64encode(wrapped_dek_app).decode("ascii"),
        "salt_rec": base64.b64encode(salt_rec).decode("ascii"),
        "nonce_rec": base64.b64encode(nonce_rec).decode("ascii"),
        "wrapped_dek_rec": base64.b64encode(wrapped_dek_rec).decode("ascii"),
        "nonce_data": base64.b64encode(nonce_data).decode("ascii"),
    }
    header_bytes = json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    aad = TMBAK_MAGIC + header_bytes
    ciphertext = AESGCM(dek).encrypt(nonce_data, compressed, aad)

    prefix = TMBAK_MAGIC + struct.pack(">I", len(header_bytes)) + header_bytes + ciphertext
    mac = _compute_package_hmac(dek, prefix)
    return prefix + mac, mac.hex()


def decrypt_tmbak_package(
    *,
    package_bytes: bytes,
    backup_password: str,
    app_master_key: str,
    recovery_key: str | None = None,
) -> UnpackedBackup:
    """Verify .tmbak magic, unwrap DEK (via Recovery Key or APP_MASTER_KEY), verify HMAC-SHA256, and decrypt AES-256-GCM."""
    if len(package_bytes) < len(TMBAK_MAGIC) + 4 + 32 or not package_bytes.startswith(TMBAK_MAGIC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Archivo inválido: no corresponde a un paquete cifrado TurnosMed (.tmbak).",
        )

    header_len = struct.unpack(">I", package_bytes[len(TMBAK_MAGIC) : len(TMBAK_MAGIC) + 4])[0]
    header_start = len(TMBAK_MAGIC) + 4
    header_end = header_start + header_len
    if header_end >= len(package_bytes) - 32:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cabecera .tmbak corrupta.")

    header_bytes = package_bytes[header_start:header_end]
    ciphertext = package_bytes[header_end:-32]
    provided_mac = package_bytes[-32:]
    body_without_mac = package_bytes[:-32]

    try:
        header = json.loads(header_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Metadatos .tmbak corruptos.") from exc

    dek: bytes | None = None
    unwrapped_via = ""

    # If Recovery Key is explicitly supplied, validate strictly against Wrap B (H-02)
    if recovery_key and recovery_key.strip():
        try:
            salt_rec = base64.b64decode(header["salt_rec"])
            nonce_rec = base64.b64decode(header["nonce_rec"])
            wrapped_rec = base64.b64decode(header["wrapped_dek_rec"])
            kek_rec = _derive_kek(f"{backup_password}:{recovery_key.strip()}", salt_rec)
            dek = AESGCM(kek_rec).decrypt(nonce_rec, wrapped_rec, b"tmbak:wrap:rec")
            unwrapped_via = "recovery_key"
        except (InvalidTag, KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo descifrar el backup: contraseña de backup o Recovery Key incorrecta (H-02).",
            ) from exc
    else:
        # Same-instance unwrap via APP_MASTER_KEY (Wrap A)
        try:
            salt_app = base64.b64decode(header["salt_app"])
            nonce_app = base64.b64decode(header["nonce_app"])
            wrapped_app = base64.b64decode(header["wrapped_dek_app"])
            kek_app = _derive_kek(f"{backup_password}:{app_master_key}", salt_app)
            dek = AESGCM(kek_app).decrypt(nonce_app, wrapped_app, b"tmbak:wrap:app")
            unwrapped_via = "app_master_key"
        except (InvalidTag, KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudo descifrar el backup: contraseña incorrecta o instancia distinta (ingresá la Recovery Key H-02).",
            ) from exc

    # Verify HMAC-SHA256 integrity across the full package before decrypting payload
    expected_mac = _compute_package_hmac(dek, body_without_mac)
    if not hmac.compare_digest(provided_mac, expected_mac):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Fallo de integridad HMAC-SHA256: el archivo .tmbak fue alterado o está corrupto.",
        )

    try:
        nonce_data = base64.b64decode(header["nonce_data"])
        aad = TMBAK_MAGIC + header_bytes
        compressed = AESGCM(dek).decrypt(nonce_data, ciphertext, aad)
        decompressor = zlib.decompressobj()
        decompressed = decompressor.decompress(compressed, MAX_DECOMPRESSED_BACKUP_BYTES)
        if decompressor.unconsumed_tail:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="El contenido descomprimido del backup supera el límite seguro permitido (protección anti zip-bomb).",
            )
        payload = json.loads(decompressed.decode("utf-8"))
    except HTTPException:
        raise
    except (InvalidTag, zlib.error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Fallo al descifrar o descomprimir el contenido AES-256-GCM del backup.",
        ) from exc

    return UnpackedBackup(
        backup_id=str(header.get("backup_id", "")),
        created_at=str(header.get("created_at", "")),
        hmac_hex=expected_mac.hex(),
        unwrapped_via=unwrapped_via,
        tables=payload.get("tables", {}),
        attachments=payload.get("attachments", {}),
        totp_secrets_plain=payload.get("totp_secrets_plain", {}),
    )


def _build_snapshot_payload(db: Session, *, include_s3_binaries: bool = True) -> tuple[dict[str, Any], dict[str, int]]:
    cfg = get_settings()
    tables_dump: dict[str, list[dict[str, Any]]] = {}
    counts: dict[str, int] = {}

    for table_name, _, _, _ in BACKUP_TABLE_SPECS:
        table = Base.metadata.tables[table_name]
        rows = db.execute(select(table)).mappings().all()
        serialized_rows = [{k: _serialize_value(v) for k, v in dict(r).items()} for r in rows]
        tables_dump[table_name] = serialized_rows
        counts[table_name] = len(serialized_rows)

    # Portable TOTP seeds inside the AES-256-GCM encrypted payload so Mode 1 DR on a new server
    # with a different APP_MASTER_KEY can re-encrypt every user's 2FA secret seamlessly (H-02).
    totp_secrets_plain: dict[str, str] = {}
    for user_row in tables_dump.get("usuarios_internos", []):
        enc_secret = user_row.get("secret_2fa")
        if enc_secret:
            try:
                totp_secrets_plain[str(user_row["id_usuario"])] = decrypt_totp_secret(str(enc_secret))
            except Exception:
                continue

    attachments_dump: dict[str, dict[str, Any]] = {}
    if include_s3_binaries:
        for doc_row in tables_dump.get("documentos_adjuntos", []):
            key = str(doc_row["ruta_storage_privado"])
            try:
                raw_bytes = download_private_object(bucket=cfg.s3_bucket_attachments, key=key, settings=cfg)
                attachments_dump[key] = {
                    "content_type": doc_row["mime_type"],
                    "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                    "data_b64": base64.b64encode(raw_bytes).decode("ascii"),
                }
            except Exception:
                # If a seeded metadata record has no physical object in S3, continue without failing snapshot
                continue

    payload = {
        "schema_version": "20261201_0002",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "tables": tables_dump,
        "attachments": attachments_dump,
        "totp_secrets_plain": totp_secrets_plain,
    }
    return payload, counts


def create_encrypted_backup(
    db: Session,
    *,
    backup_password: str,
    tipo: str,
    actor: UsuarioInterno | None,
) -> BackupExecutionResponse:
    """Create encrypted .tmbak snapshot, upload to private backup vault, and record in HISTORIAL_BACKUPS."""
    if len(backup_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña de cifrado de backup debe tener al menos 8 caracteres.",
        )

    cfg = get_settings()
    recovery_plain = _ensure_recovery_key_plain(db)
    backup_id = uuid4()
    now_utc = datetime.now(timezone.utc)
    vault_key = f"vault/{now_utc.strftime('%Y/%m')}/turnosmed_{backup_id}.tmbak"

    payload, counts = _build_snapshot_payload(db, include_s3_binaries=True)
    package_bytes, hmac_hex = encrypt_tmbak_package(
        payload_dict=payload,
        backup_password=backup_password,
        app_master_key=cfg.app_master_key,
        recovery_key=recovery_plain,
        backup_id=backup_id,
    )

    try:
        upload_private_object(
            bucket=cfg.s3_bucket_backups,
            key=vault_key,
            data=package_bytes,
            content_type="application/octet-stream",
            settings=cfg,
        )
    except Exception as exc:
        record = HistorialBackup(
            id_backup=backup_id,
            tipo=tipo,
            ruta_boveda=vault_key,
            hash_hmac=hmac_hex,
            tamano_bytes=len(package_bytes),
            estado="FALLIDO",
            ejecutado_por=actor.id_usuario if actor else None,
        )
        db.add(record)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo almacenar el paquete cifrado .tmbak en la bóveda S3/MinIO.",
        ) from exc

    record = HistorialBackup(
        id_backup=backup_id,
        tipo=tipo,
        ruta_boveda=vault_key,
        hash_hmac=hmac_hex,
        tamano_bytes=len(package_bytes),
        estado="COMPLETADO",
        ejecutado_por=actor.id_usuario if actor else None,
    )
    db.add(record)
    record_audit_event(
        db,
        accion=f"BACKUP_{tipo}",
        id_usuario=actor.id_usuario if actor else None,
        metadata={
            "id_backup": str(backup_id),
            "tamano_bytes": len(package_bytes),
            "total_registros": sum(counts.values()),
            "adjuntos_empaquetados": len(payload["attachments"]),
        },
        commit=False,
    )
    db.commit()
    db.refresh(record)

    return BackupExecutionResponse(
        id_backup=record.id_backup,
        fecha_hora=record.fecha_hora,
        tipo=record.tipo,  # type: ignore[arg-type]
        ruta_boveda=record.ruta_boveda,
        hash_hmac=record.hash_hmac,
        tamano_bytes=record.tamano_bytes,
        estado=record.estado,  # type: ignore[arg-type]
        conteos_por_tabla=counts,
        adjuntos_empaquetados=len(payload["attachments"]),
    )


def list_backup_history(db: Session, *, limit: int = 50) -> list[BackupHistoryItemResponse]:
    rows = db.scalars(
        select(HistorialBackup).order_by(desc(HistorialBackup.fecha_hora)).limit(max(1, min(limit, 200)))
    ).all()
    return [BackupHistoryItemResponse.model_validate(r) for r in rows]


def download_encrypted_backup_bytes(
    db: Session, *, backup_id: UUID, actor: UsuarioInterno | None = None
) -> tuple[bytes, str]:
    """Download encrypted .tmbak package (strictly ciphertext, never plaintext SQL/JSON) with audit trail."""
    rec = db.get(HistorialBackup, backup_id)
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup no encontrado en historial.")
    cfg = get_settings()
    try:
        data = download_private_object(bucket=cfg.s3_bucket_backups, key=rec.ruta_boveda, settings=cfg)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El paquete .tmbak no se encuentra disponible en la bóveda S3/MinIO.",
        ) from exc
    if actor is not None:
        record_audit_event(
            db,
            accion="ADMIN_DESCARGAR_BACKUP",
            id_usuario=actor.id_usuario,
            metadata={"id_backup": str(backup_id), "tamano_bytes": len(data)},
        )
    filename = rec.ruta_boveda.split("/")[-1]
    return data, filename


def apply_backup_retention(db: Session) -> int:
    """Purge automatic backups older than `backup_retencion_dias` from vault & history."""
    params = get_or_create_parameters(db)
    cutoff = datetime.now(timezone.utc) - timedelta(days=params.backup_retencion_dias)
    old_backups = list(
        db.scalars(
            select(HistorialBackup).where(
                HistorialBackup.tipo == "AUTOMATICO",
                HistorialBackup.fecha_hora < cutoff,
            )
        ).all()
    )
    cfg = get_settings()
    purged = 0
    for b in old_backups:
        try:
            delete_private_object(bucket=cfg.s3_bucket_backups, key=b.ruta_boveda, settings=cfg)
        except Exception:
            pass
        db.delete(b)
        purged += 1
    if purged:
        db.commit()
    return purged


def run_scheduled_backup(
    db: Session, *, actor: UsuarioInterno, force: bool = False
) -> ScheduledBackupRunResponse:
    """Execute scheduled automatic backup respecting active flag, frequency, and retention policy."""
    params = get_or_create_parameters(db)
    if not params.backup_auto_activo and not force:
        return ScheduledBackupRunResponse(
            executed=False,
            reason="Backup automático desactivado en parámetros.",
            purged_by_retention=0,
        )
    if not params.backup_auto_password_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configurá primero la contraseña para backups automáticos (/api/v1/admin/backups/schedule-password).",
        )

    now_ar = datetime.now(ARGENTINA_TZ)
    if not force:
        last_auto = db.scalar(
            select(HistorialBackup)
            .where(HistorialBackup.tipo == "AUTOMATICO", HistorialBackup.estado == "COMPLETADO")
            .order_by(desc(HistorialBackup.fecha_hora))
            .limit(1)
        )
        if last_auto is not None:
            min_gap = timedelta(days=7 if params.backup_frecuencia == "SEMANAL" else 1)
            if datetime.now(timezone.utc) - last_auto.fecha_hora < min_gap:
                return ScheduledBackupRunResponse(
                    executed=False,
                    reason=f"Aún no corresponde un nuevo backup ({params.backup_frecuencia}, hora {params.backup_hora_ejecucion}, último: {last_auto.fecha_hora.isoformat()}).",
                    purged_by_retention=0,
                )
        sched_h, sched_m = [int(p) for p in params.backup_hora_ejecucion.split(":")]
        if (now_ar.hour, now_ar.minute) < (sched_h, sched_m):
            return ScheduledBackupRunResponse(
                executed=False,
                reason=f"Aún no se alcanzó la hora programada ({params.backup_hora_ejecucion} hs AR).",
                purged_by_retention=0,
            )

    auto_pwd = decrypt_totp_secret(params.backup_auto_password_encrypted)
    backup_res = create_encrypted_backup(db, backup_password=auto_pwd, tipo="AUTOMATICO", actor=actor)
    purged = apply_backup_retention(db)
    return ScheduledBackupRunResponse(
        executed=True,
        reason="Backup automático cifrado completado correctamente.",
        backup=backup_res,
        purged_by_retention=purged,
    )


def _resolve_package_bytes(
    db: Session, *, backup_id: UUID | None, uploaded_bytes: bytes | None
) -> bytes:
    if uploaded_bytes:
        return uploaded_bytes
    if backup_id is not None:
        data, _ = download_encrypted_backup_bytes(db, backup_id=backup_id)
        return data
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Debés subir un archivo .tmbak o indicar un backup_id almacenado en la bóveda.",
    )


def _sort_rows_for_insert(table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if table_name == "historia_clinica_entradas":
        # Root evolutions first, then linked Addenda (self-FK `id_entrada_padre`)
        return sorted(rows, key=lambda r: (r.get("id_entrada_padre") is not None, str(r.get("fecha_hora_registro", ""))))
    return rows


# --- Modo 1: Restauración Completa desde Cero (Disaster Recovery / Servidor Nuevo — H-02) ---


def restore_mode1_from_scratch(
    db: Session,
    *,
    backup_password: str,
    recovery_key: str | None,
    backup_id: UUID | None,
    uploaded_bytes: bytes | None,
    actor: UsuarioInterno,
) -> Mode1RestoreResponse:
    """Disaster Recovery Mode 1: Reconstruct entire database + S3 attachments from encrypted .tmbak."""
    raw_bytes = _resolve_package_bytes(db, backup_id=backup_id, uploaded_bytes=uploaded_bytes)
    cfg = get_settings()
    unpacked = decrypt_tmbak_package(
        package_bytes=raw_bytes,
        backup_password=backup_password,
        app_master_key=cfg.app_master_key,
        recovery_key=recovery_key,
    )

    restored_counts: dict[str, int] = {}
    try:
        # Temporarily disable medico-legal triggers inside this atomic transaction only
        for tbl_name, trg_name in _CLINICAL_TRIGGERS:
            db.execute(text(f"ALTER TABLE {tbl_name} DISABLE TRIGGER {trg_name}"))

        # Clear tables in reverse FK topological order
        for table_name, _, _, _ in reversed(BACKUP_TABLE_SPECS):
            if table_name == "historia_clinica_entradas":
                # Break self-referencing ON DELETE RESTRICT addenda links before full clear
                db.execute(text("UPDATE historia_clinica_entradas SET id_entrada_padre = NULL"))
            db.execute(text(f"DELETE FROM {table_name}"))

        # Re-insert all records in forward FK order preserving UUIDs and timestamps
        for table_name, _, _, _ in BACKUP_TABLE_SPECS:
            table = Base.metadata.tables[table_name]
            raw_rows = _sort_rows_for_insert(table_name, unpacked.tables.get(table_name, []))
            deserialized = [_deserialize_row(table, r) for r in raw_rows]

            # If restored onto a new server via Recovery Key (H-02), re-encrypt secrets with new APP_MASTER_KEY
            if table_name == "parametros_y_backups" and unpacked.unwrapped_via == "recovery_key" and recovery_key:
                for row in deserialized:
                    row["recovery_key_encrypted"] = encrypt_totp_secret(recovery_key.strip())
                    row["recovery_key_fingerprint"] = recovery_key_fingerprint(recovery_key.strip())
                    row["backup_auto_password_encrypted"] = None

            if table_name == "usuarios_internos" and unpacked.unwrapped_via == "recovery_key":
                for row in deserialized:
                    plain_totp = unpacked.totp_secrets_plain.get(str(row["id_usuario"]))
                    if plain_totp:
                        row["secret_2fa"] = encrypt_totp_secret(plain_totp)

            if deserialized:
                db.execute(insert(table), deserialized)
            restored_counts[table_name] = len(deserialized)

        # Re-enable medico-legal triggers BEFORE commit
        for tbl_name, trg_name in _CLINICAL_TRIGGERS:
            db.execute(text(f"ALTER TABLE {tbl_name} ENABLE TRIGGER {trg_name}"))

        # Mark backup history if present and audit restoration
        if backup_id is not None:
            hist = db.get(HistorialBackup, backup_id)
            if hist is not None:
                hist.estado = "RESTAURADO"
                db.add(hist)

        record_audit_event(
            db,
            accion="RESTAURAR_BACKUP_MODO1",
            id_usuario=actor.id_usuario if db.get(UsuarioInterno, actor.id_usuario) else None,
            metadata={
                "backup_id": unpacked.backup_id,
                "unwrapped_via": unpacked.unwrapped_via,
                "total_registros": sum(restored_counts.values()),
            },
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    # Restore private S3 attachment binaries (validating safe key prefix & SHA-256 integrity)
    restored_attachments = 0
    for key, att in unpacked.attachments.items():
        try:
            raw_obj = _verify_and_decode_attachment(key, att)
            if raw_obj is None:
                continue
            upload_private_object(
                bucket=cfg.s3_bucket_attachments,
                key=key,
                data=raw_obj,
                content_type=str(att.get("content_type", "application/octet-stream")),
                settings=cfg,
            )
            restored_attachments += 1
        except Exception:
            continue

    return Mode1RestoreResponse(
        backup_id=unpacked.backup_id,
        unwrapped_via=unpacked.unwrapped_via,
        hmac_verified=True,
        registros_restaurados_por_tabla=restored_counts,
        adjuntos_restaurados=restored_attachments,
        detail="Modo 1 (Restauración Completa desde Cero) completado con integridad HMAC y AES-256-GCM verificada.",
    )


# --- Modo 2: Verificación y Actualización Diferencial (H-04 + RN-03, sin exponer contenido clínico) ---


def _analyze_mode2_diff(db: Session, unpacked: UnpackedBackup) -> tuple[list[Mode2TableDiffResponse], dict[str, dict[str, list[dict[str, Any]]]], list[str]]:
    cfg = get_settings()
    diffs: list[Mode2TableDiffResponse] = []
    plan: dict[str, dict[str, list[dict[str, Any]]]] = {}

    for table_name, pk_col, ts_col, immutable_table in BACKUP_TABLE_SPECS:
        table = Base.metadata.tables[table_name]
        raw_rows = _sort_rows_for_insert(table_name, unpacked.tables.get(table_name, []))

        existing_rows = db.execute(select(table)).mappings().all()
        existing_by_pk: dict[str, dict[str, Any]] = {str(r[pk_col]): dict(r) for r in existing_rows}

        to_insert: list[dict[str, Any]] = []
        to_update: list[dict[str, Any]] = []
        preserved_newer = 0
        immutable_skipped = 0

        for row in raw_rows:
            pk_val = str(row[pk_col])
            current = existing_by_pk.get(pk_val)
            if current is None:
                to_insert.append(row)
                continue

            # Append-only tables or closed HCE entries (RN-03) are NEVER overwritten
            if immutable_table:
                preserved_newer += 1
                continue
            if table_name == "historia_clinica_entradas" and current.get("estado_entrada") == "CERRADA_INMUTABLE":
                immutable_skipped += 1
                continue

            if ts_col is None:
                preserved_newer += 1
                continue

            b_ts = _parse_iso_dt(row.get(ts_col))
            db_ts = _parse_iso_dt(current.get(ts_col))

            # H-04: Never overwrite newer (or equal) records in active DB
            if b_ts is not None and db_ts is not None and b_ts > db_ts:
                to_update.append(row)
            else:
                preserved_newer += 1

        plan[table_name] = {"insert": to_insert, "update": to_update}
        diffs.append(
            Mode2TableDiffResponse(
                tabla=table_name,
                total_en_backup=len(raw_rows),
                faltantes_a_insertar=len(to_insert),
                desactualizados_a_reparar=len(to_update),
                preservados_mas_recientes=preserved_newer,
                omitidos_por_inmutabilidad_rn03=immutable_skipped,
            )
        )

    missing_attachments: list[str] = []
    for key in unpacked.attachments:
        try:
            if not object_exists(bucket=cfg.s3_bucket_attachments, key=key, settings=cfg):
                missing_attachments.append(key)
        except Exception:
            missing_attachments.append(key)

    return diffs, plan, missing_attachments


def preview_mode2_differential(
    db: Session,
    *,
    backup_password: str,
    recovery_key: str | None,
    backup_id: UUID | None,
    uploaded_bytes: bytes | None,
    actor: UsuarioInterno | None = None,
) -> Mode2PreviewResponse:
    """H-04: Decrypt in memory, verify integrity, and return aggregate diff metrics ONLY (zero clinical content)."""
    raw_bytes = _resolve_package_bytes(db, backup_id=backup_id, uploaded_bytes=uploaded_bytes)
    cfg = get_settings()
    unpacked = decrypt_tmbak_package(
        package_bytes=raw_bytes,
        backup_password=backup_password,
        app_master_key=cfg.app_master_key,
        recovery_key=recovery_key,
    )
    diffs, _, missing_attachments = _analyze_mode2_diff(db, unpacked)
    if actor is not None:
        record_audit_event(
            db,
            accion="ADMIN_PREVISUALIZAR_BACKUP_MODO2",
            id_usuario=actor.id_usuario,
            metadata={"backup_id": unpacked.backup_id, "unwrapped_via": unpacked.unwrapped_via},
        )
    return Mode2PreviewResponse(
        backup_id=unpacked.backup_id,
        backup_created_at=unpacked.created_at,
        hmac_verified=True,
        unwrapped_via=unpacked.unwrapped_via,
        tablas=diffs,
        total_faltantes_a_insertar=sum(d.faltantes_a_insertar for d in diffs),
        total_desactualizados_a_reparar=sum(d.desactualizados_a_reparar for d in diffs),
        total_preservados_mas_recientes=sum(d.preservados_mas_recientes for d in diffs),
        adjuntos_faltantes_a_restaurar=len(missing_attachments),
        privacy_notice="Previsualización estrictamente técnica por conteos agregados (sin datos clínicos ni PII — CA-03).",
    )


def apply_mode2_differential(
    db: Session,
    *,
    backup_password: str,
    recovery_key: str | None,
    backup_id: UUID | None,
    uploaded_bytes: bytes | None,
    actor: UsuarioInterno,
) -> Mode2ApplyResponse:
    """H-04 + RN-03: Insert missing records and repair only strictly older mutable rows without overwriting newer changes."""
    raw_bytes = _resolve_package_bytes(db, backup_id=backup_id, uploaded_bytes=uploaded_bytes)
    cfg = get_settings()
    unpacked = decrypt_tmbak_package(
        package_bytes=raw_bytes,
        backup_password=backup_password,
        app_master_key=cfg.app_master_key,
        recovery_key=recovery_key,
    )
    diffs, plan, missing_attachments = _analyze_mode2_diff(db, unpacked)

    inserted_total = 0
    repaired_total = 0
    try:
        for table_name, pk_col, _, _ in BACKUP_TABLE_SPECS:
            table = Base.metadata.tables[table_name]
            to_insert = [_deserialize_row(table, r) for r in plan[table_name]["insert"]]
            to_update = [_deserialize_row(table, r) for r in plan[table_name]["update"]]

            if table_name == "usuarios_internos" and unpacked.unwrapped_via == "recovery_key":
                for row in (*to_insert, *to_update):
                    plain_totp = unpacked.totp_secrets_plain.get(str(row["id_usuario"]))
                    if plain_totp:
                        row["secret_2fa"] = encrypt_totp_secret(plain_totp)

            if to_insert:
                db.execute(insert(table), to_insert)
                inserted_total += len(to_insert)

            for row in to_update:
                pk_val = row[pk_col]
                values_no_pk = {k: v for k, v in row.items() if k != pk_col}
                db.execute(update(table).where(table.c[pk_col] == pk_val).values(**values_no_pk))
                repaired_total += 1

        record_audit_event(
            db,
            accion="RESTAURAR_BACKUP_MODO2",
            id_usuario=actor.id_usuario,
            metadata={
                "backup_id": unpacked.backup_id,
                "insertados": inserted_total,
                "reparados": repaired_total,
                "preservados": sum(d.preservados_mas_recientes for d in diffs),
            },
            commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    restored_att = 0
    for key in missing_attachments:
        att = unpacked.attachments.get(key)
        if not att:
            continue
        try:
            raw_obj = _verify_and_decode_attachment(key, att)
            if raw_obj is None:
                continue
            upload_private_object(
                bucket=cfg.s3_bucket_attachments,
                key=key,
                data=raw_obj,
                content_type=str(att.get("content_type", "application/octet-stream")),
                settings=cfg,
            )
            restored_att += 1
        except Exception:
            continue

    return Mode2ApplyResponse(
        backup_id=unpacked.backup_id,
        hmac_verified=True,
        registros_insertados=inserted_total,
        registros_reparados=repaired_total,
        registros_preservados_mas_recientes=sum(d.preservados_mas_recientes for d in diffs),
        adjuntos_restaurados=restored_att,
        tablas=diffs,
        detail="Modo 2 (Verificación y Actualización Diferencial H-04) aplicado respetando cambios recientes e inmutabilidad RN-03.",
    )
