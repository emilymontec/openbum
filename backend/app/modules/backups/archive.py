"""Formato de copia de seguridad: manifiesto, empaquetado, cifrado e integridad.

Una copia es un ``tar.gz`` determinista con un ``manifest.json`` (metadatos y
checksum del contenido) y los archivos bajo el prefijo ``payload/``. El
``tar.gz`` se cifra siempre con AES-256-GCM reutilizando la clave maestra
(``OPENBUM_SECRET_KEY``, ADR-0005) salvo que el operador lo desactive
explícitamente; el manifiesto deja constancia de si el artefacto va cifrado.

El checksum cubre el conjunto de archivos (rutas + contenido), no el contenedor
comprimido, para que la verificación no dependa de la versión de ``gzip``: así
una copia se puede verificar aunque se reempaquete. Es una función pura y no
toca base de datos ni disco, por lo que se prueba sin PostgreSQL.
"""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from app.core.exceptions import AppError, ValidationError

BACKUP_FORMAT_VERSION = 1
MANIFEST_NAME = "manifest.json"
PAYLOAD_PREFIX = "payload/"
CHECKSUM_ALG = "sha256"
SCOPE_FULL = "full"
SCOPE_STORY = "story"


class BackupIntegrityError(ValidationError):
    """La copia está corrupta, fue manipulada o su formato no es reconocible."""

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message, details=details)


@dataclass(frozen=True, slots=True)
class BackupManifest:
    """Metadatos que describen una copia de seguridad."""

    backup_format_version: int
    app_version: str
    scope: str
    story_ids: list[str]
    schema_revision: str | None
    created_at: str
    file_count: int
    total_bytes: int
    payload_sha256: str
    checksum_alg: str
    encrypted: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> BackupManifest:
        try:
            story_ids_raw = data.get("story_ids", [])
            story_ids = (
                [str(item) for item in story_ids_raw]
                if isinstance(story_ids_raw, (list, tuple))
                else []
            )
            schema_revision = data.get("schema_revision")
            return cls(
                backup_format_version=int(str(data["backup_format_version"])),
                app_version=str(data["app_version"]),
                scope=str(data["scope"]),
                story_ids=story_ids,
                schema_revision=str(schema_revision) if schema_revision is not None else None,
                created_at=str(data["created_at"]),
                file_count=int(str(data["file_count"])),
                total_bytes=int(str(data["total_bytes"])),
                payload_sha256=str(data["payload_sha256"]),
                checksum_alg=str(data.get("checksum_alg", CHECKSUM_ALG)),
                encrypted=bool(data["encrypted"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise BackupIntegrityError(
                "El manifiesto de la copia no tiene el formato esperado",
                details={"error": str(exc)[:200]},
            ) from exc


@dataclass(frozen=True, slots=True)
class BackupVerification:
    """Resultado de verificar una copia de seguridad."""

    ok: bool
    manifest: BackupManifest | None
    reason: str | None = None


def compute_payload_checksum(files: Mapping[str, bytes]) -> str:
    """Checksum determinista del conjunto de archivos (ruta + hash de contenido)."""
    hasher = hashlib.sha256()
    for path in sorted(files):
        hasher.update(path.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(hashlib.sha256(files[path]).digest())
    return hasher.hexdigest()


def build_manifest(
    files: Mapping[str, bytes],
    *,
    app_version: str,
    scope: str,
    story_ids: list[str],
    schema_revision: str | None,
    encrypted: bool,
    created_at: datetime | None = None,
) -> BackupManifest:
    """Construye el manifiesto de una copia a partir de sus archivos."""
    if scope not in (SCOPE_FULL, SCOPE_STORY):
        raise ValidationError(
            "Alcance de copia no soportado",
            details={"scope": scope, "permitidos": [SCOPE_FULL, SCOPE_STORY]},
        )
    moment = created_at or datetime.now(UTC)
    total = sum(len(content) for content in files.values())
    return BackupManifest(
        backup_format_version=BACKUP_FORMAT_VERSION,
        app_version=app_version,
        scope=scope,
        story_ids=sorted(story_ids),
        schema_revision=schema_revision,
        created_at=moment.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        file_count=len(files),
        total_bytes=total,
        payload_sha256=compute_payload_checksum(files),
        checksum_alg=CHECKSUM_ALG,
        encrypted=encrypted,
    )


def _add_bytes(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name=name)
    info.size = len(data)
    # ``mtime`` fijo: el empaquetado es reproducible para el mismo contenido.
    info.mtime = 0
    tar.addfile(info, io.BytesIO(data))


def pack_backup(files: Mapping[str, bytes], manifest: BackupManifest) -> bytes:
    """Empaqueta los archivos y el manifiesto en un ``tar.gz`` (sin cifrar)."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        manifest_bytes = json.dumps(
            manifest.to_dict(), ensure_ascii=False, sort_keys=True, indent=2
        ).encode("utf-8")
        _add_bytes(tar, MANIFEST_NAME, manifest_bytes)
        for path in sorted(files):
            _add_bytes(tar, f"{PAYLOAD_PREFIX}{path}", files[path])
    return buffer.getvalue()


def _read_tar(archive: bytes) -> tuple[BackupManifest, dict[str, bytes]]:
    files: dict[str, bytes] = {}
    manifest: BackupManifest | None = None
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            for member in tar.getmembers():
                if not member.isfile():
                    continue
                extracted = tar.extractfile(member)
                if extracted is None:
                    continue
                data = extracted.read()
                if member.name == MANIFEST_NAME:
                    manifest = BackupManifest.from_dict(json.loads(data.decode("utf-8")))
                elif member.name.startswith(PAYLOAD_PREFIX):
                    files[member.name[len(PAYLOAD_PREFIX) :]] = data
    except tarfile.TarError as exc:
        raise BackupIntegrityError(
            "La copia no es un archivo comprimido válido",
            details={"error": str(exc)[:200]},
        ) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise BackupIntegrityError(
            "El manifiesto de la copia no es legible",
            details={"error": str(exc)[:200]},
        ) from exc
    if manifest is None:
        raise BackupIntegrityError("La copia no contiene un manifiesto legible")
    return manifest, files


def unpack_backup(archive: bytes) -> tuple[BackupManifest, dict[str, bytes]]:
    """Lee un ``tar.gz`` de copia y devuelve su manifiesto y sus archivos."""
    manifest, files = _read_tar(archive)
    if manifest.backup_format_version != BACKUP_FORMAT_VERSION:
        raise BackupIntegrityError(
            "Versión de formato de copia no soportada por esta instalación",
            details={
                "copia": manifest.backup_format_version,
                "soportada": BACKUP_FORMAT_VERSION,
            },
        )
    actual = compute_payload_checksum(files)
    if actual != manifest.payload_sha256:
        raise BackupIntegrityError(
            "El contenido de la copia no coincide con su checksum",
            details={"esperado": manifest.payload_sha256, "obtenido": actual},
        )
    return manifest, files


# --- Cifrado del artefacto ---------------------------------------------------

_PLAINTEXT_MAGIC = b"OBB1"


def is_encrypted(data: bytes) -> bool:
    """Indica si los bytes de una copia están cifrados (por su cabecera)."""
    return data.startswith(b"OBK1")


def seal_backup(archive: bytes, *, encrypt: bool) -> bytes:
    """Cifra (o marca como texto cuando ``encrypt`` es falso) una copia empaquetada."""
    if not encrypt:
        return _PLAINTEXT_MAGIC + archive
    from app.core.security.crypto import get_cipher

    return get_cipher().encrypt_bytes(archive)


def open_backup(data: bytes, *, encrypted: bool) -> bytes:
    """Descifra o desmarca una copia empaquetada."""
    if not encrypted:
        if not data.startswith(_PLAINTEXT_MAGIC):
            raise BackupIntegrityError("Copia sin cifrar con cabecera inválida")
        return data[len(_PLAINTEXT_MAGIC) :]
    from app.core.security.crypto import get_cipher

    return get_cipher().decrypt_bytes(data)


def verify_backup(data: bytes) -> BackupVerification:
    """Verifica integridad y formato de una copia a partir de sus bytes.

    Detecta por la cabecera si el artefacto va cifrado, lo descifra si procede y
    recompone el checksum del contenido. Nunca registra contenido narrativo:
    solo devuelve el veredicto y el manifiesto.
    """
    try:
        encrypted = is_encrypted(data)
        archive = open_backup(data, encrypted=encrypted)
        manifest, _files = unpack_backup(archive)
    except AppError as exc:
        return BackupVerification(ok=False, manifest=None, reason=exc.message)
    return BackupVerification(ok=True, manifest=manifest)


__all__ = [
    "BACKUP_FORMAT_VERSION",
    "CHECKSUM_ALG",
    "MANIFEST_NAME",
    "PAYLOAD_PREFIX",
    "SCOPE_FULL",
    "SCOPE_STORY",
    "BackupIntegrityError",
    "BackupManifest",
    "BackupVerification",
    "build_manifest",
    "compute_payload_checksum",
    "is_encrypted",
    "open_backup",
    "pack_backup",
    "seal_backup",
    "unpack_backup",
    "verify_backup",
]
