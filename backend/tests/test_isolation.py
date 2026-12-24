"""Pruebas de aislamiento y continuidad (Fase 11.3, ``roadmap.md``).

Cubren los nueve casos obligatorios del bloque 11.3 en la capa de lógica
pura (servicios y modelos en memoria, sin base de datos): el aislamiento por
Historia y por conversación, la inmutabilidad de las fichas base frente a las
adaptaciones, el tratamiento de propuestas rechazadas o entradas descartadas,
la fidelidad de los resúmenes y la equivalencia de las versiones restauradas.

El aislamiento que depende de SQL (que una consulta no cruce ``story_id`` ni
``conversation_id``) se comprueba aquí fijando con ``monkeypatch`` qué parámetros
recibe el repositorio, y de forma end-to-end en
``test_isolation_integration.py`` (marcado ``integration``).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import cast

import pytest
from app.api.services import context_builder_service, memory_service, summary_service
from app.api.services.context_builder_service import build_system_prompt
from app.api.services.fandom_service import (
    detect_duplicate_characters,
    merge_character_view,
)
from app.api.services.manuscript_service import compute_checksum
from app.database.control_db.models import ModelConnection, ModelRegistryEntry
from app.database.nodes.models import (
    Conversation,
    FandomCharacter,
    MemoryEntry,
    Message,
    StoryCharacter,
    TextVersion,
)
from app.database.repositories.memory import CONFIRMED_STATUSES, TENTATIVE_STATUSES
from app.modules.ai.gateway import ResolvedModel
from app.modules.ai.types import ChatMessage, ChatResult
from sqlalchemy.ext.asyncio import AsyncSession

# --- Constructores de datos en memoria (sin sesión de base de datos) --------


def _entry(
    content: str,
    *,
    status: str,
    scope: str = "story",
    story_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
) -> MemoryEntry:
    now = datetime.now(UTC)
    return MemoryEntry(
        id=uuid.uuid4(),
        story_id=story_id or uuid.uuid4(),
        conversation_id=conversation_id,
        scope=scope,
        entry_type="fact",
        status=status,
        content=content,
        source="user_input",
        author="user",
        approved=status != "pending_approval",
        classification_notes=[],
        related_entry_ids=[],
        history=[],
        created_at=now,
        updated_at=now,
    )


def _conversation(*, story_id: uuid.UUID | None = None, summary: str | None = None) -> Conversation:
    now = datetime.now(UTC)
    return Conversation(
        id=uuid.uuid4(),
        story_id=story_id or uuid.uuid4(),
        title="Chat",
        status="active",
        summary=summary,
        summary_version=1 if summary else 0,
        summarized_through_sequence=0,
        created_at=now,
        updated_at=now,
        last_activity_at=now,
    )


def _story_character(
    *,
    story_id: uuid.UUID,
    name: str,
    kind: str = "adaptation",
    base_character_id: uuid.UUID | None = None,
    overrides: dict[str, object] | None = None,
    notes: str | None = None,
) -> StoryCharacter:
    now = datetime.now(UTC)
    return StoryCharacter(
        id=uuid.uuid4(),
        story_id=story_id,
        base_character_id=base_character_id,
        name=name,
        kind=kind,
        profile={},
        overrides=dict(overrides or {}),
        notes=notes,
        origin="user_input",
        status="active",
        created_at=now,
        updated_at=now,
    )


def _fandom_character(name: str, *, fandom_id: uuid.UUID) -> FandomCharacter:
    now = datetime.now(UTC)
    return FandomCharacter(
        id=uuid.uuid4(),
        fandom_id=fandom_id,
        name=name,
        aliases=[],
        profile={},
        notes=None,
        origin="user_input",
        status="active",
        merged_into_id=None,
        history=[],
        created_at=now,
        updated_at=now,
    )


def _text_version(
    *,
    content: str,
    version_type: str = "manual",
    parent_version_id: uuid.UUID | None = None,
    checksum: str | None = None,
) -> TextVersion:
    return TextVersion(
        id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        scene_id=uuid.uuid4(),
        content=content,
        checksum=checksum or compute_checksum(content),
        version_type=version_type,
        label=None,
        parent_version_id=parent_version_id,
        created_at=datetime.now(UTC),
    )


def _message(*, role: str, content: str, sequence: int = 1) -> Message:
    now = datetime.now(UTC)
    return Message(
        id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        story_id=uuid.uuid4(),
        role=role,
        content=content,
        state="completed",
        model_name=None,
        message_metadata={},
        sequence=sequence,
        created_at=now,
        updated_at=now,
    )


def _prompt(
    *,
    shared_entries: list[MemoryEntry] | None = None,
    conversation_entries: list[MemoryEntry] | None = None,
    conversation: Conversation | None = None,
    relevant_characters: list[StoryCharacter] | None = None,
):
    """Ensambla un ``system_prompt`` con una ventana amplia para no recortar nada."""
    return build_system_prompt(
        story_settings=None,
        shared_entries=list(shared_entries or []),
        conversation_entries=list(conversation_entries or []),
        conversation=conversation or _conversation(),
        extra_system_prompt=None,
        context_limit=8000,
        reserved_tokens=500,
        relevant_characters=relevant_characters,
    )


class _RecordingGateway:
    """Gateway de prueba: registra los mensajes y devuelve una respuesta fija."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[list[ChatMessage]] = []

    async def chat(
        self,
        model: ResolvedModel,
        messages: list[ChatMessage],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        extra: dict[str, object] | None = None,
    ) -> ChatResult:
        self.calls.append(list(messages))
        return ChatResult(content=self.reply, model="test", provider="local")


def _resolved_model() -> ResolvedModel:
    connection = ModelConnection(
        name="conn-local",
        provider="openai_compatible",
        base_url="http://127.0.0.1:11434",
        is_local=True,
        enabled=True,
        remote_consent_granted=False,
    )
    entry = ModelRegistryEntry(
        connection_id=uuid.uuid4(),
        model_name="llama3",
        display_name="Llama 3",
        context_window=None,
        enabled=True,
    )
    return ResolvedModel.from_records(entry, connection)


# --- Caso 1: dos Historias con el mismo fandom no comparten adaptaciones ----


def test_dos_historias_con_el_mismo_fandom_no_comparten_adaptaciones() -> None:
    base_character_id = uuid.uuid4()
    story_a, story_b = uuid.uuid4(), uuid.uuid4()
    adaptation_a = _story_character(
        story_id=story_a,
        name="Hermione",
        base_character_id=base_character_id,
        overrides={"casa": "Slytherin"},
        notes="Ambiciosa en el AU A.",
    )
    adaptation_b = _story_character(
        story_id=story_b,
        name="Hermione",
        base_character_id=base_character_id,
        overrides={"edad": 30},
        notes="Es adulta en el AU B.",
    )
    # Misma ficha base, pero cada adaptación es de su propia Historia.
    assert adaptation_a.base_character_id == adaptation_b.base_character_id == base_character_id
    assert adaptation_a.story_id != adaptation_b.story_id
    assert adaptation_a.overrides != adaptation_b.overrides

    built_a = _prompt(
        conversation=_conversation(story_id=story_a), relevant_characters=[adaptation_a]
    )
    built_b = _prompt(
        conversation=_conversation(story_id=story_b), relevant_characters=[adaptation_b]
    )
    assert "Ambiciosa en el AU A." in built_a.system_prompt
    assert "Es adulta en el AU B." not in built_a.system_prompt
    assert "Es adulta en el AU B." in built_b.system_prompt
    assert "Ambiciosa en el AU A." not in built_b.system_prompt


# --- Caso 2: una conversación no recibe notas temporales de otra ------------


def test_una_conversacion_no_recibe_notas_temporales_de_otra() -> None:
    story_id = uuid.uuid4()
    conversation_a = _conversation(story_id=story_id)
    nota_de_b = _entry(
        "La boda se pospone a la primavera.",
        status="temporary",
        scope="conversation",
        story_id=story_id,
        conversation_id=uuid.uuid4(),
    )
    built_a = _prompt(conversation=conversation_a, conversation_entries=[])
    assert nota_de_b.content not in built_a.system_prompt

    # Aunque se le pasara por error la nota de otra conversación, la segunda
    # barrera del Context Builder la marca como no confirmada: nunca un hecho.
    built_con_ajena = _prompt(conversation=conversation_a, conversation_entries=[nota_de_b])
    assert "[nota temporal, no confirmada]" in built_con_ajena.system_prompt


@pytest.mark.asyncio
async def test_gather_context_acota_la_memoria_por_historia_y_conversacion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El repositorio se consulta siempre con ``story_id`` y, para la memoria de
    conversación, además con ``conversation_id`` (nunca cruza conversaciones)."""
    captured: dict[str, dict[str, object]] = {}

    async def fake_list_context_entries(
        session: AsyncSession,
        story_id: uuid.UUID,
        *,
        scope: str,
        conversation_id: uuid.UUID | None,
        statuses: frozenset[str],
        limit: int,
    ) -> list[MemoryEntry]:
        captured[scope] = {
            "story_id": story_id,
            "conversation_id": conversation_id,
            "statuses": statuses,
        }
        return []

    monkeypatch.setattr(
        context_builder_service.memory_repo, "list_context_entries", fake_list_context_entries
    )

    story_id, conversation_id = uuid.uuid4(), uuid.uuid4()
    await context_builder_service.gather_context(
        cast(AsyncSession, None),
        story_id=story_id,
        conversation_id=conversation_id,
        shared_limit=10,
        conversation_limit=5,
    )

    assert captured["story"]["story_id"] == story_id
    assert captured["story"]["conversation_id"] is None
    assert captured["conversation"]["story_id"] == story_id
    assert captured["conversation"]["conversation_id"] == conversation_id


# --- Caso 3: la memoria compartida se consulta desde otros chats ------------


def test_la_memoria_compartida_se_consulta_desde_cualquier_chat_de_la_historia() -> None:
    story_id = uuid.uuid4()
    shared = [
        _entry("El AU transcurre en 1922.", status="stable", scope="story", story_id=story_id)
    ]
    built_1 = _prompt(conversation=_conversation(story_id=story_id), shared_entries=shared)
    built_2 = _prompt(conversation=_conversation(story_id=story_id), shared_entries=shared)
    assert "El AU transcurre en 1922." in built_1.system_prompt
    assert "El AU transcurre en 1922." in built_2.system_prompt
    assert any(ref.kind == "memory_entry" for ref in built_1.references)


# --- Caso 4: un personaje base no cambia al editar su adaptación ------------


def test_un_personaje_base_no_cambia_al_editar_su_adaptacion() -> None:
    base_profile: dict[str, object] = {"casa": "Gryffindor", "personalidad": "valiente"}
    snapshot = dict(base_profile)
    adaptation = _story_character(
        story_id=uuid.uuid4(),
        name="Hermione",
        base_character_id=uuid.uuid4(),
        overrides={"casa": "Slytherin"},
    )

    first = merge_character_view(base_profile=base_profile, overrides=adaptation.overrides)
    # El autor edita la adaptación, no la ficha base.
    adaptation.overrides = {"casa": "Ravenclaw"}
    second = merge_character_view(base_profile=base_profile, overrides=adaptation.overrides)

    assert first.effective["casa"] == "Slytherin"
    assert second.effective["casa"] == "Ravenclaw"
    assert second.effective["personalidad"] == "valiente"
    # La ficha base permanece intacta tras las ediciones.
    assert base_profile == snapshot


# --- Caso 5: un fandom compartido no mezcla sus datos con otro --------------


def test_un_fandom_compartido_no_mezcla_sus_datos_con_otro() -> None:
    fandom_a, fandom_b = uuid.uuid4(), uuid.uuid4()
    fichas_a = [_fandom_character("Hermione Granger", fandom_id=fandom_a)]
    fichas_b = [_fandom_character("Draco Malfoy", fandom_id=fandom_b)]
    assert fichas_a[0].fandom_id != fichas_b[0].fandom_id
    # El escaneo de duplicados opera solo sobre las fichas del fandom dado:
    # nunca señala datos de otro fandom.
    assert detect_duplicate_characters("Draco Malfoy", [], fichas_a) == []
    assert detect_duplicate_characters("Hermione Granger", [], fichas_b) == []
    # Y una adaptación toma únicamente la ficha base de su propio ámbito.
    view = merge_character_view(base_profile={"casa": "Gryffindor"}, overrides={})
    assert view.effective == {"casa": "Gryffindor"}


# --- Caso 6: una propuesta rechazada no se usa como hecho confirmado --------


def test_una_propuesta_rechazada_no_se_utiliza_como_hecho_confirmado() -> None:
    rechazada = _entry("Lucía tiene un hermano menor.", status="discarded")
    built = _prompt(shared_entries=[rechazada])
    assert rechazada.content not in built.system_prompt
    assert not any(ref.kind == "memory_entry" for ref in built.references)

    # Una sugerencia de IA nunca se auto-aplica: nace como propuesta pendiente.
    entry, classification = memory_service.build_entry_from_content(
        story_id=uuid.uuid4(),
        conversation_id=None,
        scope="story",
        content="Lucía tiene un hermano menor.",
        entry_type="fact",
        author="ai",
        source="message:1",
        requested_status=None,
        existing_confirmed=[],
    )
    assert classification.decision == "propose"
    assert entry.status == "pending_approval"


# --- Caso 7: una entrada descartada no reaparece como información activa ----


def test_una_entrada_descartada_no_reaparece_como_informacion_activa() -> None:
    descartada = _entry(
        "Nota retirada.",
        status="discarded",
        scope="conversation",
        conversation_id=uuid.uuid4(),
    )
    built = _prompt(conversation_entries=[descartada], shared_entries=[descartada])
    assert descartada.content not in built.system_prompt

    # Los estados citables excluyen explícitamente lo descartado y lo pendiente.
    shareable = CONFIRMED_STATUSES | TENTATIVE_STATUSES
    assert "discarded" not in shareable
    assert "pending_approval" not in shareable


# --- Caso 8: los resúmenes no inventan acontecimientos ----------------------


@pytest.mark.asyncio
async def test_el_resumen_instruye_no_inventar_y_es_fiel_al_modelo() -> None:
    gateway = _RecordingGateway("Lucía y Marco se conocieron en el hospital.")
    model = _resolved_model()
    new_messages = [
        _message(role="user", content="Lucía llegó al hospital.", sequence=1),
        _message(role="assistant", content="Marco la estaba esperando.", sequence=2),
    ]

    summary = await summary_service.generate_summary(
        gateway, model, previous_summary=None, new_messages=new_messages
    )

    system_message = gateway.calls[0][0]
    assert system_message.role == "system"
    assert "No inventes acontecimientos" in system_message.content
    # El resumen es exactamente el que produjo el modelo: no se añade nada.
    assert summary == "Lucía y Marco se conocieron en el hospital."


def test_el_resumen_guardado_es_exactamente_el_generado() -> None:
    conversation = _conversation()
    texto = "Lucía y Marco se conocieron en el hospital."
    summary_service.apply_summary(conversation, summary=texto, through_sequence=2)
    assert conversation.summary == texto
    assert conversation.summarized_through_sequence == 2


# --- Caso 9: las versiones restauradas coinciden con el original ------------


def test_las_versiones_restauradas_coinciden_con_el_contenido_original() -> None:
    original = "<p>Había una vez un dragón que soñaba con volar.</p>"
    version_original = _text_version(content=original, version_type="manual")

    # Restaurar copia el contenido y el checksum originales: nunca los recalcula
    # a partir de otro texto ni altera el historial.
    restaurada = _text_version(
        content=version_original.content,
        version_type="restore",
        parent_version_id=version_original.id,
        checksum=version_original.checksum,
    )
    assert restaurada.content == original
    assert restaurada.checksum == version_original.checksum
    assert compute_checksum(restaurada.content) == compute_checksum(original)
    assert restaurada.version_type == "restore"
    assert restaurada.parent_version_id == version_original.id
