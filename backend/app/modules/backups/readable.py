"""Exportación legible de memoria y fichas de una Historia (Fase 10.4).

Genera Markdown que una persona puede leer sin herramientas: memoria narrativa
(compartida y de conversación, con su estado y procedencia), personajes
(adaptaciones y originales) y relaciones. La exportación de manuscritos ya la
cubre ``api.services.manuscript_service``; aquí solo se añade lo que faltaba.

Nunca incluye notas privadas del autor ni metadatos técnicos internos: solo lo
que el autor necesita para conservar o revisar su obra.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.nodes.models import (
    Conversation,
    MemoryEntry,
    Story,
    StoryCharacter,
    StoryRelationship,
)

#: Estados de memoria que se muestran como «confirmado» frente al resto.
_CONFIRMED_STATES = {"canon_confirmed", "stable"}


async def _rows(session: AsyncSession, model: type[Any], story_id: uuid.UUID) -> list[Any]:
    result = await session.execute(select(model).where(model.story_id == story_id))
    return list(result.scalars().all())


def _format_memory_entry(entry: MemoryEntry) -> str:
    origin = entry.source or entry.author
    state = "confirmado" if entry.status in _CONFIRMED_STATES else entry.status
    lines = [f"- **{entry.entry_type}** ({state}; {origin}): {entry.content}"]
    if entry.classification_notes:
        lines.append(f"  - Notas de clasificación: {'; '.join(entry.classification_notes)}")
    return "\n".join(lines)


async def _memory_markdown(session: AsyncSession, story_id: uuid.UUID) -> str:
    entries = await _rows(session, MemoryEntry, story_id)
    conversations = {c.id: c.title for c in await _rows(session, Conversation, story_id)}
    shared = [e for e in entries if e.scope == "story"]
    per_conversation = [e for e in entries if e.scope != "story"]

    parts: list[str] = ["# Memoria narrativa", ""]
    parts.append("## Memoria de la Historia")
    parts.append("")
    parts.extend(_format_memory_entry(e) for e in shared)
    if not shared:
        parts.append("_Sin entradas._")

    parts.append("")
    parts.append("## Memoria por conversación")
    parts.append("")
    if per_conversation:
        for entry in per_conversation:
            title = conversations.get(entry.conversation_id, "conversación")
            parts.append(f"### {title}")
            parts.append(_format_memory_entry(entry))
            parts.append("")
    else:
        parts.append("_Sin entradas._")
    return "\n".join(parts).strip() + "\n"


async def _characters_markdown(session: AsyncSession, story: Story) -> str:
    characters = await _rows(session, StoryCharacter, story.id)
    parts: list[str] = [f"# Personajes de {story.title}", ""]
    for character in characters:
        kind = "adaptación" if character.base_character_id else "original"
        parts.append(f"## {character.name} ({kind})")
        parts.append("")
        if character.profile:
            for key, value in character.profile.items():
                parts.append(f"- {key}: {value}")
        if character.overrides:
            parts.append("- Cambios respecto a la ficha base:")
            for key, value in character.overrides.items():
                parts.append(f"  - {key}: {value}")
        if character.notes:
            parts.append(f"- Notas: {character.notes}")
        parts.append("")
    if not characters:
        parts.append("_Sin personajes._")
    return "\n".join(parts).strip() + "\n"


async def _relationships_markdown(session: AsyncSession, story: Story) -> str:
    relationships = await _rows(session, StoryRelationship, story.id)
    names = {c.id: c.name for c in await _rows(session, StoryCharacter, story.id)}
    parts: list[str] = [f"# Relaciones de {story.title}", ""]
    for rel in relationships:
        from_name = names.get(rel.from_character_id, str(rel.from_character_id))
        to_name = names.get(rel.to_character_id, str(rel.to_character_id))
        parts.append(f"- **{from_name}** → **{to_name}** ({rel.kind}; {rel.confirmation_state})")
        if rel.notes:
            parts.append(f"  - {rel.notes}")
    if not relationships:
        parts.append("_Sin relaciones._")
    return "\n".join(parts).strip() + "\n"


async def export_story_readable(session: AsyncSession, story_id: uuid.UUID) -> dict[str, bytes]:
    """Renderiza memoria y fichas de una Historia a Markdown legible."""
    story = await session.get(Story, story_id)
    if story is None:
        return {}
    return {
        "readable/memory.md": (await _memory_markdown(session, story_id)).encode("utf-8"),
        "readable/characters.md": (await _characters_markdown(session, story)).encode("utf-8"),
        "readable/relationships.md": (await _relationships_markdown(session, story)).encode(
            "utf-8"
        ),
    }


__all__ = ["export_story_readable"]
