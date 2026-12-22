"""Repositorio de plantillas del Mejorador de prompts (Fase 7.2).

CRUD sobre ``prompt_templates`` en la Control Database. No conoce memoria
narrativa ni contenido de manuscrito: solo plantillas reutilizables del
Mejorador de prompts (sección 6.8). A diferencia de ``ai_writing_profiles``,
el nombre no es único: el usuario puede guardar varias plantillas con el
mismo nombre si lo desea (p. ej. variantes de una misma idea).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.database.control_db.models import PromptTemplate
from app.shared.utils import utc_now

_CREATE_FIELDS = ("name", "story_id", "context_mode", "base_request", "improved_prompt")
_UPDATABLE_FIELDS = _CREATE_FIELDS


async def create_template(
    session: AsyncSession, *, payload: Mapping[str, Any]
) -> PromptTemplate:
    """Guarda una plantilla del Mejorador de prompts."""
    template = PromptTemplate(name=str(payload["name"]).strip())
    template.story_id = payload.get("story_id")
    template.context_mode = payload.get("context_mode") or "none"
    template.base_request = payload.get("base_request")
    template.improved_prompt = str(payload["improved_prompt"])
    session.add(template)
    await session.commit()
    await session.refresh(template)
    return template


async def list_templates(
    session: AsyncSession,
    *,
    story_id: uuid.UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[PromptTemplate], int]:
    """Lista plantillas, opcionalmente filtradas por Historia.

    Cuando se filtra por ``story_id`` se incluyen también las plantillas
    globales (``story_id`` nulo), reutilizables entre Historias.
    """
    statement = select(PromptTemplate)
    if story_id is not None:
        statement = statement.where(
            (PromptTemplate.story_id == story_id) | (PromptTemplate.story_id.is_(None))
        )
    count_result = await session.execute(select(func.count()).select_from(statement.subquery()))
    total = int(count_result.scalar_one())
    statement = statement.order_by(PromptTemplate.created_at.desc()).limit(limit).offset(offset)
    result = await session.execute(statement)
    return list(result.scalars().all()), total


async def get_template(session: AsyncSession, template_id: uuid.UUID) -> PromptTemplate:
    """Plantilla por identificador o ``NotFoundError``."""
    template = await session.get(PromptTemplate, template_id)
    if template is None:
        raise NotFoundError(
            "La plantilla de prompt indicada no existe",
            details={"template_id": str(template_id)},
        )
    return template


async def update_template(
    session: AsyncSession, template_id: uuid.UUID, *, payload: Mapping[str, Any]
) -> PromptTemplate:
    """Edita una plantilla existente."""
    template = await get_template(session, template_id)
    for field_name in _UPDATABLE_FIELDS:
        if field_name not in payload:
            continue
        value = payload[field_name]
        if field_name == "name" and value is not None:
            value = str(value).strip()
        setattr(template, field_name, value)
    template.updated_at = utc_now()
    await session.commit()
    await session.refresh(template)
    return template


async def delete_template(session: AsyncSession, template_id: uuid.UUID) -> None:
    """Elimina una plantilla del Mejorador de prompts."""
    template = await get_template(session, template_id)
    await session.delete(template)
    await session.commit()


__all__ = [
    "create_template",
    "delete_template",
    "get_template",
    "list_templates",
    "update_template",
]
