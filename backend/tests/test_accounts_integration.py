"""Pruebas de integración del sistema de cuentas contra PostgreSQL real (Fase 12).

Ejercitan de extremo a extremo el registro, el acceso, el cierre de sesión, la
recuperación de contraseña, el rechazo de credenciales inválidas, la cuota de uso
del AI Gateway y el aislamiento por cuenta de las Historias. Se omiten si no hay
Control Database (y, para el aislamiento, también un nodo narrativo) accesibles;
los casos equivalentes en la capa de lógica pura viven en ``test_accounts.py``.
"""

from __future__ import annotations

import re
import uuid

import pytest

pytestmark = pytest.mark.integration

_API = "/api/v1"
_PASSWORD = "secretopass1"


def _email() -> str:
    return f"cuenta-{uuid.uuid4().hex[:12]}@example.com"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client, *, email: str, password: str = _PASSWORD) -> dict:
    response = client.post(
        f"{_API}/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    return response.json()


class _CapturingSender:
    """Remitente que guarda los correos en vez de enviarlos."""

    def __init__(self) -> None:
        self.messages: list[object] = []

    async def send(self, message: object) -> None:
        self.messages.append(message)


def test_registro_abre_sesion_y_consulta_la_cuenta(control_client) -> None:
    """Caso 12.4.1: el registro devuelve un token y la cuenta de la sesión."""
    email = _email()
    session = _register(control_client, email=email)
    assert session["token"]
    assert session["token_type"] == "Bearer"
    assert session["account"]["email"] == email

    me = control_client.get(f"{_API}/auth/me", headers=_bearer(session["token"]))
    assert me.status_code == 200, me.text
    assert me.json()["email"] == email
    assert me.json()["is_active"] is True


def test_registro_duplicado_y_password_corta(control_client) -> None:
    """Caso 12.4.2: no se admiten correos repetidos ni contraseñas débiles."""
    email = _email()
    _register(control_client, email=email)

    duplicate = control_client.post(
        f"{_API}/auth/register", json={"email": email, "password": _PASSWORD}
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["error"]["code"] == "DUPLICATE_RESOURCE"

    short = control_client.post(
        f"{_API}/auth/register", json={"email": _email(), "password": "corta"}
    )
    assert short.status_code == 400, short.text
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_credenciales_incorrectas(control_client) -> None:
    """Caso 12.4.3: credenciales inválidas no revelan si la cuenta existe."""
    email = _email()
    _register(control_client, email=email)

    wrong = control_client.post(
        f"{_API}/auth/login", json={"email": email, "password": "otra-clave-123"}
    )
    assert wrong.status_code == 401, wrong.text
    assert wrong.json()["error"]["code"] == "UNAUTHENTICATED"

    unknown = control_client.post(
        f"{_API}/auth/login", json={"email": _email(), "password": _PASSWORD}
    )
    assert unknown.status_code == 401, unknown.text


def test_logout_revoca_la_sesion(control_client) -> None:
    """Caso 12.4.4: tras cerrar sesión, el token ya no sirve."""
    session = _register(control_client, email=_email())
    token = session["token"]

    logged_out = control_client.post(f"{_API}/auth/logout", headers=_bearer(token))
    assert logged_out.status_code == 200, logged_out.text

    me = control_client.get(f"{_API}/auth/me", headers=_bearer(token))
    assert me.status_code == 401, me.text


def test_recuperacion_de_contrasena(control_client, monkeypatch) -> None:
    """Caso 12.4.5: enlace de recuperación de un solo uso."""
    from app.api.services import account_service

    email = _email()
    _register(control_client, email=email)

    sender = _CapturingSender()
    monkeypatch.setattr(account_service, "get_email_sender", lambda: sender)

    requested = control_client.post(
        f"{_API}/auth/password-reset/request", json={"email": email}
    )
    assert requested.status_code == 200, requested.text
    assert len(sender.messages) == 1

    body = sender.messages[0].body  # type: ignore[attr-defined]
    match = re.search(r"token=([A-Za-z0-9_\-]+)", body)
    assert match is not None, body
    reset_token = match.group(1)

    nueva = "nueva-clave-456"
    confirmed = control_client.post(
        f"{_API}/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": nueva},
    )
    assert confirmed.status_code == 200, confirmed.text

    # La contraseña antigua deja de valer; la nueva funciona.
    assert (
        control_client.post(
            f"{_API}/auth/login", json={"email": email, "password": _PASSWORD}
        ).status_code
        == 401
    )
    assert (
        control_client.post(
            f"{_API}/auth/login", json={"email": email, "password": nueva}
        ).status_code
        == 200
    )

    # El token de recuperación ya se consumió.
    reuse = control_client.post(
        f"{_API}/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "otra-clave-789"},
    )
    assert reuse.status_code == 401, reuse.text


def test_token_de_sesion_invalido_es_rechazado(control_client) -> None:
    """Un token de sesión inventado no da acceso a la cuenta."""
    response = control_client.get(f"{_API}/auth/me", headers=_bearer("token-falso"))
    assert response.status_code == 401, response.text
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_cuota_ai_excedida_por_cuenta(control_client, monkeypatch) -> None:
    """Caso 12.4.6: la cuenta agotada recibe 429 en las operaciones facturables."""
    from app.api.services import account_service
    from app.core.config import get_settings

    token = _register(control_client, email=_email())["token"]
    enabled = get_settings().model_copy(
        update={"quota_enabled": True, "quota_ai_requests_per_period": 0}
    )
    monkeypatch.setattr(account_service, "get_settings", lambda: enabled)

    response = control_client.post(
        f"{_API}/ai/chat",
        headers=_bearer(token),
        json={
            "story_id": str(uuid.uuid4()),
            "conversation_id": str(uuid.uuid4()),
            "content": "hola",
        },
    )
    assert response.status_code == 429, response.text
    assert response.json()["error"]["code"] == "QUOTA_EXCEEDED"


def test_aislamiento_por_cuenta_entre_historias(storage_urls, storage_client) -> None:
    """Caso 12.4.7: una Historia de otra cuenta se trata como inexistente."""
    from sqlalchemy.engine import make_url

    _, node_url = storage_urls
    url = make_url(node_url)
    node_payload = {
        "name": f"nodo-cuentas-{uuid.uuid4().hex[:8]}",
        "provider": "postgres",
        "service_type": "self_hosted",
        "host": url.host or "127.0.0.1",
        "port": url.port or 5432,
        "database_name": url.database or "openbum_node",
        "username": url.username or "openbum",
        "password": url.password or "openbum",
        "ssl_mode": "prefer",
        "priority": 100,
    }
    created_node = storage_client.post(
        f"{_API}/nodes",
        json=node_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert created_node.status_code == 201, created_node.text
    node_id = created_node.json()["id"]
    assert storage_client.post(f"{_API}/nodes/{node_id}/setup").status_code == 200

    token_a = _register(storage_client, email=_email())["token"]
    token_b = _register(storage_client, email=_email())["token"]

    created = storage_client.post(
        f"{_API}/stories",
        json={"title": "Historia privada", "language": "es", "node_id": node_id},
        headers={"Idempotency-Key": str(uuid.uuid4()), **_bearer(token_a)},
    )
    assert created.status_code == 201, created.text
    story_id = created.json()["story"]["id"]

    # La cuenta B no ve ni la lista ni el detalle de la Historia de A.
    listed_b = storage_client.get(f"{_API}/stories", headers=_bearer(token_b))
    assert listed_b.status_code == 200, listed_b.text
    assert listed_b.json()["total"] == 0

    detail_b = storage_client.get(f"{_API}/stories/{story_id}", headers=_bearer(token_b))
    assert detail_b.status_code == 404, detail_b.text

    # La cuenta A sí la ve.
    listed_a = storage_client.get(f"{_API}/stories", headers=_bearer(token_a))
    assert listed_a.status_code == 200, listed_a.text
    assert any(item["id"] == story_id for item in listed_a.json()["items"])
