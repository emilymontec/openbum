"""Almacenamiento de los bytes originales de los adjuntos (Fase 9, sección 6.9).

Separa dos responsabilidades a propósito, siguiendo la misma distinción que
``app.modules.ai.gateway`` ya aplica entre modelos y proveedores: la metadata
de un adjunto (nombre, hash, estado de procesamiento, texto extraído y sus
fragmentos indexados) vive siempre en PostgreSQL, en el nodo de la Historia o
del fandom correspondiente — esa es la única fuente de verdad narrativa. Este
módulo solo guarda y recupera los **bytes originales**, a través de un
adaptador intercambiable (``BlobStore``), para no acoplar el resto del
dominio a un backend de almacenamiento concreto (principio 0.1, independencia
tecnológica).

Hoy solo existe ``LocalFilesystemBlobStore``: un almacenamiento de objetos
autogestionado en disco, documentado como tal (no es una carpeta de
"almacenamiento narrativo local" que sustituya a PostgreSQL: solo contiene
bytes, referenciados por clave desde la fila de ``Attachment`` en el nodo
correspondiente). Un adaptador remoto compatible con S3 es un punto de
extensión evidente (basta con implementar el protocolo ``BlobStore``), pero
no se incluye aquí: no hay forma de verificarlo contra un proveedor real en
este entorno de desarrollo, y la regla del proyecto es no afirmar que algo
funciona sin haberlo probado.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class BlobNotFoundError(Exception):
    """La clave de almacenamiento indicada no existe en este backend."""


class BlobStore(Protocol):
    """Adaptador de almacenamiento de objetos para los bytes de un adjunto."""

    def put(self, key: str, data: bytes) -> None:
        """Guarda (o sobrescribe) los bytes bajo ``key``."""

    def get(self, key: str) -> bytes:
        """Recupera los bytes guardados bajo ``key``, o ``BlobNotFoundError``."""

    def delete(self, key: str) -> None:
        """Elimina los bytes bajo ``key``. No falla si ya no existen."""

    def exists(self, key: str) -> bool:
        """Indica si existe contenido guardado bajo ``key``."""


class LocalFilesystemBlobStore:
    """Backend autogestionado en disco local (adaptador por defecto, dev/self-hosted).

    Las claves nunca se usan como ruta directa: se derivan con
    ``_safe_relative_path`` para impedir *path traversal* (``../``) aunque la
    clave se construya a partir de un nombre de archivo no confiable.
    """

    def __init__(self, base_path: str | Path) -> None:
        self._base_path = Path(base_path).resolve()
        self._base_path.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        # Normaliza separadores y elimina componentes ".."/absolutos: la clave
        # solo puede señalar a algo dentro de ``_base_path``.
        raw_parts = key.replace("\\", "/").split("/")
        safe_parts = [part for part in raw_parts if part not in ("", ".", "..")]
        if not safe_parts:
            raise ValueError("Clave de almacenamiento vacía o inválida")
        resolved = (self._base_path / Path(*safe_parts)).resolve()
        if self._base_path not in resolved.parents and resolved != self._base_path:
            raise ValueError("Clave de almacenamiento fuera del directorio base")
        return resolved

    def put(self, key: str, data: bytes) -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)

    def get(self, key: str) -> bytes:
        path = self._resolve(key)
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise BlobNotFoundError(key) from exc

    def delete(self, key: str) -> None:
        path = self._resolve(key)
        path.unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()


_store_instance: BlobStore | None = None


def get_blob_store() -> BlobStore:
    """Instancia (memoizada en el proceso) del backend configurado.

    Solo ``"local_fs"`` está implementado hoy; cualquier otro valor de
    ``attachments_storage_backend`` falla explícitamente en vez de usar un
    backend por defecto en silencio.
    """
    global _store_instance
    if _store_instance is not None:
        return _store_instance
    settings = get_settings()
    if settings.attachments_storage_backend != "local_fs":
        raise NotImplementedError(
            "Backend de almacenamiento de adjuntos no soportado: "
            f"{settings.attachments_storage_backend!r} (solo 'local_fs' está implementado)"
        )
    _store_instance = LocalFilesystemBlobStore(settings.attachments_local_path)
    return _store_instance


def reset_blob_store_cache() -> None:
    """Limpia la instancia memoizada (uso exclusivo de pruebas)."""
    global _store_instance
    _store_instance = None


__all__ = [
    "BlobNotFoundError",
    "BlobStore",
    "LocalFilesystemBlobStore",
    "get_blob_store",
    "reset_blob_store_cache",
]
