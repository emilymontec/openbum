"""Pruebas del almacén local de copias de seguridad (Fase 10.3)."""

from __future__ import annotations

import pytest
from app.modules.backups.store import (
    BackupNotFoundError,
    LocalFilesystemBackupStore,
)


def test_put_get_roundtrip(tmp_path) -> None:
    store = LocalFilesystemBackupStore(tmp_path / "backups")
    size = store.put("2026/backup-1.obk", b"contenido")
    assert size == len(b"contenido")
    assert store.get("2026/backup-1.obk") == b"contenido"


def test_get_inexistente_lanza_backup_not_found(tmp_path) -> None:
    store = LocalFilesystemBackupStore(tmp_path / "backups")
    with pytest.raises(BackupNotFoundError):
        store.get("no-existe")


def test_delete_no_falla_si_no_existe(tmp_path) -> None:
    store = LocalFilesystemBackupStore(tmp_path / "backups")
    store.delete("no-existe")


def test_exists_y_list_keys(tmp_path) -> None:
    store = LocalFilesystemBackupStore(tmp_path / "backups")
    store.put("b/copia-2.obk", b"2")
    store.put("a/copia-1.obk", b"1")
    assert store.exists("a/copia-1.obk") is True
    assert store.exists("nope") is False
    assert store.list_keys() == ["a/copia-1.obk", "b/copia-2.obk"]


def test_neutraliza_path_traversal(tmp_path) -> None:
    base = tmp_path / "backups"
    store = LocalFilesystemBackupStore(base)
    # Las componentes ".." se descartan: la clave nunca escapa del directorio.
    store.put("../../fuera.obk", b"x")
    assert (base / "fuera.obk").is_file()
    assert not (tmp_path / "fuera.obk").exists()
