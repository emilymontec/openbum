"""Ejecución programática de migraciones Alembic.

Existen dos conjuntos de revisiones independientes (ADR-0004):
``backend/migrations/control`` y ``backend/migrations/node``. ``command.upgrade``
de Alembic es síncrono y ejecuta su propio bucle de eventos, por lo que debe
invocarse fuera del bucle de FastAPI (por ejemplo, con ``anyio.to_thread``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from alembic import command
from alembic.config import Config

MigrationKind = Literal["control", "node"]

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def migrations_root(kind: MigrationKind) -> Path:
    """Directorio de revisiones para el conjunto indicado."""
    location = _BACKEND_ROOT / "migrations" / kind
    if not location.is_dir():
        raise RuntimeError(f"No existe el directorio de migraciones: {location}")
    return location


def build_config(kind: MigrationKind, database_url: str) -> Config:
    """Construye la configuración de Alembic para un conjunto y una base."""
    config = Config()
    config.set_main_option("script_location", str(migrations_root(kind)))
    # Se pasa la URL por atributos para evitar el escapado de ``%`` del ini.
    config.attributes["database_url"] = database_url
    return config


def run_migrations(kind: MigrationKind, database_url: str, revision: str = "head") -> None:
    """Aplica las migraciones de un conjunto hasta ``revision`` (síncrono)."""
    command.upgrade(build_config(kind, database_url), revision)


def stamp_head(kind: MigrationKind, database_url: str) -> None:
    """Marca la base como al día sin ejecutar migraciones."""
    command.stamp(build_config(kind, database_url), "head")


__all__ = ["MigrationKind", "build_config", "migrations_root", "run_migrations", "stamp_head"]
