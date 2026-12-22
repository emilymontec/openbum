"""Fandoms, personajes base y adaptaciones por Historia (Fase 5).

Resuelve ADR-0011 (residencia de las fichas base de fandom): viven en un
**nodo de referencia** designado en ``routing_config.policy_params``
(``fandom_reference_node_id``), nunca en el nodo de cada Historia. Las
Historias solo guardan una referencia (``fandom_id`` / ``base_character_id``)
y sus adaptaciones locales, en su propio nodo.

También contiene las heurísticas de detección de duplicados (RF-05.1/05.3) y
la vista de personaje efectivo que combina una ficha base con las
``overrides`` de una Historia sin copiar ni modificar la ficha base
(RF-05.4, criterio de salida de la Fase 5).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.services.memory_service import tokenize
from app.core.config import get_settings
from app.core.exceptions import NoNodeAvailableError, NotFoundError
from app.database import router as storage_router
from app.database.control_db.models import RoutingConfig as RoutingConfigModel
from app.database.control_db.models import StorageNode
from app.database.nodes.models import Fandom, FandomCharacter, Story, StoryFandom
from app.database.repositories import control as control_repo
from app.database.repositories import fandoms as fandoms_repo
from app.database.repositories import stories as stories_repo
from app.shared.utils import utc_now

#: Similitud de tokens del nombre (y alias) a partir de la cual dos personajes
#: o fandoms se consideran posibles duplicados (heurística local, sin IA).
_DUPLICATE_NAME_SIMILARITY_THRESHOLD = 0.6


def _name_tokens(*names: str) -> set[str]:
    tokens: set[str] = set()
    for name in names:
        if name:
            tokens |= tokenize(name)
    return tokens


def _similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


@dataclass(slots=True)
class DuplicateCandidate:
    """Posible duplicado detectado por nombre/alias (requiere revisión humana)."""

    entry_id: uuid.UUID
    name: str
    similarity: float


def detect_duplicate_characters(
    name: str,
    aliases: list[str],
    existing: list[FandomCharacter],
    *,
    exclude_id: uuid.UUID | None = None,
    threshold: float = _DUPLICATE_NAME_SIMILARITY_THRESHOLD,
) -> list[DuplicateCandidate]:
    """Heurística de duplicados por nombre y alias (RF-05.3).

    No fusiona nada por sí sola: solo señala candidatos para que el usuario
    confirme la fusión mediante una operación revisable.
    """
    candidate_tokens = _name_tokens(name, *aliases)
    found: list[DuplicateCandidate] = []
    for entry in existing:
        if exclude_id is not None and entry.id == exclude_id:
            continue
        if entry.status == "merged":
            continue
        existing_tokens = _name_tokens(entry.name, *entry.aliases)
        similarity = _similarity(candidate_tokens, existing_tokens)
        if similarity >= threshold:
            found.append(
                DuplicateCandidate(
                    entry_id=entry.id, name=entry.name, similarity=round(similarity, 4)
                )
            )
    return sorted(found, key=lambda c: c.similarity, reverse=True)


def detect_duplicate_fandoms(
    name: str,
    existing: list[Fandom],
    *,
    exclude_id: uuid.UUID | None = None,
    threshold: float = _DUPLICATE_NAME_SIMILARITY_THRESHOLD,
) -> list[DuplicateCandidate]:
    """Heurística de duplicados por nombre a nivel de fandom (RF-05.1).

    Mismo enfoque que ``detect_duplicate_characters``, sin aliases (el modelo
    ``Fandom`` no los tiene): nunca fusiona nada por sí sola, solo señala
    candidatos para que el usuario confirme la fusión.
    """
    candidate_tokens = _name_tokens(name)
    found: list[DuplicateCandidate] = []
    for entry in existing:
        if exclude_id is not None and entry.id == exclude_id:
            continue
        if entry.status == "merged":
            continue
        similarity = _similarity(candidate_tokens, _name_tokens(entry.name))
        if similarity >= threshold:
            found.append(
                DuplicateCandidate(
                    entry_id=entry.id, name=entry.name, similarity=round(similarity, 4)
                )
            )
    return sorted(found, key=lambda c: c.similarity, reverse=True)


async def find_stories_using_fandom(
    control_session: AsyncSession, fandom_id: uuid.UUID
) -> list[tuple[Story, StoryFandom]]:
    """Busca, en todos los nodos de Historia, qué Historias usan este fandom.

    Consulta cruzada entre nodos (RF-05.1, "mostrar Historias asociadas" y
    comprobar dependencias antes de borrar): ``StoryFandom`` vive en el nodo
    de cada Historia, nunca en el nodo de referencia de fandoms (ADR-0011),
    así que no hay una única tabla que responda esto. No existe todavía un
    catálogo/índice central entre nodos (ver Fase 4.5, búsqueda entre nodos,
    pendiente), así que se recorre cada nodo activo; aceptable mientras el
    número de nodos sea pequeño.
    """
    result = await control_session.execute(
        select(StorageNode).where(StorageNode.state.in_(("active", "readonly", "full")))
    )
    nodes = list(result.scalars().all())
    found: list[tuple[Story, StoryFandom]] = []
    for node in nodes:
        connection = await storage_router.build_connection(node)
        async with storage_router.open_node_session(connection) as node_session:
            links = await fandoms_repo.list_story_fandoms_by_fandom_id(node_session, fandom_id)
            if not links:
                continue
            stories = await stories_repo.list_stories_by_ids(
                node_session, [link.story_id for link in links]
            )
            stories_by_id = {story.id: story for story in stories}
            for link in links:
                story = stories_by_id.get(link.story_id)
                if story is not None:
                    found.append((story, link))
    return found


def history_snapshot(*, change: str, by: str, previous: dict[str, object]) -> dict[str, object]:
    """Registro de historial previo a una fusión o corrección (procedencia, RF-05.2)."""
    return {"at": utc_now().isoformat(), "by": by, "change": change, "previous": previous}


@dataclass(slots=True)
class EffectiveCharacterView:
    """Vista de lectura de un personaje: base + adaptación, sin mezclarlas en disco.

    ``effective`` es la combinación en memoria de la ficha base (``base``) con
    las ``overrides`` de la Historia; nunca se persiste así, de modo que
    editar la adaptación jamás modifica la ficha base (criterio de salida de
    la Fase 5).
    """

    base: dict[str, object] | None
    overrides: dict[str, object]
    effective: dict[str, object] = field(default_factory=dict)


def merge_character_view(
    *, base_profile: dict[str, object] | None, overrides: dict[str, object]
) -> EffectiveCharacterView:
    """Combina la ficha base con las overrides de la Historia (solo en memoria)."""
    effective: dict[str, object] = dict(base_profile or {})
    effective.update(overrides)
    return EffectiveCharacterView(base=base_profile, overrides=overrides, effective=effective)


# ---------------------------------------------------------------------------
# ADR-0011: residencia del nodo de referencia de fandoms
# ---------------------------------------------------------------------------


async def get_reference_node_id(control_session: AsyncSession) -> uuid.UUID | None:
    """``fandom_reference_node_id`` configurado, si existe."""
    config = await control_repo.get_routing_config(control_session)
    if config is None or not config.policy_params:
        return None
    raw = config.policy_params.get("fandom_reference_node_id")
    if not raw:
        return None
    return raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw))


async def _get_or_create_routing_config(control_session: AsyncSession) -> RoutingConfigModel:
    config = await control_repo.get_routing_config(control_session)
    if config is not None:
        return config
    settings = get_settings()
    config = RoutingConfigModel(
        active_policy=settings.default_placement_policy,
        capacity_warning_percent=settings.capacity_warning_percent,
        auto_assign_enabled=True,
        policy_params={},
    )
    await control_repo.add_routing_config(control_session, config)
    return config


async def set_reference_node_id(control_session: AsyncSession, node_id: uuid.UUID) -> StorageNode:
    """Fija explícitamente el nodo de referencia de fandoms (administración)."""
    node = await control_session.get(StorageNode, node_id)
    if node is None:
        raise NotFoundError(
            "El nodo indicado no está registrado", details={"node_id": str(node_id)}
        )
    config = await _get_or_create_routing_config(control_session)
    config.policy_params = {
        **(config.policy_params or {}),
        "fandom_reference_node_id": str(node_id),
    }
    await control_session.commit()
    return node


async def ensure_reference_node_id(control_session: AsyncSession) -> uuid.UUID:
    """Devuelve el nodo de referencia, asignándolo automáticamente si falta.

    ADR-0011 deja la elección inicial sin definir; por defecto se usa el nodo
    activo más antiguo registrado y la elección se persiste para que sea
    estable en adelante. Un administrador puede cambiarla luego explícitamente
    con ``set_reference_node_id``.
    """
    existing = await get_reference_node_id(control_session)
    if existing is not None:
        return existing

    result = await control_session.execute(
        select(StorageNode)
        .where(StorageNode.state.in_(("active", "readonly")))
        .order_by(StorageNode.created_at.asc())
        .limit(1)
    )
    node = result.scalar_one_or_none()
    if node is None:
        raise NoNodeAvailableError(
            "No hay ningún nodo activo disponible para designarlo nodo de referencia de "
            "fandoms (ADR-0011); registra o activa un nodo primero."
        )
    config = await _get_or_create_routing_config(control_session)
    config.policy_params = {
        **(config.policy_params or {}),
        "fandom_reference_node_id": str(node.id),
    }
    await control_session.commit()
    return node.id


__all__ = [
    "DuplicateCandidate",
    "EffectiveCharacterView",
    "detect_duplicate_characters",
    "detect_duplicate_fandoms",
    "ensure_reference_node_id",
    "find_stories_using_fandom",
    "get_reference_node_id",
    "history_snapshot",
    "merge_character_view",
    "set_reference_node_id",
]
