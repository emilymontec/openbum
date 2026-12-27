"""Pruebas del sistema de cuentas en la capa de lógica pura (Fase 12, ADR-0022).

Cubren, sin base de datos, las piezas del sistema de cuentas: hash de
contraseñas, tokens opacos, identidad de la petición (``Principal``), validación
de los esquemas públicos, los flujos del servicio de cuentas (registro, acceso,
sesión, recuperación y cuota) con los repositorios sustituidos por dobles, y la
selección del remitente de correo. Los casos equivalentes end-to-end viven en
``test_accounts_integration.py`` (marcado ``integration``).
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import cast

import pytest
from app.api.schemas.auth import LoginInput, PasswordResetConfirmInput, RegisterInput
from app.api.services import account_service
from app.core.config import Settings
from app.core.exceptions import (
    DuplicateResourceError,
    ForbiddenError,
    QuotaExceededError,
    UnauthenticatedError,
    ValidationError,
)
from app.core.security.passwords import hash_password, verify_password
from app.core.security.principal import (
    Principal,
    get_current_principal,
    reset_current_principal,
    set_current_principal,
)
from app.core.security.tokens import generate_token, hash_token
from app.database.control_db.models import Owner, OwnerSession, PasswordResetToken, UsageCounter
from app.database.repositories import accounts as accounts_repo
from app.modules.email import (
    ConsoleEmailSender,
    EmailMessage,
    SmtpEmailSender,
    build_email_sender,
)
from app.shared.utils import new_uuid, utc_now
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.ext.asyncio import AsyncSession

# --- Dobles de prueba -------------------------------------------------------


class _FakeSession:
    """Sesión mínima que registra cuántas veces se confirma la transacción."""

    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


class _CapturingEmailSender:
    """Remitente de prueba que guarda los mensajes en lugar de enviarlos."""

    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        self.messages.append(message)


def _settings(**overrides: object) -> SimpleNamespace:
    """Configuración mínima que consumen los servicios de cuentas."""
    base: dict[str, object] = {
        "accounts_enabled": True,
        "auth_min_password_length": 8,
        "auth_session_ttl_hours": 720,
        "auth_reset_token_ttl_minutes": 30,
        "frontend_base_url": "http://localhost:5173",
        "quota_enabled": False,
        "quota_ai_requests_per_period": 1000,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _owner(*, email: str = "ana@example.com", is_active: bool = True) -> Owner:
    return Owner(
        id=new_uuid(),
        display_name="Ana",
        email=email,
        password_hash=hash_password("secreto123"),
        is_active=is_active,
    )


def _session_row(owner_id: uuid.UUID, token: str, *, hours: int = 1) -> OwnerSession:
    return OwnerSession(
        owner_id=owner_id,
        token_hash=hash_token(token),
        expires_at=utc_now() + timedelta(hours=hours),
    )


# --- Contraseñas ------------------------------------------------------------


def test_hash_password_no_guarda_la_contraseña_en_claro() -> None:
    stored = hash_password("secreto123")
    assert stored != "secreto123"
    assert stored.startswith("scrypt$")
    assert len(stored.split("$")) == 6


def test_verify_password_acepta_la_correcta_y_rechaza_la_erronea() -> None:
    stored = hash_password("secreto123")
    assert verify_password("secreto123", stored) is True
    assert verify_password("otra-cosa", stored) is False


def test_verify_password_rechaza_hash_con_formato_invalido() -> None:
    assert verify_password("secreto123", "") is False
    assert verify_password("secreto123", "no-es-un-hash") is False
    assert verify_password("secreto123", "scrypt$x$y$z") is False


# --- Tokens opacos ----------------------------------------------------------


def test_generate_token_es_unico_y_opaco() -> None:
    first, second = generate_token(), generate_token()
    assert first and second
    assert first != second


def test_hash_token_es_determinista_y_no_revela_el_token() -> None:
    token = generate_token()
    digest = hash_token(token)
    assert digest == hash_token(token)
    assert len(digest) == 64
    assert token not in digest


# --- Identidad de la petición (Principal) -----------------------------------


def test_principal_contexto_y_alcance_de_cuenta() -> None:
    anonymous = Principal(owner_id=None, is_admin=True, via="anonymous")
    assert anonymous.scoped_to_account is False

    token = set_current_principal(anonymous)
    try:
        assert get_current_principal() is anonymous
    finally:
        reset_current_principal(token)
    assert get_current_principal() is None

    account = Principal(owner_id=new_uuid(), is_admin=False, via="account")
    assert account.scoped_to_account is True


# --- Esquemas públicos ------------------------------------------------------


def test_register_input_rechaza_correo_sin_formato() -> None:
    with pytest.raises(PydanticValidationError):
        RegisterInput(email="sin-arroba", password="secreto123")


def test_login_input_acepta_credenciales_validas() -> None:
    payload = LoginInput(email="ana@example.com", password="secreto123")
    assert payload.email == "ana@example.com"


def test_password_reset_confirm_input_exige_token() -> None:
    with pytest.raises(PydanticValidationError):
        PasswordResetConfirmInput(token="corto", new_password="secreto123")


# --- Clave de periodo de la cuota -------------------------------------------


def test_period_key_usa_el_mes_natural() -> None:
    assert account_service.period_key(datetime(2026, 3, 15, tzinfo=UTC)) == "2026-03"
    assert account_service.period_key(datetime(2026, 12, 1, tzinfo=UTC)) == "2026-12"


# --- Registro ---------------------------------------------------------------


async def test_register_crea_cuenta_y_abre_sesion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())
    created: dict[str, object] = {}

    async def _by_email(_session: object, _email: str) -> None:
        return None

    async def _add_owner(_session: object, owner: Owner) -> Owner:
        if owner.id is None:
            owner.id = new_uuid()
        created["owner"] = owner
        return owner

    async def _add_session(_session: object, row: OwnerSession) -> OwnerSession:
        created["session"] = row
        return row

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    monkeypatch.setattr(accounts_repo, "add_owner", _add_owner)
    monkeypatch.setattr(accounts_repo, "add_session", _add_session)

    session = _FakeSession()
    owner, token = await account_service.register(
        cast(AsyncSession, session),
        email="Ana@Example.com",
        password="secreto123",
        display_name="Ana",
    )

    assert owner.email == "ana@example.com"
    assert owner.password_hash is not None and owner.password_hash.startswith("scrypt$")
    assert owner.last_login_at is not None
    row = cast(OwnerSession, created["session"])
    assert row.token_hash == hash_token(token)
    assert row.token_hash != token
    assert session.commits == 1


async def test_register_rechaza_contraseña_demasiado_corta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())
    with pytest.raises(ValidationError):
        await account_service.register(
            cast(AsyncSession, None), email="ana@example.com", password="corta"
        )


async def test_register_rechaza_correo_duplicado(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())

    async def _by_email(_session: object, _email: str) -> Owner:
        return _owner()

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    with pytest.raises(DuplicateResourceError):
        await account_service.register(
            cast(AsyncSession, None), email="ana@example.com", password="secreto123"
        )


async def test_register_desactivado_lanza_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        account_service, "get_settings", lambda: _settings(accounts_enabled=False)
    )
    with pytest.raises(ForbiddenError):
        await account_service.register(
            cast(AsyncSession, None), email="ana@example.com", password="secreto123"
        )


# --- Acceso -----------------------------------------------------------------


async def test_authenticate_devuelve_la_cuenta_con_credenciales_correctas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner()

    async def _by_email(_session: object, _email: str) -> Owner:
        return owner

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    result = await account_service.authenticate(
        cast(AsyncSession, None), email="ana@example.com", password="secreto123"
    )
    assert result is owner


async def test_authenticate_rechaza_credenciales_incorrectas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner()

    async def _by_email(_session: object, _email: str) -> Owner:
        return owner

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    with pytest.raises(UnauthenticatedError):
        await account_service.authenticate(
            cast(AsyncSession, None), email="ana@example.com", password="incorrecta"
        )


async def test_authenticate_cuenta_inexistente_no_revela_detalles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _by_email(_session: object, _email: str) -> None:
        return None

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    with pytest.raises(UnauthenticatedError):
        await account_service.authenticate(
            cast(AsyncSession, None), email="nadie@example.com", password="secreto123"
        )


async def test_authenticate_cuenta_desactivada_lanza_forbidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner(is_active=False)

    async def _by_email(_session: object, _email: str) -> Owner:
        return owner

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    with pytest.raises(ForbiddenError):
        await account_service.authenticate(
            cast(AsyncSession, None), email="ana@example.com", password="secreto123"
        )


async def test_login_abre_sesion_y_actualiza_ultimo_acceso(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())
    owner = _owner()

    async def _authenticate(_session: object, *, email: str, password: str) -> Owner:
        return owner

    async def _add_session(_session: object, row: OwnerSession) -> OwnerSession:
        return row

    monkeypatch.setattr(account_service, "authenticate", _authenticate)
    monkeypatch.setattr(accounts_repo, "add_session", _add_session)

    session = _FakeSession()
    result, token = await account_service.login(
        cast(AsyncSession, session), email="ana@example.com", password="secreto123"
    )
    assert result is owner
    assert token
    assert owner.last_login_at is not None
    assert session.commits == 1


# --- Sesiones ---------------------------------------------------------------


async def test_resolve_session_owner_devuelve_la_cuenta_activa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner()
    row = _session_row(owner.id, "tok-sesion")

    async def _by_hash(_session: object, _token_hash: str) -> OwnerSession:
        return row

    async def _get_owner(_session: object, _owner_id: uuid.UUID) -> Owner:
        return owner

    monkeypatch.setattr(accounts_repo, "get_session_by_hash", _by_hash)
    monkeypatch.setattr(accounts_repo, "get_owner", _get_owner)

    resolved = await account_service.resolve_session_owner(cast(AsyncSession, None), "tok-sesion")
    assert resolved is owner


async def test_resolve_session_owner_ignora_sesiones_revocadas_o_caducadas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = _owner()
    revoked = _session_row(owner.id, "revocada")
    revoked.revoked_at = utc_now()
    expired = _session_row(owner.id, "caducada", hours=-1)

    async def _by_hash(_session: object, token_hash: str) -> OwnerSession:
        return revoked if token_hash == hash_token("revocada") else expired

    monkeypatch.setattr(accounts_repo, "get_session_by_hash", _by_hash)

    assert await account_service.resolve_session_owner(cast(AsyncSession, None), "revocada") is None
    assert await account_service.resolve_session_owner(cast(AsyncSession, None), "caducada") is None


async def test_logout_revoca_la_sesion_y_es_idempotente(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    row = _session_row(new_uuid(), "tok-sesion")

    async def _by_hash(_session: object, _token_hash: str) -> OwnerSession:
        return row

    monkeypatch.setattr(accounts_repo, "get_session_by_hash", _by_hash)

    session = _FakeSession()
    await account_service.logout(cast(AsyncSession, session), "tok-sesion")
    assert row.revoked_at is not None
    assert session.commits == 1

    # Una segunda llamada no vuelve a confirmar nada (idempotente).
    await account_service.logout(cast(AsyncSession, session), "tok-sesion")
    assert session.commits == 1


# --- Recuperación de contraseña ---------------------------------------------


async def test_request_password_reset_envia_un_enlace_sin_revelar_la_cuenta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        account_service, "get_settings", lambda: _settings(frontend_base_url="http://localhost:5173")
    )
    sender = _CapturingEmailSender()
    monkeypatch.setattr(account_service, "get_email_sender", lambda: sender)
    owner = _owner()
    saved: dict[str, PasswordResetToken] = {}

    async def _by_email(_session: object, _email: str) -> Owner:
        return owner

    async def _add_reset(_session: object, row: PasswordResetToken) -> PasswordResetToken:
        saved["row"] = row
        return row

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)
    monkeypatch.setattr(accounts_repo, "add_reset_token", _add_reset)

    session = _FakeSession()
    await account_service.request_password_reset(
        cast(AsyncSession, session), email="ana@example.com"
    )

    assert len(sender.messages) == 1
    body = sender.messages[0].body
    match = re.search(r"/recuperar\?token=([A-Za-z0-9_\-]+)", body)
    assert match is not None
    token = match.group(1)
    assert saved["row"].token_hash == hash_token(token)
    assert session.commits == 1


async def test_request_password_reset_no_hace_nada_si_la_cuenta_no_existe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sender = _CapturingEmailSender()
    monkeypatch.setattr(account_service, "get_email_sender", lambda: sender)

    async def _by_email(_session: object, _email: str) -> None:
        return None

    monkeypatch.setattr(accounts_repo, "get_owner_by_email", _by_email)

    # No revela si la cuenta existe: no lanza y no envía nada.
    await account_service.request_password_reset(
        cast(AsyncSession, None), email="nadie@example.com"
    )
    assert sender.messages == []


async def test_confirm_password_reset_cambia_la_contraseña_y_consume_el_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())
    owner = _owner()
    row = PasswordResetToken(
        owner_id=owner.id,
        token_hash=hash_token("rtok"),
        expires_at=utc_now() + timedelta(minutes=10),
    )

    async def _by_hash(_session: object, _token_hash: str) -> PasswordResetToken:
        return row

    async def _get_owner(_session: object, _owner_id: uuid.UUID) -> Owner:
        return owner

    monkeypatch.setattr(accounts_repo, "get_reset_token_by_hash", _by_hash)
    monkeypatch.setattr(accounts_repo, "get_owner", _get_owner)

    session = _FakeSession()
    result = await account_service.confirm_password_reset(
        cast(AsyncSession, session), token="rtok", new_password="nuevo12345"
    )

    assert result is owner
    assert owner.password_hash is not None
    assert verify_password("nuevo12345", owner.password_hash) is True
    assert row.used_at is not None
    assert session.commits == 1


async def test_confirm_password_reset_rechaza_token_usado_o_caducado(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(account_service, "get_settings", lambda: _settings())
    used = PasswordResetToken(
        owner_id=new_uuid(),
        token_hash=hash_token("usado"),
        expires_at=utc_now() + timedelta(minutes=10),
        used_at=utc_now(),
    )
    expired = PasswordResetToken(
        owner_id=new_uuid(),
        token_hash=hash_token("caducado"),
        expires_at=utc_now() - timedelta(minutes=1),
    )

    async def _by_hash(_session: object, token_hash: str) -> PasswordResetToken:
        return used if token_hash == hash_token("usado") else expired

    monkeypatch.setattr(accounts_repo, "get_reset_token_by_hash", _by_hash)

    with pytest.raises(UnauthenticatedError):
        await account_service.confirm_password_reset(
            cast(AsyncSession, None), token="usado", new_password="nuevo12345"
        )
    with pytest.raises(UnauthenticatedError):
        await account_service.confirm_password_reset(
            cast(AsyncSession, None), token="caducado", new_password="nuevo12345"
        )


# --- Cuota de uso -----------------------------------------------------------


async def test_enforce_ai_quota_no_actua_si_esta_desactivada(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        account_service, "get_settings", lambda: _settings(quota_enabled=False)
    )
    consulted = {"get": False}

    async def _get(_session: object, *_args: object) -> None:
        consulted["get"] = True
        return None

    monkeypatch.setattr(accounts_repo, "get_usage_counter", _get)

    session = _FakeSession()
    await account_service.enforce_ai_quota(cast(AsyncSession, session), new_uuid())
    assert consulted["get"] is False
    assert session.commits == 0


async def test_enforce_ai_quota_incrementa_el_contador(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        account_service,
        "get_settings",
        lambda: _settings(quota_enabled=True, quota_ai_requests_per_period=5),
    )
    counter = UsageCounter(
        owner_id=new_uuid(),
        metric=account_service.AI_REQUESTS_METRIC,
        period_key=account_service.period_key(),
        count=1,
    )

    async def _get(_session: object, *_args: object) -> UsageCounter:
        return counter

    monkeypatch.setattr(accounts_repo, "get_usage_counter", _get)

    session = _FakeSession()
    await account_service.enforce_ai_quota(cast(AsyncSession, session), counter.owner_id)
    assert counter.count == 2
    assert session.commits == 1


async def test_enforce_ai_quota_excedida_lanza_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        account_service,
        "get_settings",
        lambda: _settings(quota_enabled=True, quota_ai_requests_per_period=1),
    )
    counter = UsageCounter(
        owner_id=new_uuid(),
        metric=account_service.AI_REQUESTS_METRIC,
        period_key=account_service.period_key(),
        count=1,
    )

    async def _get(_session: object, *_args: object) -> UsageCounter:
        return counter

    monkeypatch.setattr(accounts_repo, "get_usage_counter", _get)

    with pytest.raises(QuotaExceededError) as excinfo:
        await account_service.enforce_ai_quota(cast(AsyncSession, None), counter.owner_id)
    assert excinfo.value.http_status == 429


async def test_enforce_ai_quota_crea_el_contador_y_aplica_el_limite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        account_service,
        "get_settings",
        lambda: _settings(quota_enabled=True, quota_ai_requests_per_period=0),
    )
    stored: dict[str, UsageCounter] = {}

    async def _get(_session: object, *_args: object) -> None:
        return None

    async def _add(_session: object, row: UsageCounter) -> UsageCounter:
        stored["row"] = row
        return row

    monkeypatch.setattr(accounts_repo, "get_usage_counter", _get)
    monkeypatch.setattr(accounts_repo, "add_usage_counter", _add)

    with pytest.raises(QuotaExceededError):
        await account_service.enforce_ai_quota(cast(AsyncSession, None), new_uuid())
    assert stored["row"].count == 0


# --- Remitente de correo ----------------------------------------------------


def test_build_email_sender_selecciona_consola_o_smtp() -> None:
    console = build_email_sender(
        cast(Settings, SimpleNamespace(smtp_host="", smtp_enabled=False))
    )
    assert isinstance(console, ConsoleEmailSender)
    smtp = build_email_sender(
        cast(Settings, SimpleNamespace(smtp_host="smtp.example.com", smtp_enabled=True))
    )
    assert isinstance(smtp, SmtpEmailSender)


async def test_console_email_sender_registra_el_mensaje(caplog: pytest.LogCaptureFixture) -> None:
    sender = ConsoleEmailSender()
    with caplog.at_level(logging.INFO, logger="openbum.email"):
        await sender.send(EmailMessage(to="ana@example.com", subject="Hola", body="cuerpo"))
    assert "correo no enviado" in caplog.text
