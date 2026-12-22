"""Componentes comunes de la capa de persistencia Multi-DB.

Los dos esquemas (Control Database y esquema narrativo de cada nodo) usan bases
declarativas distintas pero comparten la convención de nombres de restricciones
para que las migraciones de Alembic sean reproducibles.
"""

from __future__ import annotations

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

__all__ = ["NAMING_CONVENTION"]
