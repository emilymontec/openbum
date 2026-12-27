"""Fixtures compartidas de las pruebas del backend.

Configura el entorno antes de importar la aplicación y expone un cliente HTTP
con el ciclo de vida (``lifespan``) activo. Las pruebas que requieren PostgreSQL
se marcan como ``integration`` y se omiten si no hay base disponible.
"""

from __future__ import annotations

import base64
import os

import pytest

os.environ.setdefault("OPENBUM_ENVIRONMENT", "test")
os.environ.setdefault(
    "OPENBUM_SECRET_KEY", base64.urlsafe_b64encode(bytes(32)).decode("ascii")
)
os.environ.setdefault("OPENBUM_AUTO_MIGRATE", "false")
os.environ.setdefault("OPENBUM_DB_CONNECT_TIMEOUT", "1")
os.environ.setdefault("OPENBUM_MAX_REQUEST_BODY_BYTES", "2048")


@pytest.fixture(scope="session")
def client():
    """Cliente de pruebas con la aplicación completa montada."""
    from app.main import create_app
    from fastapi.testclient import TestClient

    with TestClient(create_app()) as test_client:
        yield test_client


def _postgres_available(url: str | None) -> bool:
    """Comprueba si la URL de PostgreSQL indicada responde."""
    if not url:
        return False
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def _probe() -> bool:
        engine = create_async_engine(url, poolclass=None)
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
        finally:
            await engine.dispose()

    return asyncio.run(_probe())


@pytest.fixture(scope="session")
def control_database_url() -> str:
    """URL de la Control Database de pruebas (omite si no está disponible)."""
    url = os.environ.get("OPENBUM_TEST_CONTROL_DATABASE_URL")
    if not _postgres_available(url):
        pytest.skip("No hay Control Database de pruebas disponible")
    return url  # type: ignore[return-value]


@pytest.fixture(scope="session")
def storage_urls() -> tuple[str, str]:
    """URLs de Control Database y de nodo narrativo de pruebas."""
    control = os.environ.get("OPENBUM_TEST_CONTROL_DATABASE_URL")
    node = os.environ.get("OPENBUM_TEST_NODE_DATABASE_URL")
    if not _postgres_available(control) or not _postgres_available(node):
        pytest.skip("No hay Control Database y nodo de pruebas disponibles")
    return control, node  # type: ignore[return-value]


@pytest.fixture(scope="session")
def storage_client(storage_urls: tuple[str, str]):
    """Cliente que apunta a las bases Multi-DB de pruebas, con el esquema aplicado.

    Reconfigura la aplicación (URL de control, sin auto-migración), aplica las
    migraciones de la Control Database y devuelve un ``TestClient`` con el ciclo
    de vida activo. Las pruebas de integración lo consumen; se omiten si no hay
    PostgreSQL accesible.
    """
    from app.core.config import reset_settings_cache
    from app.database.control_db.session import reset_control_database
    from app.database.migrations import run_migrations
    from app.database.nodes.manager import reset_node_engines
    from app.main import create_app
    from fastapi.testclient import TestClient

    control_url, _ = storage_urls
    os.environ["OPENBUM_CONTROL_DATABASE_URL"] = control_url
    os.environ["OPENBUM_AUTO_MIGRATE"] = "false"
    reset_settings_cache()
    reset_control_database()
    reset_node_engines()

    run_migrations("control", control_url)

    with TestClient(create_app()) as test_client:
        yield test_client

    reset_control_database()
    reset_node_engines()
    reset_settings_cache()


@pytest.fixture(scope="session")
def control_client(control_database_url: str):
    """Cliente que apunta solo a la Control Database de pruebas.

    Reconfigura la aplicación (URL de control, sin auto-migración), aplica las
    migraciones de la Control Database y devuelve un ``TestClient`` con el ciclo
    de vida activo. Se usa para las pruebas que solo tocan metadatos e identidad
    (por ejemplo, el sistema de cuentas) sin necesitar un nodo narrativo; se
    omiten si no hay PostgreSQL accesible.
    """
    from app.core.config import reset_settings_cache
    from app.database.control_db.session import reset_control_database
    from app.database.migrations import run_migrations
    from app.database.nodes.manager import reset_node_engines
    from app.main import create_app
    from fastapi.testclient import TestClient

    os.environ["OPENBUM_CONTROL_DATABASE_URL"] = control_database_url
    os.environ["OPENBUM_AUTO_MIGRATE"] = "false"
    reset_settings_cache()
    reset_control_database()
    reset_node_engines()

    run_migrations("control", control_database_url)

    with TestClient(create_app()) as test_client:
        yield test_client

    reset_control_database()
    reset_node_engines()
    reset_settings_cache()
