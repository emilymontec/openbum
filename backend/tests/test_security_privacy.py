"""Pruebas de seguridad y privacidad (Fase 11.6).

Complementa ``test_security.py`` (que ya cubre cabeceras de seguridad, la
política de exposición de red y la redacción de contenido en logs) verificando
los puntos restantes del bloque 11.6:

1. El servicio no se expone a la red por defecto.
2. Protección de claves (cifrado en reposo, obligatoriedad de la clave maestra).
3. Inspección de logs (los DSN con credenciales nunca llegan a un log).
4. No se envía contexto al proveedor sin autorización (el adaptador no se invoca).
5. Archivos inválidos o maliciosos (claves de almacenamiento hostiles).
6. Restauración de una copia cifrada.
7. Revisión de dependencias (versiones mínimas fijadas y pisos de seguridad).
8. Permisos de archivos locales.

Los puntos ya cubiertos por la Fase 9/10 no se repiten: se enlazan en cada
sección con el archivo que los contiene.
"""

from __future__ import annotations

import base64
import os
import re
import tomllib
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.core.config import Settings
from app.core.exceptions import (
    ConfigurationError,
    RemoteConsentRequiredError,
    RemoteDisabledError,
)
from app.core.security.crypto import SecretCipher
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.modules.ai import gateway as gateway_module
from app.modules.ai.gateway import AiGateway, ResolvedModel
from app.modules.ai.registry import connection_has_key, encrypt_api_key
from app.modules.ai.types import ChatMessage
from app.modules.attachments.blob_store import LocalFilesystemBlobStore
from app.modules.backups.archive import (
    SCOPE_STORY,
    build_manifest,
    is_encrypted,
    open_backup,
    pack_backup,
    seal_backup,
    unpack_backup,
)
from app.modules.backups.store import LocalFilesystemBackupStore

_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _b64(raw: bytes) -> str:
    """Codifica 32 bytes como clave maestra en base64 urlsafe."""
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _connection(
    *,
    is_local: bool = False,
    consent: bool = False,
    provider: str = "openai_compatible",
) -> ModelConnection:
    """Conexión de prueba sin base de datos."""
    return ModelConnection(
        name=f"conn-{uuid.uuid4().hex[:8]}",
        provider=provider,
        base_url="http://127.0.0.1:11434",
        is_local=is_local,
        enabled=True,
        remote_consent_granted=consent,
    )


def _entry() -> ModelRegistryEntry:
    """Modelo registrado de prueba sin base de datos."""
    return ModelRegistryEntry(
        connection_id=uuid.uuid4(),
        model_name="llama3",
        display_name="Llama 3",
        context_window=8192,
        enabled=True,
    )


def _resolved(connection: ModelConnection) -> ResolvedModel:
    return ResolvedModel.from_records(_entry(), connection)


# --- 11.6.1 El servicio no se expone a la red por defecto ------------------
# La política de exposición (rechazo al arrancar fuera de loopback sin token) se
# verifica en ``test_security.py``; aquí se comprueba el propio valor por defecto.


def test_el_host_por_defecto_es_loopback() -> None:
    """El valor por defecto de ``OPENBUM_HOST`` no expone el servicio a la red."""
    host_por_defecto = Settings.model_fields["host"].default
    assert host_por_defecto == "127.0.0.1"


def test_la_autenticacion_esta_desactivada_solo_sin_token() -> None:
    """Sin token de propietario la autenticación queda desactivada (uso local)."""
    assert Settings(owner_token="").auth_enabled is False
    assert Settings(owner_token="secreto").auth_enabled is True


# --- 11.6.2 Protección de claves -------------------------------------------


def test_el_texto_cifrado_no_revela_el_secreto() -> None:
    """Un secreto cifrado no contiene su texto plano y se descifra con la clave."""
    cipher = SecretCipher.from_key_b64(_b64(b"\x01" * 32))
    token = cipher.encrypt("credencial-super-secreta")
    assert "credencial-super-secreta" not in token
    assert token.startswith("v1:")
    assert cipher.decrypt(token) == "credencial-super-secreta"


def test_la_clave_maestra_es_obligatoria() -> None:
    """Sin clave maestra, cifrar falla con un error explícito (nada silencioso)."""
    with pytest.raises(ConfigurationError) as excinfo:
        SecretCipher.from_settings(Settings(secret_key=""))
    assert excinfo.value.details["setting"] == "OPENBUM_SECRET_KEY"


def test_la_clave_maestra_debe_tener_32_bytes() -> None:
    """Una clave de longitud incorrecta se rechaza al construir el cifrador."""
    with pytest.raises(ConfigurationError) as excinfo:
        SecretCipher.from_key_b64(_b64(b"demasiado-corta"))
    assert excinfo.value.details["setting"] == "OPENBUM_SECRET_KEY"


def test_otra_clave_no_puede_descifrar() -> None:
    """Un secreto cifrado con una clave no se descifra con otra distinta."""
    token = SecretCipher.from_key_b64(_b64(b"\x01" * 32)).encrypt("secreto")
    with pytest.raises(ConfigurationError):
        SecretCipher.from_key_b64(_b64(b"\x02" * 32)).decrypt(token)


def test_la_credencial_almacenada_no_se_expone() -> None:
    """La credencial se guarda cifrada y solo se revela su presencia, nunca su valor."""
    connection = _connection(is_local=False, consent=True)
    connection.api_key_encrypted = encrypt_api_key("sk-credencial-real")
    assert connection_has_key(connection) is True
    assert "sk-credencial-real" not in (connection.api_key_encrypted or "")


def test_los_metadatos_del_modelo_no_incluyen_credenciales() -> None:
    """El descriptor público de un modelo no filtra la credencial de su conexión."""
    connection = _connection(is_local=False, consent=True)
    connection.api_key_encrypted = encrypt_api_key("sk-credencial-real")
    descripcion = str(_resolved(connection).describe())
    assert "api_key" not in descripcion
    assert "sk-credencial-real" not in descripcion


# --- 11.6.3 Inspección de logs ---------------------------------------------
# La redacción de campos y el truncado se verifican en ``test_security.py``; aquí
# se comprueba que el DSN que se registra para diagnóstico nunca lleva la
# contraseña en claro.


def test_el_dsn_registrado_no_filtra_la_contrasena() -> None:
    """El DSN apto para logs omite la credencial de la cadena de conexión."""
    settings = Settings(
        control_database_url="postgresql+asyncpg://openbum:p4ssw0rd@db:5432/openbum_control"
    )
    rendered = settings.redacted_control_database_url()
    assert "p4ssw0rd" not in rendered
    assert "***" in rendered


# --- 11.6.4 No se envía contexto sin autorización ---------------------------
# La lógica de consentimiento se prueba en ``test_ai_gateway.py``; aquí se
# comprueba la propiedad clave de privacidad: que el proveedor ni siquiera se
# invoque cuando falta autorización.


class _AdaptadorQueNoDebeInvocarse:
    """Adaptador que falla si el Gateway intenta enviar algo al proveedor."""

    def __init__(self) -> None:
        self.llamadas = 0

    async def chat(self, request: object) -> object:
        self.llamadas += 1
        raise AssertionError("se envió contexto al proveedor sin autorización")


async def test_modelo_remoto_sin_consentimiento_no_envia_contexto(monkeypatch) -> None:
    """Sin consentimiento explícito, el proveedor remoto nunca recibe el contexto."""
    adaptador = _AdaptadorQueNoDebeInvocarse()
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adaptador)
    model = _resolved(_connection(is_local=False, consent=False))
    gateway = AiGateway(Settings(ai_allow_remote=True))

    with pytest.raises(RemoteConsentRequiredError):
        await gateway.chat(model, [ChatMessage(role="user", content="contenido privado")])
    assert adaptador.llamadas == 0


async def test_conexiones_remotas_desactivadas_no_envian_contexto(monkeypatch) -> None:
    """Con las conexiones remotas desactivadas, el contexto no sale del entorno."""
    adaptador = _AdaptadorQueNoDebeInvocarse()
    monkeypatch.setattr(gateway_module, "build_adapter", lambda config: adaptador)
    model = _resolved(_connection(is_local=False, consent=True))
    gateway = AiGateway(Settings(ai_allow_remote=False))

    with pytest.raises(RemoteDisabledError):
        await gateway.chat(model, [ChatMessage(role="user", content="contenido privado")])
    assert adaptador.llamadas == 0


# --- 11.6.5 Archivos inválidos o maliciosos --------------------------------
# El rechazo de ejecutables y zips corruptos se verifica en
# ``test_attachment_processing.py``; la contención de claves de almacenamiento,
# en ``test_attachment_blob_store.py`` y ``test_backup_store.py``. Aquí se
# refuerza con claves hostiles (rutas absolutas y con ``..``) sobre el almacén de
# adjuntos, incluido el borrado.


@pytest.mark.parametrize(
    ("clave", "relativo_esperado"),
    [
        ("/etc/passwd", ("etc", "passwd")),
        ("..\\..\\fuera.txt", ("fuera.txt",)),
    ],
)
def test_claves_hostiles_no_escapan_del_directorio_base(tmp_path, clave, relativo_esperado) -> None:
    """Una clave con ruta absoluta o ``..`` nunca escribe fuera del directorio base."""
    base = tmp_path / "blobs"
    store = LocalFilesystemBlobStore(base)
    store.put(clave, b"x")

    destino = base.joinpath(*relativo_esperado)
    assert destino.is_file()
    assert destino.read_bytes() == b"x"


def test_borrado_con_clave_hostil_no_elimina_archivos_externos(tmp_path) -> None:
    """Una clave de borrado con ``..`` no puede eliminar nada fuera del directorio base."""
    externo = tmp_path / "importante.txt"
    externo.write_bytes(b"no borrar")
    store = LocalFilesystemBlobStore(tmp_path / "blobs")

    store.delete("../../importante.txt")
    assert externo.is_file()


# --- 11.6.6 Restauración de una copia cifrada ------------------------------
# El ciclo completo contra PostgreSQL se verifica en ``test_backup_integration.py``
# (marcado ``integration``). Aquí se comprueba el recorrido de una copia cifrada
# a nivel de formato: sellar, abrir y desempaquetar recupera el contenido.


def test_restauracion_de_una_copia_cifrada_recupera_el_contenido() -> None:
    """Una copia cifrada se descifra y restaura conservando su contenido exacto."""
    files = {"story.json": b'{"title": "Una historia"}', "memory/entries.json": b"[]"}
    manifest = build_manifest(
        files,
        app_version="0.1.0",
        scope=SCOPE_STORY,
        story_ids=["11111111-1111-1111-1111-111111111111"],
        schema_revision="node_0006",
        encrypted=True,
        created_at=datetime(2026, 12, 24, tzinfo=UTC),
    )
    sealed = seal_backup(pack_backup(files, manifest), encrypt=True)
    assert is_encrypted(sealed) is True

    recovered_manifest, recovered_files = unpack_backup(open_backup(sealed, encrypted=True))
    assert recovered_files == files
    assert recovered_manifest.encrypted is True


# --- 11.6.7 Revisión de dependencias ---------------------------------------
# Verifica la política documentada en ``docs/security/seguridad.md`` §13: las
# dependencias directas fijan una versión mínima y las sensibles no quedan por
# debajo de un piso conocido.


def _dependencias_directas() -> list[str]:
    data = tomllib.loads((_BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    return list(data["project"]["dependencies"])


def _nombre_paquete(requisito: str) -> str:
    corte = re.search(r"[<>=!~\[; ]", requisito)
    return (requisito[: corte.start()] if corte else requisito).strip().lower()


def _piso_version(requisito: str) -> tuple[int, int] | None:
    match = re.search(r">=\s*(\d+)\.(\d+)", requisito)
    return (int(match.group(1)), int(match.group(2))) if match else None


#: Pisos mínimos de las dependencias sensibles (seguridad.md §13.1).
_MINIMOS_DE_SEGURIDAD: dict[str, tuple[int, int]] = {
    "fastapi": (0, 115),
    "sqlalchemy": (2, 0),
    "cryptography": (43, 0),
    "pydantic": (2, 9),
}


def test_las_dependencias_directas_fijan_un_piso_de_version() -> None:
    """Ninguna dependencia directa queda sin versión mínima o exacta."""
    sin_piso = [
        requisito
        for requisito in _dependencias_directas()
        if _piso_version(requisito) is None
        and "==" not in requisito
        and "~=" not in requisito
    ]
    assert sin_piso == [], f"dependencias sin versión mínima fijada: {sin_piso}"


def test_las_dependencias_sensibles_superan_el_minimo_de_seguridad() -> None:
    """Las dependencias sensibles declaran un piso igual o superior al documentado."""
    pisos = {
        _nombre_paquete(requisito): _piso_version(requisito)
        for requisito in _dependencias_directas()
    }
    for paquete, minimo in _MINIMOS_DE_SEGURIDAD.items():
        piso = pisos.get(paquete)
        assert piso is not None, f"{paquete} no declara versión mínima"
        assert piso >= minimo, f"{paquete} declara {piso}, por debajo del mínimo {minimo}"


# --- 11.6.8 Permisos de archivos locales -----------------------------------


def test_los_almacenes_locales_escriben_solo_en_su_directorio(tmp_path) -> None:
    """Tanto el almacén de adjuntos como el de copias confinan su contenido."""
    blob = LocalFilesystemBlobStore(tmp_path / "blobs")
    blob.put("stories/s1/a1", b"datos")
    copias = LocalFilesystemBackupStore(tmp_path / "backups")
    copias.put("2026/copia.obk", b"datos")

    for base in (tmp_path / "blobs", tmp_path / "backups"):
        archivos = [path for path in base.rglob("*") if path.is_file()]
        assert archivos
        assert all(base in path.parents for path in archivos)


@pytest.mark.skipif(os.name != "posix", reason="los bits de permiso POSIX no aplican en Windows")
def test_los_archivos_locales_no_son_escribibles_ni_ejecutables_por_otros(tmp_path) -> None:
    """En sistemas POSIX, los artefactos locales no son escribibles ni ejecutables."""
    blob = LocalFilesystemBlobStore(tmp_path / "blobs")
    blob.put("clave", b"datos")
    archivo = tmp_path / "blobs" / "clave"

    modo = archivo.stat().st_mode & 0o777
    assert not modo & 0o022, f"el archivo local es escribible por grupo/otros: {oct(modo)}"
    assert not modo & 0o111, f"el archivo local es ejecutable: {oct(modo)}"
