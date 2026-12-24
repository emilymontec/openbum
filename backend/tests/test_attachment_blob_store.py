"""Pruebas del backend de almacenamiento de bytes de adjuntos (Fase 9)."""

from __future__ import annotations

import pytest
from app.modules.attachments.blob_store import (
    BlobNotFoundError,
    LocalFilesystemBlobStore,
    get_blob_store,
    reset_blob_store_cache,
)


def test_put_get_roundtrip(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    store.put("stories/abc/attachments/1", b"hola mundo")
    assert store.get("stories/abc/attachments/1") == b"hola mundo"


def test_exists(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    assert store.exists("no-existe") is False
    store.put("si-existe", b"x")
    assert store.exists("si-existe") is True


def test_get_inexistente_lanza_blob_not_found(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    with pytest.raises(BlobNotFoundError):
        store.get("no-existe")


def test_delete_no_falla_si_no_existe(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    store.delete("no-existe")  # no debe lanzar


def test_delete_elimina_el_contenido(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    store.put("clave", b"contenido")
    store.delete("clave")
    assert store.exists("clave") is False


def test_put_sobrescribe_el_contenido_anterior(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    store.put("clave", b"version-1")
    store.put("clave", b"version-2")
    assert store.get("clave") == b"version-2"


def test_claves_con_componentes_de_escape_nunca_salen_del_directorio_base(tmp_path) -> None:
    base = tmp_path / "blobs"
    store = LocalFilesystemBlobStore(base)
    # Los componentes ".."/"." se descartan al normalizar la clave: el
    # contenido siempre queda dentro de ``base``, nunca en ``tmp_path`` directamente.
    store.put("../../fuera-del-directorio", b"x")
    written_files = list(base.rglob("*"))
    assert all(base in path.parents or path == base for path in written_files)
    assert not (tmp_path / "fuera-del-directorio").exists()


def test_rechaza_clave_vacia(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    with pytest.raises(ValueError):
        store.put("", b"x")


def test_claves_anidadas_crean_subdirectorios(tmp_path) -> None:
    store = LocalFilesystemBlobStore(tmp_path / "blobs")
    store.put("stories/s1/attachments/a1", b"contenido")
    assert store.get("stories/s1/attachments/a1") == b"contenido"


def test_get_blob_store_usa_el_backend_configurado(monkeypatch, tmp_path) -> None:
    from app.core.config import get_settings

    reset_blob_store_cache()
    get_settings.cache_clear()
    monkeypatch.setenv("OPENBUM_ATTACHMENTS_STORAGE_BACKEND", "local_fs")
    monkeypatch.setenv("OPENBUM_ATTACHMENTS_LOCAL_PATH", str(tmp_path / "configured"))
    try:
        store = get_blob_store()
        assert isinstance(store, LocalFilesystemBlobStore)
        # Memoizado: la misma instancia se reutiliza entre llamadas.
        assert get_blob_store() is store
    finally:
        reset_blob_store_cache()
        get_settings.cache_clear()


def test_get_blob_store_backend_no_soportado_lanza(monkeypatch) -> None:
    from app.core.config import get_settings

    reset_blob_store_cache()
    get_settings.cache_clear()
    monkeypatch.setenv("OPENBUM_ATTACHMENTS_STORAGE_BACKEND", "s3_compatible")
    try:
        with pytest.raises(NotImplementedError):
            get_blob_store()
    finally:
        reset_blob_store_cache()
        get_settings.cache_clear()
