"""Redacción de datos sensibles para logs y errores.

Reglas del proyecto (ADR-0012, ``docs/security/seguridad.md`` §8): nunca se
registran credenciales, prompts ni manuscritos. Este módulo centraliza la
redacción para que ningún módulo escriba su propia lógica.
"""

from __future__ import annotations

import re
from typing import Any

REDACTED = "***"

_DSN_PASSWORD = re.compile(r"://([^:/@\s]+):([^@\s]*)@")

# Claves cuyo valor nunca debe aparecer.
_SENSITIVE_KEY = re.compile(
    r"(pass(word)?|secret|token|api[_-]?key|apikey|authorization|credential|"
    r"cookie|private[_-]?key|signature)",
    re.IGNORECASE,
)

# Claves cuyo valor es contenido narrativo del usuario.
_CONTENT_KEY = re.compile(
    r"^(content|text|body|prompt|manuscript|message|messages|summary|note|notes)$",
    re.IGNORECASE,
)

_MAX_TEXT_LENGTH = 512


def safe_dsn(dsn: str) -> str:
    """Devuelve un DSN sin contraseña, apto para logs."""
    return _DSN_PASSWORD.sub(r"://\1:***@", dsn)


def truncate_text(value: str, limit: int = _MAX_TEXT_LENGTH) -> str:
    """Trunca cadenas largas para evitar volcar contenido en los logs."""
    if len(value) <= limit:
        return value
    return f"{value[:limit]}…(+{len(value) - limit} caracteres)"


def redact_value(key: str, value: Any) -> Any:
    """Redacta un valor según su clave."""
    if _SENSITIVE_KEY.search(key):
        return REDACTED
    if _CONTENT_KEY.search(key):
        if isinstance(value, str):
            return f"<redactado: {len(value)} caracteres>"
        if isinstance(value, (list, tuple, dict)):
            return f"<redactado: {len(value)} elementos>"
        return REDACTED
    return _redact_any(value)


def _redact_any(value: Any) -> Any:
    if isinstance(value, dict):
        return redact_mapping(value)
    if isinstance(value, (list, tuple)):
        return [_redact_any(item) for item in value]
    if isinstance(value, str):
        return truncate_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return truncate_text(str(value))


def redact_mapping(data: dict[str, Any] | Any) -> dict[str, Any]:
    """Redacta un diccionario completo aplicando las reglas por clave."""
    if not isinstance(data, dict):
        return {"value": _redact_any(data)}
    return {str(key): redact_value(str(key), value) for key, value in data.items()}
