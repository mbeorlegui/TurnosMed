from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized, environment-driven configuration (OWASP API3 compliant)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "TurnosMed"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"
    demo_mode: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str | None = None

    # Database (PostgreSQL / Supabase)
    database_url: str = Field(
        default="postgresql+psycopg://turnosmed:turnosmed_dev_pwd@postgres:5432/turnosmed"
    )

    # Security & Cryptography (RF-08 / H-02 / OWASP API4)
    jwt_secret_key: str = Field(default="CHANGE_ME_LOCAL_ONLY_JWT_SECRET")
    jwt_algorithm: str = "HS256"
    app_master_key: str = Field(default="CHANGE_ME_LOCAL_ONLY_APP_MASTER_KEY")
    session_timeout_minutes: int = 30
    session_warning_minutes: int = 28
    password_history_size: int = 5
    rate_limit_enabled: bool = True
    rate_limit_ip_per_minute: int = 120
    rate_limit_user_per_minute: int = 180
    rate_limit_auth_per_minute: int = 20
    trust_proxy_headers: bool = False

    # Object Storage (MinIO local / Supabase Storage S3 prod)
    s3_endpoint_url: str = "http://minio:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = "turnosmed_minio"
    s3_secret_access_key: str = "turnosmed_minio_pwd"
    s3_bucket_attachments: str = "turnosmed-attachments"
    s3_bucket_backups: str = "turnosmed-backups"
    s3_signed_url_expire_seconds: int = 300
    s3_force_path_style: bool = True

    # LLM Orchestrator (Groq cloud / Ollama local)
    llm_provider: Literal["groq", "ollama"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ollama_base_url: str = "http://host.docker.internal:11434/v1"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: int = 15

    # Meta WhatsApp Cloud API
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v21.0"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Ensure postgres:// or postgresql:// URLs (e.g. Supabase/Render) use psycopg v3 driver."""
        trimmed = value.strip()
        if trimmed.startswith("postgres://"):
            return "postgresql+psycopg://" + trimmed[len("postgres://") :]
        if trimmed.startswith("postgresql://"):
            return "postgresql+psycopg://" + trimmed[len("postgresql://") :]
        return trimmed

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.strip().upper()

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def active_llm_model(self) -> str:
        if self.llm_provider == "ollama":
            return self.ollama_model
        return self.groq_model

    def validate_production_secrets(self) -> None:
        """Fail fast in production if critical secrets use placeholders or are too short (OWASP API3)."""
        if self.app_env != "production":
            return
        for name, value in (
            ("JWT_SECRET_KEY", self.jwt_secret_key),
            ("APP_MASTER_KEY", self.app_master_key),
        ):
            if not value or value.startswith("CHANGE_ME") or len(value) < 32:
                raise RuntimeError(
                    f"OWASP API3: {name} debe configurarse con un secreto fuerte (>= 32 chars) en producción."
                )
        if self.jwt_secret_key == self.app_master_key:
            raise RuntimeError(
                "OWASP API3: JWT_SECRET_KEY y APP_MASTER_KEY deben ser claves independientes en producción."
            )
        if "*" in self.cors_origins_list:
            raise RuntimeError(
                "OWASP API8: CORS_ORIGINS no puede incluir '*' cuando allow_credentials=True en producción."
            )
        if self.cors_origin_regex and self.cors_origin_regex.strip() in (".*", "^.*$", "https?://.*"):
            raise RuntimeError(
                "OWASP API8: CORS_ORIGIN_REGEX no puede ser un comodín irrestricto en producción."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
