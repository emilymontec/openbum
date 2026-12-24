"""Cifrado de secretos en reposo.

AES-256-GCM con nonce aleatorio por valor y prefijo de versión de clave, según
ADR-0005. La clave maestra nunca reside en la base de datos.
"""

from __future__ import annotations

import base64
import binascii
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationError

_KEY_SIZE = 32
_NONCE_SIZE = 12
_VERSION_PREFIX = "v1:"
#: Cabecera binaria de los blob cifrados (copias de seguridad, Fase 10.3).
_BYTES_MAGIC = b"OBK1"


def _decode_key(value: str) -> bytes:
    """Decodifica y valida una clave maestra en base64 urlsafe."""
    candidate = value.strip()
    if not candidate:
        raise ConfigurationError(
            "OPENBUM_SECRET_KEY no está configurada. Genere una clave de 32 bytes "
            'en base64 con: python -c "import base64,os;'
            'print(base64.urlsafe_b64encode(os.urandom(32)).decode())"',
            details={"setting": "OPENBUM_SECRET_KEY"},
        )
    padded = candidate + "=" * (-len(candidate) % 4)
    try:
        key = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise ConfigurationError(
            "OPENBUM_SECRET_KEY no es un valor base64 urlsafe válido",
            details={"setting": "OPENBUM_SECRET_KEY"},
        ) from exc
    if len(key) != _KEY_SIZE:
        raise ConfigurationError(
            "OPENBUM_SECRET_KEY debe tener exactamente 32 bytes",
            details={"setting": "OPENBUM_SECRET_KEY", "bytes": len(key)},
        )
    return key


class SecretCipher:
    """Cifra y descifra secretos con AES-256-GCM."""

    def __init__(self, key: bytes) -> None:
        if len(key) != _KEY_SIZE:
            raise ConfigurationError("La clave de cifrado debe tener 32 bytes")
        self._aead = AESGCM(key)

    @classmethod
    def from_key_b64(cls, value: str) -> SecretCipher:
        """Construye el cifrador a partir de una clave en base64 urlsafe."""
        return cls(_decode_key(value))

    @classmethod
    def from_settings(cls, settings: Settings) -> SecretCipher:
        """Construye el cifrador a partir de la configuración."""
        return cls.from_key_b64(settings.secret_key)

    def encrypt(self, plaintext: str) -> str:
        """Cifra un texto y devuelve un token versionado en base64 urlsafe."""
        nonce = os.urandom(_NONCE_SIZE)
        ciphertext = self._aead.encrypt(nonce, plaintext.encode("utf-8"), None)
        payload = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
        return f"{_VERSION_PREFIX}{payload}"

    def decrypt(self, token: str) -> str:
        """Descifra un token producido por :meth:`encrypt`."""
        if not token.startswith(_VERSION_PREFIX):
            raise ConfigurationError(
                "Formato de secreto no soportado",
                details={"prefix": token[:8]},
            )
        encoded = token[len(_VERSION_PREFIX) :]
        try:
            raw = base64.urlsafe_b64decode(encoded.encode("ascii"))
        except (binascii.Error, ValueError) as exc:
            raise ConfigurationError("Secreto cifrado con formato inválido") from exc
        if len(raw) <= _NONCE_SIZE:
            raise ConfigurationError("Secreto cifrado incompleto")
        nonce, ciphertext = raw[:_NONCE_SIZE], raw[_NONCE_SIZE:]
        try:
            return self._aead.decrypt(nonce, ciphertext, None).decode("utf-8")
        except InvalidTag as exc:
            raise ConfigurationError(
                "No se pudo descifrar el secreto: la clave maestra es incorrecta "
                "o el dato está corrupto"
            ) from exc

    def encrypt_bytes(self, data: bytes) -> bytes:
        """Cifra bytes arbitrarios (p. ej. una copia de seguridad, Fase 10.3).

        Formato binario: ``b"OBK1" + nonce(12) + ciphertext``. AES-256-GCM
        autentica el contenido: cualquier manipulación o truncamiento se
        detecta al descifrar (sección 10.3, integridad de las copias).
        """
        nonce = os.urandom(_NONCE_SIZE)
        ciphertext = self._aead.encrypt(nonce, data, None)
        return _BYTES_MAGIC + nonce + ciphertext

    def decrypt_bytes(self, token: bytes) -> bytes:
        """Descifra bytes producidos por :meth:`encrypt_bytes`."""
        if not token.startswith(_BYTES_MAGIC):
            raise ConfigurationError(
                "Formato de copia cifrada no soportado",
                details={"magic_bytes": len(token)},
            )
        raw = token[len(_BYTES_MAGIC) :]
        if len(raw) <= _NONCE_SIZE:
            raise ConfigurationError("Copia cifrada incompleta")
        nonce, ciphertext = raw[:_NONCE_SIZE], raw[_NONCE_SIZE:]
        try:
            return self._aead.decrypt(nonce, ciphertext, None)
        except InvalidTag as exc:
            raise ConfigurationError(
                "No se pudo descifrar la copia: la clave maestra es incorrecta "
                "o el contenido está corrupto o manipulado"
            ) from exc


@lru_cache(maxsize=1)
def get_cipher() -> SecretCipher:
    """Devuelve el cifrador configurado (cacheado)."""
    return SecretCipher.from_settings(get_settings())


def reset_cipher_cache() -> None:
    """Invalida la caché del cifrador (usado en pruebas)."""
    get_cipher.cache_clear()


def validate_secret_key() -> None:
    """Valida la clave maestra al arrancar; falla con un error explícito."""
    SecretCipher.from_settings(get_settings())
