"""Hash y verificación de contraseñas de cuenta (Fase 12).

Usa ``hashlib.scrypt`` (biblioteca estándar) para no añadir dependencias y
mantener la instalación reproducible. El formato almacenado es::

    scrypt$<n>$<r>$<p>$<salt_b64>$<hash_b64>

Nunca se guarda ni se registra la contraseña en claro.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

#: Parámetros de scrypt. ``n`` debe ser potencia de dos.
_N = 2**14
_R = 8
_P = 1
_DKLEN = 32
_SALT_BYTES = 16

_PREFIX = "scrypt"
_MAX_MEMORY = 64 * 1024 * 1024


def hash_password(password: str) -> str:
    """Devuelve el hash almacenable de una contraseña."""
    if not password:
        raise ValueError("La contraseña no puede estar vacía")
    salt = secrets.token_bytes(_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_N,
        r=_R,
        p=_P,
        dklen=_DKLEN,
        maxmem=_MAX_MEMORY,
    )
    return "$".join(
        (
            _PREFIX,
            str(_N),
            str(_R),
            str(_P),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(derived).decode("ascii"),
        )
    )


def verify_password(password: str, stored: str) -> bool:
    """Comprueba una contraseña contra su hash almacenado.

    Devuelve ``False`` (sin lanzar) si el hash almacenado no tiene el formato
    esperado, para no filtrar detalles por diferencias de comportamiento.
    """
    if not password or not stored:
        return False
    parts = stored.split("$")
    if len(parts) != 6 or parts[0] != _PREFIX:
        return False
    try:
        n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
        salt = base64.b64decode(parts[4].encode("ascii"))
        expected = base64.b64decode(parts[5].encode("ascii"))
    except (ValueError, TypeError):
        return False
    try:
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
            maxmem=_MAX_MEMORY,
        )
    except (ValueError, OverflowError):
        return False
    return hmac.compare_digest(derived, expected)


__all__ = ["hash_password", "verify_password"]
