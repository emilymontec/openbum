"""Generación y hash de tokens opacos (sesiones y recuperación, Fase 12).

Los tokens se entregan al cliente pero solo su hash SHA-256 se guarda en la
Control Database (ADR-0022): una fuga de la base no permite reutilizarlos.
"""

from __future__ import annotations

import hashlib
import secrets

#: Longitud de los tokens opacos entregados al cliente (bytes aleatorios).
_TOKEN_BYTES = 32


def generate_token() -> str:
    """Genera un token opaco impredecible, apto para URL y cabeceras."""
    return secrets.token_urlsafe(_TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Devuelve el hash SHA-256 (hex, 64 caracteres) usado para almacenar."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


__all__ = ["generate_token", "hash_token"]
