"""Destino de las copias de seguridad: protocolo ``BackupStore`` y adaptador local.

Los bytes de una copia viven fuera de PostgreSQL: son artefactos portables que
se pueden transferir y restaurar. Hoy solo existe un almacén autogestionado en
disco (``local_fs``); un destino remoto compatible con S3 es un punto de
extensión futuro (basta con implementar el protocolo), no implementado ni
verificado todavía. Las claves nunca se usan como ruta directa: se derivan para
impedir *path traversal*.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class BackupNotFoundError(Exception):
    """La clave de copia indicada no existe en este almacén."""


class BackupStore(Protocol):
    """Adaptador de almacenamiento de los artefactos de copia de seguridad."""

    def put(self, key: str, data: bytes) -> int:
        """Guarda (o sobrescribe) los bytes bajo ``key`` y devuelve su tamaño."""

    def get(self, key: str) -> bytes:
        """Recupera los bytes bajo ``key``, o lanza ``BackupNotFoundError``."""

    def delete(self, key: str) -> None:
        """Elimina los bytes bajo ``key``. No falla si ya no existen."""

    def exists(self, key: str) -> bool:
        """Indica si existe contenido bajo ``key``."""

    def list_keys(self) -> list[str]:
        """Lista las claves existentes (para la política de retención)."""


class LocalFilesystemBackupStore:
    """Almacén autogestionado en disco local (adaptador por defecto).

    Las claves nunca se usan como ruta directa: se derivan con ``_resolve`` para
    impedir *path traversal* (``../``) aunque la clave provenga de un valor no
    confiable.
    """

    def __init__(self, base_path: str | Path) -> None:
        self._base_path = Path(base_path).resolve()
        self._base_path.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        raw_parts = key.replace("\\", "/").split("/")
        safe_parts = [part for part in raw_parts if part not in ("", ".", "..")]
        if not safe_parts:
            raise ValueError("Clave de copia vacía o inválida")
        resolved = (self._base_path / Path(*safe_parts)).resolve()
        if self._base_path not in resolved.parents and resolved != self._base_path:
            raise ValueError("Clave de copia fuera del directorio base")
        return resolved

    def put(self, key: str, data: bytes) -> int:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)
        return len(data)

    def get(self, key: str) -> bytes:
        path = self._resolve(key)
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BackupNotFoundError(key) from exc

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()

    def list_keys(self) -> list[str]:
        if not self._base_path.exists():
            return []
        return sorted(
            path.relative_to(self._base_path).as_posix()
            for path in self._base_path.rglob("*")
            if path.is_file() and path.suffix != ".tmp"
        )


_store_instance: BackupStore | None = None


def get_backup_store() -> BackupStore:
    """Instancia (memoizada en el proceso) del almacén de copias configurado.

    Solo ``local_fs`` está implementado hoy; el adaptador se mantiene detrás de
    ``BackupStore`` para poder añadir un destino remoto sin tocar el servicio.
    """
    global _store_instance
    if _store_instance is not None:
        return _store_instance
    settings = get_settings()
    _store_instance = LocalFilesystemBackupStore(settings.backups_local_path)
    return _store_instance


def reset_backup_store_cache() -> None:
    """Limpia la instancia memoizada (uso exclusivo de pruebas)."""
    global _store_instance
    _store_instance = None


__all__ = [
    "BackupNotFoundError",
    "BackupStore",
    "LocalFilesystemBackupStore",
    "get_backup_store",
    "reset_backup_store_cache",
]
