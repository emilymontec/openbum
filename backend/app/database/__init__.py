"""Capa de persistencia Multi-DB.

Contiene la Control Database, la gestión de Storage Nodes, el Storage Router,
las políticas de asignación, los repositorios y las comprobaciones de salud.

No se importan aquí submódulos que dependan de configuración o de motores de
conexión: el paquete debe poder importarse sin efectos secundarios.
"""

from __future__ import annotations

from app.database.base import NAMING_CONVENTION
from app.database.control_db.base import ControlBase
from app.database.nodes.base import NodeBase

__all__ = ["NAMING_CONVENTION", "ControlBase", "NodeBase"]
