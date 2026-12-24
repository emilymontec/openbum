"""Context Builder (Fase 4, ``roadmap.md`` §4.5).

Prepara el contexto de cada solicitud de chat: reglas del AU, memoria
pertinente (compartida de Historia y de la conversación activa) y el resumen
de la conversación, respetando siempre el aislamiento por Historia y los
límites de contexto del modelo. Nunca envía memoria de otra Historia ni de
otra conversación, y distingue explícitamente lo confirmado de lo tentativo
para que la IA no trate una hipótesis como un hecho (RF-04.5, RF-04.1).

Este módulo no decide **qué** se guarda en memoria (eso es
``memory_service``): solo decide qué parte de lo ya guardado entra en la
solicitud actual y dentro de qué presupuesto de tokens.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.services import memory_service
from app.database.nodes.models import (
    Attachment,
    AttachmentChunk,
    Conversation,
    MemoryEntry,
    StoryCharacter,
    StoryRelationship,
    StorySettings,
)
from app.database.repositories import attachments as attachments_repo
from app.database.repositories import fandoms as fandoms_repo
from app.database.repositories import memory as memory_repo
from app.database.repositories.memory import CONFIRMED_STATUSES, TENTATIVE_STATUSES
from app.modules.ai.gateway import estimate_tokens
from app.modules.ai.types import ChatMessage

#: Número máximo de personajes de la Historia que se incluyen por solicitud,
#: aunque el mensaje mencione a más: evita arrastrar fichas que no vienen al
#: caso y mantiene el bloque acotado (RF-04.5, en línea con el resto del
#: Context Builder, que siempre prioriza lo pertinente sobre lo exhaustivo).
_MAX_RELEVANT_CHARACTERS = 5

#: Única fuente de verdad de qué estados pueden citarse como contexto. Una
#: entrada ``pending_approval`` o ``discarded`` nunca debe llegar al modelo,
#: así la llame quien la llame (RF-04.1): el Context Builder filtra de nuevo
#: aunque el repositorio ya la haya acotado.
_SHAREABLE_STATUSES = CONFIRMED_STATUSES | TENTATIVE_STATUSES

#: Etiqueta mostrada junto a memoria no confirmada, para que el modelo no la
#: trate como un hecho (``roadmap.md`` RF-04.1: distinguir hipótesis de hechos).
_TENTATIVE_LABEL: dict[str, str] = {
    "temporary": "nota temporal, no confirmada",
    "contextual": "nota contextual, no confirmada",
    "hypothesis": "hipótesis, no confirmada",
}

#: Instrucciones fijas que acompañan siempre al contexto narrativo.
_BASE_INSTRUCTIONS = (
    "Eres el asistente narrativo de OpenBum para esta Historia. Respeta el AU "
    "activo, las adaptaciones de personajes y la cronología indicados abajo. "
    "Distingue claramente los hechos confirmados de las notas no confirmadas: "
    "nunca presentes una hipótesis o una nota temporal como un hecho. No "
    "inventes información para rellenar vacíos y no mezcles datos de otra "
    "Historia o conversación."
)

#: Presupuesto máximo (fracción del límite de contexto del modelo) que puede
#: ocupar el bloque de memoria antes del historial de mensajes recientes.
_MEMORY_BUDGET_RATIO = 0.4


@dataclass(slots=True)
class ContextReference:
    """Referencia a una pieza de contexto incluida en la solicitud (RF-04.5)."""

    kind: str
    # "story_settings" | "memory_entry" | "conversation_summary" | "story_character"
    # | "story_relationship" | "memory_contradiction"
    entry_id: str | None
    status: str | None
    excerpt: str


@dataclass(slots=True)
class BuiltContext:
    """Resultado del Context Builder: el ``system_prompt`` y sus referencias."""

    system_prompt: str
    references: list[ContextReference] = field(default_factory=list)


def _excerpt(text: str, limit: int = 160) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def _format_entries(entries: list[MemoryEntry]) -> list[tuple[str, MemoryEntry]]:
    lines: list[tuple[str, MemoryEntry]] = []
    for entry in entries:
        if entry.status not in _SHAREABLE_STATUSES:
            continue
        label = _TENTATIVE_LABEL.get(entry.status)
        prefix = f"[{label}] " if label else ""
        lines.append((f"- {prefix}{entry.content}", entry))
    return lines


async def gather_context(
    session: AsyncSession,
    *,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    shared_limit: int,
    conversation_limit: int,
) -> tuple[list[MemoryEntry], list[MemoryEntry]]:
    """Recupera la memoria candidata: compartida de Historia y de conversación.

    Acotado siempre a ``story_id`` (compartida) y además a ``conversation_id``
    (de conversación): ninguna consulta puede cruzar Historias ni conversaciones
    (RF-04.2, RF-04.5).
    """
    shared = await memory_repo.list_context_entries(
        session,
        story_id,
        scope="story",
        conversation_id=None,
        statuses=memory_repo.CONFIRMED_STATUSES | memory_repo.TENTATIVE_STATUSES,
        limit=shared_limit,
    )
    conversation_entries = await memory_repo.list_context_entries(
        session,
        story_id,
        scope="conversation",
        conversation_id=conversation_id,
        statuses=memory_repo.CONFIRMED_STATUSES | memory_repo.TENTATIVE_STATUSES,
        limit=conversation_limit,
    )
    return shared, conversation_entries


def _match_characters_by_name(
    characters: list[StoryCharacter], user_content: str, *, limit: int = _MAX_RELEVANT_CHARACTERS
) -> list[StoryCharacter]:
    """Filtra, de forma pura, los personajes cuyo nombre aparece en el texto.

    Coincidencia por nombre (no NLU): deliberadamente conservadora, igual que
    ``memory_service.detect_memory_candidates``. Separada de
    ``gather_fandom_context`` para poder probarla sin sesión de base de datos.
    """
    content_lower = user_content.lower()
    return [
        character
        for character in characters
        if character.name
        and re.search(rf"\b{re.escape(character.name.lower())}\b", content_lower)
    ][:limit]


def _filter_relevant_relationships(
    relationships: list[StoryRelationship], matched_ids: set[uuid.UUID]
) -> list[StoryRelationship]:
    """Conserva solo relaciones donde ambos extremos están entre los mencionados.

    Evita introducir personajes nuevos por esta vía: una relación con un solo
    extremo mencionado no basta para considerarla pertinente.
    """
    return [
        relationship
        for relationship in relationships
        if relationship.from_character_id in matched_ids
        and relationship.to_character_id in matched_ids
    ]


async def gather_fandom_context(
    session: AsyncSession,
    *,
    story_id: uuid.UUID,
    user_content: str,
) -> tuple[list[StoryCharacter], list[StoryRelationship]]:
    """Recupera personajes y relaciones de esta Historia mencionados en la solicitud.

    Pertinencia por coincidencia de nombre (no NLU), igual de deliberadamente
    conservadora que ``memory_service.detect_memory_candidates``: evita
    arrastrar fichas que no vienen al caso en cada turno del chat. Una relación
    solo se incluye si **ambos** personajes que une están entre los
    mencionados, para no introducir personajes nuevos por esa vía. Acotado
    siempre a ``story_id`` (RF-04.2, RF-04.5); nunca cruza con otra Historia.
    """
    characters, _total = await fandoms_repo.list_story_characters(
        session, story_id, status="active", limit=500
    )
    if not characters:
        return [], []
    matched = _match_characters_by_name(characters, user_content)
    if not matched:
        return [], []
    matched_ids = {character.id for character in matched}
    relationships = await fandoms_repo.list_story_relationships(session, story_id)
    return matched, _filter_relevant_relationships(relationships, matched_ids)


def has_attachments_ai_consent(story_settings: StorySettings | None) -> bool:
    """Indica si la Historia autorizó enviar fragmentos de adjuntos a un proveedor de IA.

    Lee ``ai_config["attachments_ai_consent"]`` (sección 9.2, RF-09): sin este
    consentimiento explícito y por defecto ``False``, ningún fragmento de
    adjunto llega al modelo, aunque exista y esté procesado.
    """
    if story_settings is None:
        return False
    ai_config = story_settings.ai_config or {}
    return bool(ai_config.get("attachments_ai_consent"))


async def gather_attachment_context(
    session: AsyncSession,
    *,
    story_id: uuid.UUID,
    story_settings: StorySettings | None,
    user_content: str,
    max_fragments: int,
) -> list[tuple[AttachmentChunk, Attachment]]:
    """Recupera fragmentos de adjuntos **propios de esta Historia**, si hay consentimiento.

    Deliberadamente acotado a los adjuntos de la Historia, nunca a los de un
    fandom asociado: los documentos de un fandom quedan aislados y solo se
    consultan mediante el endpoint de búsqueda explícito (decisión de alcance
    documentada en ``roadmap.md``, Fase 9), para mantener el aislamiento entre
    Historias y no disparar el coste de enviarlos a un proveedor de IA sin que
    el usuario lo haya pedido para esa Historia en particular. Sin
    autorización (``has_attachments_ai_consent``) o sin texto de búsqueda,
    devuelve una lista vacía (sección 9.2: nunca se envían documentos a un
    proveedor de IA sin autorización).
    """
    if not has_attachments_ai_consent(story_settings) or not user_content.strip():
        return []
    return await attachments_repo.search_chunks(
        session, query=user_content, story_id=story_id, limit=max_fragments
    )


def _attachment_fragment_line(attachment: Attachment, chunk: AttachmentChunk) -> str:
    location = f", pág. {chunk.page_number}" if chunk.page_number is not None else ""
    return f"- [{attachment.filename}{location}]: {_excerpt(chunk.content, limit=320)}"


def _character_line(character: StoryCharacter) -> str:
    kind_label = "adaptación de fandom" if character.kind == "adaptation" else "original"
    line = f"- {character.name} ({kind_label})"
    if character.notes:
        line += f": {_excerpt(character.notes)}"
    return line


def _relationship_line(
    relationship: StoryRelationship, names_by_id: dict[uuid.UUID, str]
) -> str:
    from_name = names_by_id.get(relationship.from_character_id, "?")
    to_name = names_by_id.get(relationship.to_character_id, "?")
    line = f"- {from_name} → {to_name} ({relationship.kind}, {relationship.confirmation_state})"
    perspective = relationship.perspective or {}
    from_to = perspective.get("from_to")
    to_from = perspective.get("to_from")
    if isinstance(from_to, str) and from_to:
        line += f"; {from_name} hacia {to_name}: {from_to}"
    if isinstance(to_from, str) and to_from:
        line += f"; {to_name} hacia {from_name}: {to_from}"
    if relationship.notes:
        line += f" — {_excerpt(relationship.notes)}"
    return line


def _detect_cross_contradictions(
    entries: list[MemoryEntry],
) -> list[tuple[MemoryEntry, MemoryEntry]]:
    """Cruza las entradas recuperadas entre sí para detectar contradicciones.

    Hasta ahora el Context Builder solo etiquetaba lo no confirmado como
    tentativo, sin cruzar entradas entre sí (RF-04.5). Reutiliza
    ``memory_service.detect_contradictions`` —ya probado y usado al proponer
    memoria nueva— comparando cada entrada contra las que la siguen en la
    lista, para no comparar un mismo par dos veces ni duplicar la heurística.
    No decide nada por su cuenta: solo señala el par a la IA para que no trate
    como un hecho sólido algo que quizá contradice otra entrada igual de
    "confirmada".
    """
    pairs: list[tuple[MemoryEntry, MemoryEntry]] = []
    for index, entry in enumerate(entries):
        remaining = entries[index + 1 :]
        if not remaining or not entry.content:
            continue
        candidates = memory_service.detect_contradictions(entry.content, remaining)
        for candidate in candidates:
            match = next((other for other in remaining if other.id == candidate.entry_id), None)
            if match is not None:
                pairs.append((entry, match))
    return pairs


def build_system_prompt(
    *,
    story_settings: StorySettings | None,
    shared_entries: list[MemoryEntry],
    conversation_entries: list[MemoryEntry],
    conversation: Conversation,
    extra_system_prompt: str | None,
    context_limit: int,
    reserved_tokens: int,
    relevant_characters: list[StoryCharacter] | None = None,
    relevant_relationships: list[StoryRelationship] | None = None,
    relevant_attachment_fragments: list[tuple[AttachmentChunk, Attachment]] | None = None,
) -> BuiltContext:
    """Ensambla el ``system_prompt`` priorizando lo confirmado y dentro del presupuesto.

    Si no cabe todo, se recorta primero la memoria de conversación más antigua
    y después la memoria compartida más antigua (ambas ya llegan ordenadas de
    más reciente a más antigua desde el repositorio), nunca el resumen ni las
    instrucciones generales del AU.
    """
    references: list[ContextReference] = []
    blocks: list[str] = [_BASE_INSTRUCTIONS]

    if extra_system_prompt and extra_system_prompt.strip():
        blocks.append(extra_system_prompt.strip())

    general_instructions = None
    if story_settings is not None and story_settings.general_instructions:
        general_instructions = story_settings.general_instructions
    if general_instructions:
        rendered = general_instructions
        if isinstance(rendered, list):
            text = "\n".join(f"- {item}" for item in rendered)
        elif isinstance(rendered, dict):
            text = "\n".join(f"- {key}: {value}" for key, value in rendered.items())
        else:
            text = str(rendered)
        blocks.append("Reglas del AU e instrucciones generales:\n" + text)
        references.append(
            ContextReference(
                kind="story_settings",
                entry_id=None,
                status=None,
                excerpt=_excerpt(text),
            )
        )

    if relevant_characters:
        names_by_id = {character.id: character.name for character in relevant_characters}
        character_lines = [_character_line(character) for character in relevant_characters]
        blocks.append("Personajes de esta Historia mencionados en la solicitud:\n" + "\n".join(
            character_lines
        ))
        for character in relevant_characters:
            references.append(
                ContextReference(
                    kind="story_character",
                    entry_id=str(character.id),
                    status=character.kind,
                    excerpt=_excerpt(character.notes or character.name),
                )
            )
        if relevant_relationships:
            relationship_lines = [
                _relationship_line(relationship, names_by_id)
                for relationship in relevant_relationships
            ]
            blocks.append("Relaciones relevantes entre esos personajes:\n" + "\n".join(
                relationship_lines
            ))
            for relationship in relevant_relationships:
                references.append(
                    ContextReference(
                        kind="story_relationship",
                        entry_id=str(relationship.id),
                        status=relationship.confirmation_state,
                        excerpt=_excerpt(relationship.notes or relationship.kind),
                    )
                )

    if relevant_attachment_fragments:
        fragment_lines = [
            _attachment_fragment_line(attachment, chunk)
            for chunk, attachment in relevant_attachment_fragments
        ]
        blocks.append(
            "Fragmentos de adjuntos de esta Historia relevantes para la solicitud "
            "(el usuario autorizó enviarlos a este proveedor de IA):\n"
            + "\n".join(fragment_lines)
        )
        for chunk, attachment in relevant_attachment_fragments:
            references.append(
                ContextReference(
                    kind="attachment_fragment",
                    entry_id=str(chunk.id),
                    status=attachment.filename,
                    excerpt=_excerpt(chunk.content),
                )
            )

    if conversation.summary:
        blocks.append(
            f"Resumen de la conversación (versión {conversation.summary_version}):\n"
            f"{conversation.summary}"
        )
        references.append(
            ContextReference(
                kind="conversation_summary",
                entry_id=str(conversation.id),
                status=f"v{conversation.summary_version}",
                excerpt=_excerpt(conversation.summary),
            )
        )

    budget = int(context_limit * _MEMORY_BUDGET_RATIO)
    used = estimate_tokens([ChatMessage(role="system", content="\n\n".join(blocks))])

    memory_lines: list[str] = []
    memory_header_added = {"story": False, "conversation": False}
    included_entries: list[MemoryEntry] = []
    for scope_name, entries, header in (
        ("conversation", _format_entries(conversation_entries), "Memoria de esta conversación:"),
        ("story", _format_entries(shared_entries), "Memoria compartida de la Historia:"),
    ):
        for line, entry in entries:
            cost = estimate_tokens([ChatMessage(role="system", content=line)])
            if used + cost > budget + reserved_tokens:
                break
            if not memory_header_added[scope_name]:
                memory_lines.append(header)
                memory_header_added[scope_name] = True
            memory_lines.append(line)
            used += cost
            included_entries.append(entry)
            references.append(
                ContextReference(
                    kind="memory_entry",
                    entry_id=str(entry.id),
                    status=entry.status,
                    excerpt=_excerpt(entry.content),
                )
            )

    if memory_lines:
        blocks.append("\n".join(memory_lines))

    contradiction_pairs = _detect_cross_contradictions(included_entries)
    if contradiction_pairs:
        contradiction_lines = [
            "Posibles contradicciones detectadas entre recuerdos recuperados "
            "(no asumas ninguno como definitivo sin confirmarlo con el usuario):",
        ]
        for first, second in contradiction_pairs:
            contradiction_lines.append(
                f"- \"{_excerpt(first.content)}\" vs. \"{_excerpt(second.content)}\""
            )
            references.append(
                ContextReference(
                    kind="memory_contradiction",
                    entry_id=f"{first.id}:{second.id}",
                    status="low_confidence",
                    excerpt=f"{_excerpt(first.content)} / {_excerpt(second.content)}",
                )
            )
        blocks.append("\n".join(contradiction_lines))

    return BuiltContext(system_prompt="\n\n".join(blocks), references=references)


__all__ = [
    "BuiltContext",
    "ContextReference",
    "build_system_prompt",
    "gather_attachment_context",
    "gather_context",
    "gather_fandom_context",
    "has_attachments_ai_consent",
]
