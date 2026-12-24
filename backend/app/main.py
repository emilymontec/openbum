"""Punto de entrada del backend OpenBum.

Construye la aplicación FastAPI: configura logging, valida la clave maestra,
prepara la Control Database (migración opcional), registra el middleware de
correlación, los manejadores de error y el router de la API v1.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import create_api_router
from app.api.middleware import (
    BodySizeLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationError, register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.security.crypto import validate_secret_key
from app.database.control_db.session import dispose_control_database
from app.database.migrations import run_migrations
from app.database.nodes.manager import dispose_node_engines

logger = get_logger("main")

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def enforce_network_exposure_policy(settings: Settings) -> None:
    """Impide exponer el servicio a la red sin autenticación (Fase 10.1).

    Escuchar fuera de loopback es una decisión explícita (ADR-0010): requiere
    token de propietario. Sin él, el arranque falla en lugar de dejar la
    instancia accesible a la red. Con token, se advierte de que la
    responsabilidad de TLS recae en el despliegue.
    """
    if settings.host in _LOOPBACK_HOSTS:
        return
    if not settings.auth_enabled:
        raise ConfigurationError(
            "El servicio no puede escuchar fuera de loopback sin token de "
            "propietario (OPENBUM_OWNER_TOKEN); cambiar OPENBUM_HOST a "
            "0.0.0.0 exige autenticación explícita",
            details={"host": settings.host, "setting": "OPENBUM_OWNER_TOKEN"},
        )
    logger.warning(
        "El servicio escucha fuera de loopback; asegúrese de usar TLS y una red de confianza",
        extra={"host": settings.host},
    )


async def _prepare_control_database() -> None:
    """Aplica las migraciones de la Control Database si están habilitadas."""
    settings = get_settings()
    if not settings.auto_migrate:
        return
    try:
        await asyncio.to_thread(run_migrations, "control", settings.control_database_url)
        logger.info(
            "Control Database preparada",
            extra={"database": settings.redacted_control_database_url()},
        )
    except Exception as exc:
        logger.warning(
            "No se pudo migrar la Control Database al arrancar",
            extra={"error": str(exc)[:200]},
        )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Ciclo de vida: prepara recursos al arrancar y los libera al detener."""
    settings = get_settings()
    configure_logging(settings)
    logger.info(
        "OpenBum backend iniciando",
        extra={"version": settings.version, "environment": settings.environment},
    )

    if settings.secret_key:
        validate_secret_key()
    else:
        logger.warning(
            "OPENBUM_SECRET_KEY no está configurada: las credenciales de nodo no "
            "podrán cifrarse ni descifrarse"
        )

    enforce_network_exposure_policy(settings)

    await _prepare_control_database()
    try:
        yield
    finally:
        await dispose_node_engines()
        await dispose_control_database()
        logger.info("OpenBum backend detenido")


def create_app() -> FastAPI:
    """Construye y configura la aplicación FastAPI."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )

    app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-Id"],
    )
    # Más externo: las cabeceras de seguridad se aplican a toda respuesta,
    # incluidas las de error.
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)
    app.include_router(create_api_router(), prefix=settings.api_prefix)
    return app


app = create_app()


__all__ = ["app", "create_app", "enforce_network_exposure_policy", "lifespan"]
