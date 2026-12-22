"""Repositorio de perfiles de escritura globales (Fase 8, ADR-0020).

CRUD sobre ``ai_writing_profiles`` en la Control Database. No conoce Historias ni
memoria narrativa: solo el catálogo reutilizable de perfiles.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateResourceError, NotFoundError
from app.database.control_db.models import AiWritingProfile
from app.shared.utils import utc_now

#: Campos de estilo editables (todos opcionales; ``None`` significa "sin definir").
STYLE_FIELDS = (
    "tone",
    "point_of_view",
    "verb_tense",
    "pacing",
    "detail_level",
    "dialogue_style",
    "emotional_intensity",
    "length_preference",
)

_CREATE_FIELDS = ("name", "description", "is_default", *STYLE_FIELDS)
_UPDATABLE_FIELDS = _CREATE_FIELDS


async def create_profile(
    session: AsyncSession, *, payload: Mapping[str, Any]
) -> AiWritingProfile:
    """Crea un perfil de escritura global."""
    name = str(payload["name"]).strip()
    duplicate = await session.execute(
        select(AiWritingProfile).where(func.lower(AiWritingProfile.name) == name.lower())
    )
    if duplicate.scalar_one_or_none() is not None:
        raise DuplicateResourceError(
            "Ya existe un perfil de escritura con ese nombre", details={"name": name}
        )

    profile = AiWritingProfile(name=name)
    profile.description = payload.get("description")
    profile.is_default = bool(payload.get("is_default", False))
    for field_name in STYLE_FIELDS:
        setattr(profile, field_name, payload.get(field_name))
    session.add(profile)
    if profile.is_default:
        await _clear_other_defaults(session, keep_id=None)
    await session.commit()
    await session.refresh(profile)
    return profile


async def list_profiles(
    session: AsyncSession, *, limit: int = 100, offset: int = 0
) -> tuple[list[AiWritingProfile], int]:
    """Lista los perfiles de escritura ordenados por nombre."""
    statement = select(AiWritingProfile)
    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())
    statement = statement.order_by(AiWritingProfile.name.asc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def get_profile(session: AsyncSession, profile_id: uuid.UUID) -> AiWritingProfile:
    """Perfil por identificador o ``NotFoundError``."""
    profile = await session.get(AiWritingProfile, profile_id)
    if profile is None:
        raise NotFoundError(
            "El perfil de escritura indicado no existe", details={"profile_id": str(profile_id)}
        )
    return profile


async def update_profile(
    session: AsyncSession, profile_id: uuid.UUID, *, payload: Mapping[str, Any]
) -> AiWritingProfile:
    """Edita un perfil de escritura existente."""
    profile = await get_profile(session, profile_id)
    if "name" in payload and payload["name"] is not None:
        name = str(payload["name"]).strip()
        duplicate = await session.execute(
            select(AiWritingProfile).where(
                func.lower(AiWritingProfile.name) == name.lower(),
                AiWritingProfile.id != profile.id,
            )
        )
        if duplicate.scalar_one_or_none() is not None:
            raise DuplicateResourceError(
                "Ya existe un perfil de escritura con ese nombre", details={"name": name}
            )
    for field_name in _UPDATABLE_FIELDS:
        if field_name not in payload:
            continue
        value = payload[field_name]
        if field_name == "name" and value is not None:
            value = str(value).strip()
        if field_name == "is_default":
            value = bool(value)
        setattr(profile, field_name, value)
    profile.updated_at = utc_now()
    if profile.is_default:
        await _clear_other_defaults(session, keep_id=profile.id)
    await session.commit()
    await session.refresh(profile)
    return profile


async def delete_profile(session: AsyncSession, profile_id: uuid.UUID) -> None:
    """Elimina un perfil de escritura.

    No comprueba qué Historias lo referencian por ``writing_profile_id``: esa
    referencia vive en un nodo narrativo distinto (aislamiento Multi-DB), así que
    una Historia que apunte a un perfil borrado simplemente deja de encontrarlo al
    resolverlo (se trata como perfil ausente, nunca como error de borrado).
    """
    profile = await get_profile(session, profile_id)
    await session.delete(profile)
    await session.commit()


async def _clear_other_defaults(session: AsyncSession, *, keep_id: uuid.UUID | None) -> None:
    """Garantiza que como mucho un perfil esté marcado como predeterminado."""
    statement = select(AiWritingProfile).where(AiWritingProfile.is_default.is_(True))
    if keep_id is not None:
        statement = statement.where(AiWritingProfile.id != keep_id)
    result = await session.execute(statement)
    for other in result.scalars().all():
        other.is_default = False


def profile_to_style_dict(profile: AiWritingProfile) -> dict[str, str]:
    """Extrae los campos de estilo no vacíos de un perfil, para fusionarlos."""
    return {
        field_name: value
        for field_name in STYLE_FIELDS
        if (value := getattr(profile, field_name)) is not None
    }


__all__ = [
    "STYLE_FIELDS",
    "create_profile",
    "delete_profile",
    "get_profile",
    "list_profiles",
    "profile_to_style_dict",
    "update_profile",
]
