"""Pruebas del formato de copia de seguridad: empaquetado, cifrado e integridad.

El módulo ``app.modules.backups.archive`` es puro (no toca base de datos ni
disco), así que toda esta suite se ejecuta sin PostgreSQL.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest
from app.core.exceptions import ConfigurationError, ValidationError
from app.modules.backups.archive import (
    SCOPE_STORY,
    BackupIntegrityError,
    build_manifest,
    compute_payload_checksum,
    is_encrypted,
    open_backup,
    pack_backup,
    seal_backup,
    unpack_backup,
    verify_backup,
)

_FILES: dict[str, bytes] = {
    "story.json": b'{"title": "Una historia"}',
    "memory/entries.json": b'[{"asunto": "clima"}]',
}


def _manifest(**overrides: object):
    params: dict[str, object] = {
        "app_version": "0.1.0",
        "scope": SCOPE_STORY,
        "story_ids": ["11111111-1111-1111-1111-111111111111"],
        "schema_revision": "node_0006",
        "encrypted": True,
        "created_at": datetime(2026, 12, 24, 10, 0, tzinfo=UTC),
    }
    params.update(overrides)
    return build_manifest(_FILES, **params)  # type: ignore[arg-type]


def test_checksum_es_determinista_e_insensible_al_orden() -> None:
    reversed_files = dict(reversed(list(_FILES.items())))
    assert compute_payload_checksum(_FILES) == compute_payload_checksum(reversed_files)


def test_checksum_cambia_si_cambia_el_contenido() -> None:
    other = dict(_FILES)
    other["story.json"] = b'{"title": "Otra"}'
    assert compute_payload_checksum(_FILES) != compute_payload_checksum(other)


def test_manifest_cuenta_archivos_y_bytes() -> None:
    manifest = _manifest()
    assert manifest.file_count == len(_FILES)
    assert manifest.total_bytes == sum(len(v) for v in _FILES.values())
    assert manifest.checksum_alg == "sha256"


def test_manifest_rechaza_alcance_desconocido() -> None:
    with pytest.raises(ValidationError):
        _manifest(scope="universo")


def test_roundtrip_pack_unpack() -> None:
    manifest = _manifest(encrypted=False)
    archive = pack_backup(_FILES, manifest)
    recovered_manifest, recovered_files = unpack_backup(archive)
    assert recovered_manifest == manifest
    assert recovered_files == _FILES


def test_unpack_detecta_manipulacion_del_contenido() -> None:
    manifest = _manifest(encrypted=False)
    # Se empaqueta contenido alterado con el manifiesto (y su checksum) de los
    # archivos originales: al descomprimir, el checksum ya no cuadra.
    modified = dict(_FILES)
    modified["story.json"] = b'{"title": "Alterada"}'
    tampered = pack_backup(modified, manifest)
    with pytest.raises(BackupIntegrityError):
        unpack_backup(tampered)


def test_seal_y_open_sin_cifrado_usa_cabecera_plana() -> None:
    manifest = _manifest(encrypted=False)
    archive = pack_backup(_FILES, manifest)
    sealed = seal_backup(archive, encrypt=False)
    assert is_encrypted(sealed) is False
    assert open_backup(sealed, encrypted=False) == archive


def test_seal_cifrado_y_verificacion_ok() -> None:
    manifest = _manifest(encrypted=True)
    archive = pack_backup(_FILES, manifest)
    sealed = seal_backup(archive, encrypt=True)
    assert is_encrypted(sealed) is True
    verification = verify_backup(sealed)
    assert verification.ok is True
    assert verification.manifest is not None
    assert verification.manifest.encrypted is True


def test_verificacion_falla_si_el_artefacto_cifrado_se_manipula() -> None:
    manifest = _manifest(encrypted=True)
    archive = pack_backup(_FILES, manifest)
    sealed = seal_backup(archive, encrypt=True)
    tampered = bytearray(sealed)
    tampered[-1] ^= 0x01
    verification = verify_backup(bytes(tampered))
    assert verification.ok is False
    assert verification.reason


def test_verificacion_falla_con_bytes_arbitrarios() -> None:
    verification = verify_backup(b"no soy una copia")
    assert verification.ok is False


def test_encrypt_bytes_roundtrip_y_deteccion_de_corrupcion() -> None:
    from app.core.security.crypto import get_cipher

    cipher = get_cipher()
    token = cipher.encrypt_bytes(b"contenido de la copia")
    assert cipher.decrypt_bytes(token) == b"contenido de la copia"
    corrupted = bytearray(token)
    corrupted[-1] ^= 0xFF
    with pytest.raises(ConfigurationError):
        cipher.decrypt_bytes(bytes(corrupted))


def test_seal_falso_marca_en_el_manifiesto_pero_no_cifra() -> None:
    manifest = _manifest(encrypted=False)
    sealed = seal_backup(pack_backup(_FILES, manifest), encrypt=False)
    assert is_encrypted(sealed) is False
    verification = verify_backup(sealed)
    assert verification.ok is True
    assert verification.manifest is not None
    assert verification.manifest.scope == SCOPE_STORY


def test_unpack_rechaza_version_de_formato_no_soportada() -> None:
    """Una copia de un formato más nuevo se rechaza con un error explícito.

    La compatibilidad entre versiones se controla por el campo
    ``backup_format_version`` del manifiesto (Fase 10.3): una instalación solo
    restaura copias cuya versión de formato conoce.
    """
    future = replace(_manifest(encrypted=False), backup_format_version=999)
    archive = pack_backup(_FILES, future)
    with pytest.raises(BackupIntegrityError) as excinfo:
        unpack_backup(archive)
    assert excinfo.value.details["copia"] == 999


def test_manifest_registra_la_revision_de_esquema() -> None:
    """El manifiesto conserva la revisión de esquema para trazabilidad (10.3)."""
    manifest = _manifest(schema_revision="node_0006")
    assert manifest.schema_revision == "node_0006"
    recovered, _ = unpack_backup(pack_backup(_FILES, manifest))
    assert recovered.schema_revision == "node_0006"
