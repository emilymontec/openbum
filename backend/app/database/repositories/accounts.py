"""Repositorio de cuentas, sesiones, recuperación y cuotas (Fase 12).

Solo lee y escribe metadatos de identidad en la Control Database a través de la
sesión recibida. Nunca manipula contraseñas en claro ni contenido narrativo.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.control_db.models import (
    Owner,
    OwnerSession,
    PasswordResetToken,
    UsageCounter,
)


async def get_owner(session: AsyncSession, owner_id: uuid.UUID) -> Owner | None:
    """Cuenta por identificador."""
    return await session.get(Owner, owner_id)


async def get_owner_by_email(session: AsyncSession, email: str) -> Owner | None:
    """Cuenta por correo (comparación normalizada en minúsculas)."""
    result = await session.execute(
        select(Owner).where(Owner.email == email.strip().lower())
    )
    return result.scalar_one_or_none()


async def add_owner(session: AsyncSession, owner: Owner) -> Owner:
    """Registra una cuenta nueva."""
    session.add(owner)
    await session.flush()
    return owner


async def add_session(session: AsyncSession, row: OwnerSession) -> OwnerSession:
    """Registra una sesión activa."""
    session.add(row)
    await session.flush()
    return row


async def get_session_by_hash(session: AsyncSession, token_hash: str) -> OwnerSession | None:
    """Sesión por el hash de su token (único)."""
    result = await session.execute(
        select(OwnerSession).where(OwnerSession.token_hash == token_hash)
    )
    return result.scalar_one_or_none()


async def add_reset_token(
    session: AsyncSession, row: PasswordResetToken
) -> PasswordResetToken:
    """Registra un token de recuperación de un solo uso."""
    session.add(row)
    await session.flush()
    return row


async def get_reset_token_by_hash(
    session: AsyncSession, token_hash: str
) -> PasswordResetToken | None:
    """Token de recuperación por el hash de su valor."""
    result = await session.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    return result.scalar_one_or_none()


async def get_usage_counter(
    session: AsyncSession, owner_id: uuid.UUID, metric: str, period_key: str
) -> UsageCounter | None:
    """Contador de uso de una métrica en un periodo."""
    result = await session.execute(
        select(UsageCounter).where(
            UsageCounter.owner_id == owner_id,
            UsageCounter.metric == metric,
            UsageCounter.period_key == period_key,
        )
    )
    return result.scalar_one_or_none()


async def add_usage_counter(session: AsyncSession, row: UsageCounter) -> UsageCounter:
    """Crea un contador de uso."""
    session.add(row)
    await session.flush()
    return row


__all__ = [
    "add_owner",
    "add_reset_token",
    "add_session",
    "add_usage_counter",
    "get_owner",
    "get_owner_by_email",
    "get_reset_token_by_hash",
    "get_session_by_hash",
    "get_usage_counter",
]
