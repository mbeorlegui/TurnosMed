from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from app.core.branding import FAVICON_SVG, HORIZONTAL_LOGO_SVG
from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.logging import configure_logging
from app.core.middleware import SecurityHeadersMiddleware, StructuredLoggingMiddleware
from app.core.rate_limit import RateLimitMiddleware
from app.core.storage import check_storage_health, ensure_private_buckets
from app.core.telemetry import telemetry_store
from app.domains.clinical_hce.router import router as clinical_router
from app.domains.scheduling_whatsapp.router import router as scheduling_router
from app.domains.security_admin.middleware import AdminSegregationMiddleware
from app.domains.security_admin.router import router as security_router

OPENAPI_TAGS = [
    {
        "name": "Observabilidad & Salud",
        "description": "Endpoints técnicos públicos (`/api/health`, `/api/metrics`) sin exposición de datos clínicos ni PII.",
    },
    {
        "name": "Dominio 1 · Seguridad y Admin (security_admin)",
        "description": "Autenticación, 2FA TOTP diario, RBAC/ABAC, configuración del consultorio, auditoría técnica y backups cifrados `.tmbak`.",
    },
    {
        "name": "Dominio 2 · Turnos y WhatsApp (scheduling_whatsapp)",
        "description": "Agendas, reserva multicanal con TTL 5m (`RN-02`), sobreturnos (`RN-01`), Sala de Espera y Orquestador Híbrido WhatsApp (`RN-04`, `RN-06`).",
    },
    {
        "name": "Dominio 3 · Historia Clínica Electrónica (clinical_hce)",
        "description": "Dominio clínico protegido (Leyes 25.326 y 26.529): Perfil Basal estructurado, Evoluciones inmutables (`RN-03`), Adendas y Adjuntos S3 (`RN-05`).",
    },
]


class HealthResponse(BaseModel):
    service: str
    version: str
    environment: str
    status: str
    demo_mode: bool
    llm_provider: str
    llm_model: str
    timestamp: str
    domains: list[str]
    dependencies: dict[str, Any]


class MetricsResponse(BaseModel):
    service: str
    version: str
    environment: str
    started_at: str
    uptime_seconds: float
    http: dict[str, Any]
    llm: dict[str, Any]
    privacy_notice: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.validate_production_secrets()
    logger = logging.getLogger("turnosmed.lifecycle")
    if settings.app_env == "development":
        bucket_status = ensure_private_buckets(settings)
        logger.info(
            "Storage buckets checked",
            extra={"event": "storage.init", "context": bucket_status},
        )
    logger.info(
        "TurnosMed backend started",
        extra={
            "event": "app.startup",
            "context": {
                "version": settings.app_version,
                "environment": settings.app_env,
                "demo_mode": settings.demo_mode,
                "llm_provider": settings.llm_provider,
            },
        },
    )
    yield
    logger.info("TurnosMed backend shutting down", extra={"event": "app.shutdown"})


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title="TurnosMed API",
        version=settings.app_version,
        summary="Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica",
        description=(
            "**TurnosMed** — Monolito Modular para consultorios multiprofesionales bajo marco regulatorio argentino "
            "(**Ley 25.326** y **Ley 26.529**).\n\n"
            "### Dominios Aislados\n"
            "1. **`security_admin`**: Autenticación, 2FA TOTP diario, timeout 30m, RBAC/ABAC, auditoría técnica y backups `.tmbak`.\n"
            "2. **`scheduling_whatsapp`**: Agendas, turnos multicanal (`TTL 5m`), sala de espera y Orquestador Híbrido WhatsApp (`RN-04` aislado de HCE).\n"
            "3. **`clinical_hce`**: Perfil Basal estructurado, Evoluciones inmutables (`RN-03`), Adendas y adjuntos privados S3/MinIO (`RN-05`)."
        ),
        openapi_tags=OPENAPI_TAGS,
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Middleware order (Starlette executes last-added first):
    # CORS -> SecurityHeaders -> StructuredLogging -> RateLimit (OWASP API4) -> AdminSegregation (CA-03) -> Routers
    app.add_middleware(AdminSegregationMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(StructuredLoggingMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID"],
        expose_headers=[
            "X-Request-ID",
            "X-Response-Time-Ms",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-Session-Expired-Reason",
        ],
    )

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            summary=app.summary,
            description=app.description,
            routes=app.routes,
            tags=OPENAPI_TAGS,
        )
        schema.setdefault("info", {})["x-logo"] = {
            "url": "/brand/logo.svg",
            "altText": "TurnosMed",
        }
        schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Token JWT emitido por el dominio `security_admin` tras validación de credenciales y 2FA diario.",
        }
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]

    @app.get("/favicon.svg", include_in_schema=False)
    def brand_favicon() -> Response:
        return Response(
            content=FAVICON_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/brand/logo.svg", include_in_schema=False)
    def brand_logo() -> Response:
        return Response(
            content=HORIZONTAL_LOGO_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/docs", include_in_schema=False)
    def custom_swagger_ui() -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} - Swagger UI",
            swagger_favicon_url="/favicon.svg",
        )

    @app.get("/redoc", include_in_schema=False)
    def custom_redoc_ui() -> HTMLResponse:
        return get_redoc_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} - ReDoc",
            redoc_favicon_url="/favicon.svg",
        )

    @app.get(
        "/",
        tags=["Observabilidad & Salud"],
        summary="Información raíz de la API TurnosMed",
    )
    def root() -> dict[str, Any]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "architecture": "Modular Monolith",
            "docs_url": "/docs",
            "redoc_url": "/redoc",
            "health_url": "/api/health",
            "metrics_url": "/api/metrics",
        }

    @app.get(
        "/api/health",
        response_model=HealthResponse,
        tags=["Observabilidad & Salud"],
        summary="Estado de salud del backend, PostgreSQL y Object Storage (S3/MinIO)",
    )
    def health_check() -> HealthResponse:
        db_health = check_database_health()
        storage_health = check_storage_health(settings)
        overall_status = (
            "ok"
            if db_health["status"] == "ok" and storage_health["status"] == "ok"
            else "degraded"
        )
        return HealthResponse(
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            status=overall_status,
            demo_mode=settings.demo_mode,
            llm_provider=settings.llm_provider,
            llm_model=settings.active_llm_model,
            timestamp=datetime.now(timezone.utc).isoformat(),
            domains=["security_admin", "scheduling_whatsapp", "clinical_hce"],
            dependencies={
                "postgresql": db_health,
                "object_storage": storage_health,
            },
        )

    @app.get(
        "/api/metrics",
        response_model=MetricsResponse,
        tags=["Observabilidad & Salud"],
        summary="Métricas técnicas agregadas de HTTP, latencia (ms) y tokens IA",
    )
    def technical_metrics() -> MetricsResponse:
        snapshot = telemetry_store.snapshot_metrics()
        return MetricsResponse(
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            started_at=snapshot["started_at"],
            uptime_seconds=snapshot["uptime_seconds"],
            http=snapshot["http"],
            llm=snapshot["llm"],
            privacy_notice="Telemetría estrictamente técnica sin datos personales ni clínicos (Ley 25.326).",
        )

    app.include_router(security_router)
    app.include_router(scheduling_router)
    app.include_router(clinical_router)

    return app


app = create_app()
