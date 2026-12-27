"""Servicios de cuentas: registro, acceso, sesiones, recuperación y cuotas.

La cuenta es la entidad ``owners`` ampliada (Fase 12, ADR-0022). Las
contraseñas se guardan solo como hash (scrypt) y las sesiones como token opaco
con solo su hash en la Control Database.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    DuplicateResourceError,
    ForbiddenError,
    QuotaExceededError,
    UnauthenticatedError,
    ValidationError,
)
from app.core.security.passwords import hash_password, verify_password
from app.core.security.tokens import generate_token, hash_token
from app.database.control_db.models import (
    Owner,
    OwnerSession,
    PasswordResetToken,
    UsageCounter,
)
from app.database.repositories import accounts as accounts_repo
from app.modules.email import EmailMessage, get_email_sender
from app.shared.utils import utc_now

logger = logging.getLogger("openbum.accounts")

#: Métrica de cuota para solicitudes al AI Gateway.
AI_REQUESTS_METRIC = "ai_requests"


def period_key(moment: datetime | None = None) -> str:
    """Clave de periodo (mes natural) usada por las cuotas."""
    return (moment or utc_now()).strftime("%Y-%m")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _validate_password(password: str) -> None:
    settings = get_settings()
    if len(password) < settings.auth_min_password_length:
        raise ValidationError(
            "La contraseña no cumple la longitud mínima",
            details={"min_length": settings.auth_min_password_length},
        )


async def _issue_session(
    session: AsyncSession,
    owner: Owner,
    *,
    user_agent: str | None = None,
    client_ip: str | None = None,
) -> str:
    """Crea una sesión y devuelve el token opaco (no persistido en claro)."""
    settings = get_settings()
    token = generate_token()
    row = OwnerSession(
        owner_id=owner.id,
        token_hash=hash_token(token),
        expires_at=utc_now() + timedelta(hours=settings.auth_session_ttl_hours),
        user_agent=user_agent,
        client_ip=client_ip,
    )
    await accounts_repo.add_session(session, row)
    return token


async def register(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    display_name: str | None = None,
    user_agent: str | None = None,
    client_ip: str | None = None,
) -> tuple[Owner, str]:
    """Registra una cuenta y abre su primera sesión (RF-12.3)."""
    settings = get_settings()
    if not settings.accounts_enabled:
        raise ForbiddenError("El registro de cuentas está desactivado")
    normalized = _normalize_email(email)
    if not normalized:
        raise ValidationError("El correo es obligatorio")
    _validate_password(password)
    if await accounts_repo.get_owner_by_email(session, normalized) is not None:
        raise DuplicateResourceError("Ya existe una cuenta con ese correo")
    owner = Owner(
        display_name=(display_name or "").strip() or normalized,
        email=normalized,
        password_hash=hash_password(password),
        is_active=True,
    )
    await accounts_repo.add_owner(session, owner)
    token = await _issue_session(
        session, owner, user_agent=user_agent, client_ip=client_ip
    )
    owner.last_login_at = utc_now()
    await session.commit()
    return owner, token


async def authenticate(session: AsyncSession, *, email: str, password: str) -> Owner:
    """Valida credenciales y devuelve la cuenta, o falla con 401."""
    owner = await accounts_repo.get_owner_by_email(session, _normalize_email(email))
    if (
        owner is None
        or not owner.password_hash
        or not verify_password(password, owner.password_hash)
    ):
        raise UnauthenticatedError("Correo o contraseña incorrectos")
    if not owner.is_active:
        raise ForbiddenError("La cuenta está desactivada")
    return owner


async def login(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    user_agent: str | None = None,
    client_ip: str | None = None,
) -> tuple[Owner, str]:
    """Inicia sesión y devuelve la cuenta y su token opaco."""
    owner = await authenticate(session, email=email, password=password)
    token = await _issue_session(
        session, owner, user_agent=user_agent, client_ip=client_ip
    )
    owner.last_login_at = utc_now()
    await session.commit()
    return owner, token


async def logout(session: AsyncSession, token: str) -> None:
    """Revoca la sesión asociada al token (idempotente)."""
    row = await accounts_repo.get_session_by_hash(session, hash_token(token))
    if row is not None and row.revoked_at is None:
        row.revoked_at = utc_now()
        await session.commit()


async def resolve_session_owner(session: AsyncSession, token: str) -> Owner | None:
    """Cuenta dueña de una sesión válida, o ``None`` si no procede."""
    row = await accounts_repo.get_session_by_hash(session, hash_token(token))
    if row is None or row.revoked_at is not None or row.expires_at <= utc_now():
        return None
    owner = await accounts_repo.get_owner(session, row.owner_id)
    if owner is None or not owner.is_active:
        return None
    return owner


async def request_password_reset(session: AsyncSession, *, email: str) -> None:
    """Emite un enlace de recuperación; nunca revela si la cuenta existe."""
    owner = await accounts_repo.get_owner_by_email(session, _normalize_email(email))
    if owner is None or not owner.is_active:
        return
    settings = get_settings()
    token = generate_token()
    row = PasswordResetToken(
        owner_id=owner.id,
        token_hash=hash_token(token),
        expires_at=utc_now() + timedelta(minutes=settings.auth_reset_token_ttl_minutes),
    )
    await accounts_repo.add_reset_token(session, row)
    await session.commit()

    link = f"{settings.frontend_base_url.rstrip('/')}/recuperar?token={token}"
    message = EmailMessage(
        to=owner.email or "",
        subject="Recuperación de contraseña de OpenBum",
        body=(
            "Hemos recibido una solicitud para restablecer la contraseña de tu "
            "cuenta de OpenBum.\n\n"
            f"Abre este enlace para elegir una nueva contraseña:\n{link}\n\n"
            f"El enlace caduca en {settings.auth_reset_token_ttl_minutes} minutos. "
            "Si no solicitaste este cambio, ignora este mensaje."
        ),
    )
    try:
        await get_email_sender().send(message)
    except Exception:  # el fallo de correo no revela el estado de la cuenta
        logger.warning("no se pudo enviar el correo de recuperación", exc_info=True)


async def confirm_password_reset(
    session: AsyncSession, *, token: str, new_password: str
) -> Owner:
    """Restablece la contraseña usando un token de recuperación válido."""
    _validate_password(new_password)
    row = await accounts_repo.get_reset_token_by_hash(session, hash_token(token))
    if row is None or row.used_at is not None or row.expires_at <= utc_now():
        raise UnauthenticatedError(
            "El enlace de recuperación no es válido o ya caducó"
        )
    owner = await accounts_repo.get_owner(session, row.owner_id)
    if owner is None or not owner.is_active:
        raise ForbiddenError("La cuenta no está disponible")
    owner.password_hash = hash_password(new_password)
    row.used_at = utc_now()
    await session.commit()
    return owner


async def enforce_ai_quota(session: AsyncSession, owner_id: uuid.UUID | None) -> None:
    """Cuenta una solicitud al AI Gateway y falla si se supera la cuota.

    No hace nada si las cuotas están desactivadas o si la petición no está
    asociada a una cuenta (token de propietario o modo abierto local).
    """
    settings = get_settings()
    if not settings.quota_enabled or owner_id is None:
        return
    key = period_key()
    counter = await accounts_repo.get_usage_counter(
        session, owner_id, AI_REQUESTS_METRIC, key
    )
    if counter is None:
        counter = UsageCounter(
            owner_id=owner_id, metric=AI_REQUESTS_METRIC, period_key=key, count=0
        )
        await accounts_repo.add_usage_counter(session, counter)
    if counter.count >= settings.quota_ai_requests_per_period:
        raise QuotaExceededError(
            details={
                "metric": AI_REQUESTS_METRIC,
                "period": key,
                "limit": settings.quota_ai_requests_per_period,
            }
        )
    counter.count += 1
    await session.commit()


__all__ = [
    "AI_REQUESTS_METRIC",
    "authenticate",
    "confirm_password_reset",
    "enforce_ai_quota",
    "login",
    "logout",
    "period_key",
    "register",
    "request_password_reset",
    "resolve_session_owner",
]
