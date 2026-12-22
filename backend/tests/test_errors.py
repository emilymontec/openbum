"""Pruebas del contrato de errores y del middleware transversal (contrato §1-2)."""

from __future__ import annotations

import uuid

from app.core.exceptions import build_error_payload
from app.core.exceptions.codes import ErrorCode

_API = "/api/v1"


def test_sobre_de_error_normalizado(client) -> None:
    """El manejador global produce ``{error:{code,message,details,request_id}}``."""
    payload = build_error_payload(
        ErrorCode.NOT_FOUND, "no existe", request_id="abc", details={"k": "v"}
    )
    assert set(payload) == {"error"}
    error = payload["error"]
    assert set(error) == {"code", "message", "details", "request_id"}
    assert error["code"] == "NOT_FOUND"
    assert error["message"] == "no existe"
    assert error["details"] == {"k": "v"}
    assert error["request_id"] == "abc"


def test_ruta_inexistente_devuelve_sobre_de_error(client) -> None:
    """Una ruta inexistente responde con el sobre normalizado."""
    response = client.get(f"{_API}/no-existe")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert "request_id" in body["error"]


def test_eco_de_x_request_id_entrante(client) -> None:
    """El ``X-Request-Id`` entrante se propaga en la respuesta (contrato §1)."""
    response = client.get(f"{_API}/health", headers={"X-Request-Id": "correlacion-123"})
    assert response.headers["X-Request-Id"] == "correlacion-123"


def test_x_request_id_aparece_en_errores(client) -> None:
    """El identificador generado se refleja en el cuerpo del error."""
    response = client.get(f"{_API}/no-existe", headers={"X-Request-Id": "err-777"})
    assert response.status_code == 404
    assert response.json()["error"]["request_id"] == "err-777"


def test_idempotency_key_obligatoria(client) -> None:
    """``POST /stories`` exige ``Idempotency-Key`` (contrato §1)."""
    response = client.post(f"{_API}/stories", json={"title": "Sin clave"})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"] == {"header": "Idempotency-Key"}


def test_confirmacion_destructiva_obligatoria(client) -> None:
    """``DELETE /stories/{id}`` exige ``?confirm=true`` (contrato §1)."""
    response = client.delete(f"{_API}/stories/{uuid.uuid4()}")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "CONFIRMATION_REQUIRED"
    assert error["details"] == {"query": "confirm=true"}


def test_cuerpo_demasiado_grande(client) -> None:
    """Un cuerpo mayor que ``OPENBUM_MAX_REQUEST_BODY_BYTES`` responde 413."""
    # El conftest fija OPENBUM_MAX_REQUEST_BODY_BYTES=2048.
    oversized = {"title": "x" * 3000}
    response = client.post(
        f"{_API}/stories",
        json=oversized,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert response.status_code == 413
    error = response.json()["error"]
    assert error["code"] == "PAYLOAD_TOO_LARGE"
    assert error["details"]["max_bytes"] == 2048


def test_validacion_de_cuerpo_detalla_campos(client) -> None:
    """Un cuerpo inválido devuelve ``VALIDATION_ERROR`` con el campo señalado."""
    response = client.post(
        f"{_API}/stories",
        json={"description": "sin título"},
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    locations = {field["location"] for field in error["details"]["fields"]}
    assert any("title" in location for location in locations)
