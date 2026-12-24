"""Pruebas de seguridad de aplicación y privacidad de logs (Fase 10.1 y 10.2).

Verifica controles técnicos, no declaraciones: cabeceras de seguridad en todas
las respuestas, ocultación de la versión del servidor, rechazo del arranque al
exponer el servicio fuera de loopback sin autenticación, y la redacción de
credenciales y contenido narrativo en los logs técnicos.
"""

from __future__ import annotations

import io
import logging

import pytest
from app.api.middleware import SECURITY_HEADERS, SERVER_HEADER_VALUE
from app.core.config import Settings
from app.core.exceptions import ConfigurationError
from app.core.logging.config import JsonFormatter
from app.core.security.redaction import REDACTED, redact_value, safe_dsn, truncate_text
from app.main import enforce_network_exposure_policy

_API = "/api/v1"


# --- 10.1 Cabeceras de seguridad y exposición de red -----------------------


def test_cabeceras_de_seguridad_en_respuestas(client) -> None:
    """Toda respuesta incluye las cabeceras de seguridad mínimas (Fase 10.1)."""
    response = client.get(f"{_API}/health")
    for header, value in SECURITY_HEADERS.items():
        assert response.headers.get(header) == value


def test_cabecera_server_no_revela_el_servidor(client) -> None:
    """La cabecera ``Server`` no filtra la versión del servidor ASGI."""
    response = client.get(f"{_API}/health")
    assert response.headers.get("Server") == SERVER_HEADER_VALUE
    assert "uvicorn" not in response.headers.get("Server", "").lower()


def test_cabeceras_de_seguridad_tambien_en_errores(client) -> None:
    """Las cabeceras de seguridad también acompañan a las respuestas de error."""
    response = client.get(f"{_API}/no-existe")
    assert response.status_code == 404
    assert response.headers.get("X-Content-Type-Options") == "nosniff"


def test_politica_de_exposicion_permanece_en_loopback() -> None:
    """Escuchar en loopback sin token es válido (no lanza)."""
    enforce_network_exposure_policy(Settings(host="127.0.0.1", owner_token=""))


def test_politica_de_exposicion_rechaza_red_sin_token() -> None:
    """Exponer el servicio a la red sin token de propietario impide arrancar."""
    with pytest.raises(ConfigurationError) as excinfo:
        enforce_network_exposure_policy(Settings(host="0.0.0.0", owner_token=""))
    assert excinfo.value.details["setting"] == "OPENBUM_OWNER_TOKEN"


def test_politica_de_exposicion_admite_red_con_token() -> None:
    """Con token de propietario, escuchar fuera de loopback solo advierte."""
    enforce_network_exposure_policy(Settings(host="0.0.0.0", owner_token="secreto"))


# --- 10.2 Redacción de credenciales y contenido en logs --------------------


def test_redacta_claves_sensibles() -> None:
    """Las claves de credencial se sustituyen por un marcador."""
    for key in ("password", "api_key", "authorization", "owner_token"):
        assert redact_value(key, "valor-real") == REDACTED


def test_redacta_contenido_narrativo() -> None:
    """El contenido narrativo se describe por tamaño, nunca en claro."""
    assert redact_value("prompt", "abcdefghij") == "<redactado: 10 caracteres>"
    assert redact_value("manuscript", "texto") == "<redactado: 5 caracteres>"
    assert redact_value("messages", [1, 2, 3]) == "<redactado: 3 elementos>"


def test_trunca_texto_largo() -> None:
    """Las cadenas largas se truncan para no volcar contenido en logs."""
    rendered = truncate_text("x" * 600)
    assert rendered.endswith("(+88 caracteres)")


def test_safe_dsn_oculta_la_contrasena() -> None:
    """El DSN para logs no incluye la contraseña."""
    rendered = safe_dsn("postgresql+asyncpg://openbum:s3cr3t@db:5432/openbum_control")
    assert "s3cr3t" not in rendered
    assert "***" in rendered


def test_el_logging_no_escribe_contenido_ni_credenciales() -> None:
    """El formateador de logs redacta contenido narrativo y credenciales."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("openbum.test_privacidad")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False

    logger.info(
        "petición procesada",
        extra={
            "prompt": "Escribe un final alternativo para la escena 3",
            "password": "credencial-secreta",
            "story_id": "018f2c00-0000-7000-8000-000000000000",
        },
    )

    output = stream.getvalue()
    assert "final alternativo" not in output
    assert "credencial-secreta" not in output
    assert "<redactado" in output
    assert "018f2c00-0000-7000-8000-000000000000" in output
