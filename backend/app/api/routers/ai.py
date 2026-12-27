"""Endpoints del dominio de IA (contrato §10).

Cubre la Fase 3: conexiones con proveedores (locales o remotos) y su
consentimiento de transferencia, registro y activación de modelos, comprobación
de conexión y el primer chat con IA. Las conexiones y los modelos viven en la
Control Database (infraestructura); el chat persiste en el Storage Node de la
Historia, igual que el resto del contenido narrativo.
"""

from __future__ import annotations

import contextlib
import logging
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    AccountGuard,
    ConfirmationDep,
    ControlSessionDep,
    IdempotencyKeyDep,
    PaginationDep,
    QuotaGuard,
)
from app.api.schemas.ai import (
    AiWritingProfileCreate,
    AiWritingProfileRead,
    AiWritingProfileUpdate,
    ChatInput,
    ChatResponse,
    ConnectionProbeResult,
    ModelConnectionCreate,
    ModelConnectionRead,
    ModelConnectionUpdate,
    ModelRead,
    ModelUpdate,
    NarrativeToolRead,
    NarrativeToolRunInput,
    NarrativeToolRunResponse,
    OrchestrateAgentStepRead,
    OrchestrateInput,
    OrchestrateResponse,
    PromptImproveInput,
    PromptImproveResponse,
    PromptTemplateCreate,
    PromptTemplateRead,
    PromptTemplateUpdate,
    RemoteConsentInput,
)
from app.api.schemas.common import Page
from app.api.services import (
    ai_service,
    context_builder_service,
    conversation_service,
    memory_service,
    narrative_tools_service,
    prompt_improver_service,
    summary_service,
)
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.database import router as storage_router
from app.database.control_db.models import StorageNode
from app.database.nodes.models import Message
from app.database.repositories import ai_profiles as ai_profiles_repo
from app.database.repositories import conversations as conversations_repo
from app.database.repositories import memory as memory_repo
from app.database.repositories import prompt_templates as prompt_templates_repo
from app.database.repositories import stories as stories_repo
from app.modules.ai import orchestrator, registry
from app.modules.ai.gateway import get_gateway
from app.shared.utils import utc_now

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["IA"], dependencies=[AccountGuard])


@contextlib.asynccontextmanager
async def _story_node_session(
    session: AsyncSession, story_id: uuid.UUID
) -> AsyncIterator[tuple[StorageNode, AsyncSession]]:
    """Resuelve el nodo de una Historia y abre su sesión narrativa."""
    node, connection = await storage_router.resolve_story_connection(session, story_id)
    async with storage_router.open_node_session(connection) as node_session:
        yield node, node_session


def _extract_uuid(data: dict[str, object], key: str) -> uuid.UUID | None:
    """Lee un UUID opcional desde un JSONB de configuración (``ai_config``).

    Un valor ausente, vacío o con formato inválido se trata como "no asignado"
    en vez de lanzar un error: es configuración opcional, no un contrato.
    """
    raw = data.get(key)
    if not raw:
        return None
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


def _extract_profile_fields(data: dict[str, object]) -> dict[str, str]:
    """Extrae los campos de estilo con valor de cadena no vacío de un JSONB."""
    return {
        field_name: str(value)
        for field_name in ai_profiles_repo.STYLE_FIELDS
        if isinstance(value := data.get(field_name), str) and value
    }


async def _propose_memory_from_user_message(
    node_session: AsyncSession,
    *,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID,
    user_message: Message,
) -> None:
    """Detección proactiva de memoria a partir del mensaje del usuario (RF-04.3).

    Deliberadamente conservadora (ver ``memory_service.detect_memory_candidates``):
    cada candidato se propone como memoria de conversación con ``author="ai"``,
    lo que ``memory_service.classify_candidate`` fuerza siempre a
    ``pending_approval`` — nunca se aplica automáticamente. Es best-effort: un
    fallo aquí no debe invalidar el mensaje del asistente ya generado.
    """
    candidates = memory_service.detect_memory_candidates(user_message.content)
    if not candidates:
        return
    try:
        existing_confirmed = await memory_repo.list_confirmed_subjects(
            node_session, story_id, scope="conversation", conversation_id=conversation_id
        )
        for candidate in candidates:
            entry, _classification = memory_service.build_entry_from_content(
                story_id=story_id,
                conversation_id=conversation_id,
                scope="conversation",
                content=candidate,
                entry_type="fact",
                author="ai",
                source=f"message:{user_message.id}",
                requested_status=None,
                existing_confirmed=existing_confirmed,
            )
            await memory_repo.add_entry(node_session, entry)
        await node_session.commit()
    except Exception:
        logger.warning(
            "memory.proactive_detection_failed story_id=%s conversation_id=%s",
            story_id,
            conversation_id,
        )
        await node_session.rollback()


# ---------------------------------------------------------------------------
# Conexiones
# ---------------------------------------------------------------------------


@router.get(
    "/connections",
    response_model=Page[ModelConnectionRead],
    summary="Lista las conexiones de IA",
)
async def list_connections_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    is_local: bool | None = None,
    enabled: bool | None = None,
    sort: str | None = None,
) -> Page[ModelConnectionRead]:
    """Lista las conexiones registradas con filtros opcionales."""
    connections, total = await registry.list_connections(
        session,
        is_local=is_local,
        enabled=enabled,
        limit=pagination.limit,
        offset=pagination.offset,
        sort=sort,
    )
    return Page[ModelConnectionRead](
        items=[ai_service.connection_read(connection) for connection in connections],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/connections",
    response_model=ModelConnectionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registra una conexión de IA",
)
async def create_connection_endpoint(
    payload: ModelConnectionCreate,
    session: ControlSessionDep,
    idempotency_key: IdempotencyKeyDep,
) -> ModelConnectionRead:
    """Registra una conexión. La credencial se cifra y nunca se devuelve."""
    connection = await registry.create_connection(
        session,
        payload=payload.model_dump(),
        api_key=payload.api_key,
        idempotency_key=idempotency_key,
    )
    return ai_service.connection_read(connection)


@router.get(
    "/connections/{connection_id}",
    response_model=ModelConnectionRead,
    summary="Consulta una conexión",
)
async def get_connection_endpoint(
    connection_id: uuid.UUID, session: ControlSessionDep
) -> ModelConnectionRead:
    """Devuelve una conexión sin exponer la credencial."""
    connection = await registry.get_connection(session, connection_id)
    return ai_service.connection_read(connection)


@router.patch(
    "/connections/{connection_id}",
    response_model=ModelConnectionRead,
    summary="Edita una conexión",
)
async def update_connection_endpoint(
    connection_id: uuid.UUID,
    payload: ModelConnectionUpdate,
    session: ControlSessionDep,
) -> ModelConnectionRead:
    """Edita una conexión. ``api_key`` es opcional; ``clear_api_key`` la borra."""
    data = payload.model_dump(exclude_unset=True)
    api_key = data.pop("api_key", None)
    clear_api_key = bool(data.pop("clear_api_key", False))
    connection = await registry.update_connection(
        session,
        connection_id,
        payload=data,
        api_key=api_key,
        clear_api_key=clear_api_key,
    )
    return ai_service.connection_read(connection)


@router.delete(
    "/connections/{connection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina una conexión",
)
async def delete_connection_endpoint(
    connection_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    """Elimina una conexión y, en cascada, sus modelos registrados."""
    await registry.delete_connection(session, connection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/connections/{connection_id}/probe",
    response_model=ConnectionProbeResult,
    summary="Comprueba la conexión y descubre modelos",
)
async def probe_connection_endpoint(
    connection_id: uuid.UUID, session: ControlSessionDep
) -> ConnectionProbeResult:
    """Comprueba conectividad, descubre modelos y actualiza el registro."""
    outcome = await registry.probe_connection(session, connection_id)
    return ai_service.probe_result(outcome)


@router.post(
    "/connections/{connection_id}/consent",
    response_model=ModelConnectionRead,
    summary="Otorga o revoca el consentimiento remoto",
)
async def remote_consent_endpoint(
    connection_id: uuid.UUID,
    payload: RemoteConsentInput,
    session: ControlSessionDep,
) -> ModelConnectionRead:
    """Registra la autorización explícita de envío a un proveedor remoto (RF-08.5)."""
    connection = await registry.set_remote_consent(session, connection_id, payload.granted)
    return ai_service.connection_read(connection)


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------


@router.get(
    "/models",
    response_model=Page[ModelRead],
    summary="Lista los modelos registrados",
)
async def list_models_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    connection_id: uuid.UUID | None = None,
    enabled: bool | None = None,
    is_local: bool | None = None,
) -> Page[ModelRead]:
    """Lista los modelos con datos de su conexión y su estado observado."""
    models, total = await registry.list_models(
        session,
        connection_id=connection_id,
        enabled=enabled,
        is_local=is_local,
        limit=pagination.limit,
        offset=pagination.offset,
    )
    return Page[ModelRead](
        items=[ai_service.model_read(model) for model in models],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get(
    "/models/selectable",
    response_model=Page[ModelRead],
    summary="Lista los modelos seleccionables",
)
async def list_selectable_models_endpoint(
    session: ControlSessionDep, pagination: PaginationDep
) -> Page[ModelRead]:
    """Modelos activos de conexiones activas, listos para usar en el chat."""
    models = await registry.enabled_models(session)
    total = len(models)
    page = models[pagination.offset : pagination.offset + pagination.limit]
    return Page[ModelRead](
        items=[ai_service.model_read(model) for model in page],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.patch(
    "/models/{model_id}",
    response_model=ModelRead,
    summary="Edita un modelo registrado",
)
async def update_model_endpoint(
    model_id: uuid.UUID, payload: ModelUpdate, session: ControlSessionDep
) -> ModelRead:
    """Ajusta el nombre visible, la ventana de contexto, capacidades o estado."""
    data = payload.model_dump(exclude_unset=True)
    entry = await registry.update_model(session, model_id, payload=data)
    connection = await registry.get_connection(session, entry.connection_id)
    return ai_service.model_read(registry.GatewayModel(entry=entry, connection=connection))


# ---------------------------------------------------------------------------
# Perfiles de escritura globales (Fase 8, ADR-0020)
# ---------------------------------------------------------------------------


def _writing_profile_read(profile: object) -> AiWritingProfileRead:
    return AiWritingProfileRead.model_validate(profile)


@router.get(
    "/writing-profiles",
    response_model=Page[AiWritingProfileRead],
    summary="Lista los perfiles de escritura globales",
)
async def list_writing_profiles_endpoint(
    session: ControlSessionDep, pagination: PaginationDep
) -> Page[AiWritingProfileRead]:
    """Perfiles de escritura reutilizables entre Historias (RF-08.14)."""
    profiles, total = await ai_profiles_repo.list_profiles(
        session, limit=pagination.limit, offset=pagination.offset
    )
    return Page[AiWritingProfileRead](
        items=[_writing_profile_read(profile) for profile in profiles],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/writing-profiles",
    response_model=AiWritingProfileRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un perfil de escritura global",
)
async def create_writing_profile_endpoint(
    payload: AiWritingProfileCreate, session: ControlSessionDep
) -> AiWritingProfileRead:
    """Crea un perfil de escritura reutilizable. No es memoria ni contenido narrativo."""
    profile = await ai_profiles_repo.create_profile(session, payload=payload.model_dump())
    return _writing_profile_read(profile)


@router.get(
    "/writing-profiles/{profile_id}",
    response_model=AiWritingProfileRead,
    summary="Consulta un perfil de escritura",
)
async def get_writing_profile_endpoint(
    profile_id: uuid.UUID, session: ControlSessionDep
) -> AiWritingProfileRead:
    """Devuelve un perfil de escritura por su identificador."""
    profile = await ai_profiles_repo.get_profile(session, profile_id)
    return _writing_profile_read(profile)


@router.patch(
    "/writing-profiles/{profile_id}",
    response_model=AiWritingProfileRead,
    summary="Edita un perfil de escritura",
)
async def update_writing_profile_endpoint(
    profile_id: uuid.UUID, payload: AiWritingProfileUpdate, session: ControlSessionDep
) -> AiWritingProfileRead:
    """Edita un perfil de escritura global existente."""
    data = payload.model_dump(exclude_unset=True)
    profile = await ai_profiles_repo.update_profile(session, profile_id, payload=data)
    return _writing_profile_read(profile)


@router.delete(
    "/writing-profiles/{profile_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina un perfil de escritura",
)
async def delete_writing_profile_endpoint(
    profile_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    """Elimina un perfil de escritura global.

    Una Historia que lo referenciaba en ``ai_config['writing_profile_id']``
    simplemente deja de encontrarlo al resolver el perfil fusionado (se trata
    como "sin perfil global", nunca como error).
    """
    await ai_profiles_repo.delete_profile(session, profile_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Conversa con un modelo",
    dependencies=[QuotaGuard],
)
async def chat_endpoint(payload: ChatInput, session: ControlSessionDep) -> ChatResponse:
    """Envía un mensaje a un modelo y persiste la respuesta en la conversación.

    El mensaje del usuario se guarda antes de generar; la respuesta del modelo se
    persiste como mensaje del asistente con el modelo que la produjo. Si el
    proveedor no está disponible, el error se devuelve normalizado y el mensaje
    del usuario permanece guardado.
    """
    settings = get_settings()
    model = await ai_service.resolve_model(session, payload.model_id)
    gateway = get_gateway()
    gateway.ensure_ready(model)

    max_tokens = payload.max_tokens or settings.ai_default_max_tokens

    async with _story_node_session(session, payload.story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, payload.story_id, payload.conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(payload.conversation_id)},
            )

        past, _ = await conversations_repo.list_messages(
            node_session,
            payload.story_id,
            payload.conversation_id,
            limit=payload.history_limit,
            ascending=False,
        )
        history = ai_service.history_from_messages(list(reversed(past)))

        # Context Builder (Fase 4): reglas del AU, memoria pertinente y resumen,
        # siempre acotados a esta Historia y esta conversación (RF-04.5).
        story_settings = await stories_repo.get_story_settings(node_session, payload.story_id)
        shared_entries, conversation_entries = await context_builder_service.gather_context(
            node_session,
            story_id=payload.story_id,
            conversation_id=payload.conversation_id,
            shared_limit=settings.memory_context_shared_limit,
            conversation_limit=settings.memory_context_conversation_limit,
        )
        relevant_characters, relevant_relationships = (
            await context_builder_service.gather_fandom_context(
                node_session, story_id=payload.story_id, user_content=payload.content
            )
        )
        relevant_attachment_fragments = await context_builder_service.gather_attachment_context(
            node_session,
            story_id=payload.story_id,
            story_settings=story_settings,
            user_content=payload.content,
            max_fragments=settings.attachments_context_max_fragments,
        )
        built_context = context_builder_service.build_system_prompt(
            story_settings=story_settings,
            shared_entries=shared_entries,
            conversation_entries=conversation_entries,
            conversation=conversation,
            extra_system_prompt=payload.system_prompt,
            context_limit=model.context_limit,
            reserved_tokens=max_tokens,
            relevant_characters=relevant_characters,
            relevant_relationships=relevant_relationships,
            relevant_attachment_fragments=relevant_attachment_fragments,
        )
        messages = ai_service.build_messages(
            system_prompt=built_context.system_prompt,
            history=history,
            user_content=payload.content,
            context_limit=model.context_limit,
            max_tokens=max_tokens,
        )

        # 1) Persistir el mensaje del usuario antes de generar.
        user_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="user",
            content=payload.content,
            state="completed",
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, user_message)
        now = utc_now()
        conversation.last_activity_at = now
        conversation.updated_at = now
        await node_session.commit()
        await node_session.refresh(user_message)

        # 1.5) Detección proactiva de memoria (Fase 4.3), best-effort: nunca
        #      debe impedir que se genere o persista la respuesta.
        await _propose_memory_from_user_message(
            node_session,
            story_id=payload.story_id,
            conversation_id=payload.conversation_id,
            user_message=user_message,
        )

        # 2) Generar la respuesta a través del Gateway (capa única).
        result = await gateway.chat(
            model,
            messages,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )

        # 3) Persistir la respuesta del asistente con el modelo utilizado.
        #    Las referencias de contexto quedan registradas para poder depurar
        #    qué memoria y qué resumen se usaron en esta respuesta (RF-04.5).
        metadata = ai_service.message_metadata(model, result.usage)
        metadata["context_references"] = [
            {"kind": ref.kind, "entry_id": ref.entry_id, "status": ref.status}
            for ref in built_context.references
        ]
        assistant_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="assistant",
            content=result.content,
            state="completed",
            model_name=result.model or model.model_name,
            message_metadata=metadata,
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, assistant_message)
        conversation.last_activity_at = utc_now()
        await node_session.commit()
        await node_session.refresh(assistant_message)

        # 4) Resumen automático (Fase 4, RF-04.4), best-effort: un fallo aquí no
        #    debe invalidar la respuesta ya generada y persistida.
        total_messages = await conversations_repo.count_messages(
            node_session, payload.conversation_id
        )
        if summary_service.should_update_summary(
            conversation,
            threshold=settings.memory_summary_message_threshold,
            total_messages=total_messages,
        ):
            try:
                pending, _ = await conversations_repo.list_messages(
                    node_session,
                    payload.story_id,
                    payload.conversation_id,
                    limit=total_messages,
                    ascending=True,
                )
                new_messages = [
                    m for m in pending if m.sequence > conversation.summarized_through_sequence
                ]
                if new_messages:
                    summary_text = await summary_service.generate_summary(
                        gateway,
                        model,
                        previous_summary=conversation.summary,
                        new_messages=new_messages,
                    )
                    summary_service.apply_summary(
                        conversation,
                        summary=summary_text,
                        through_sequence=new_messages[-1].sequence,
                    )
                    await node_session.commit()
            except Exception:
                logger.warning(
                    "memory.summary_update_failed story_id=%s conversation_id=%s",
                    payload.story_id,
                    payload.conversation_id,
                )
                await node_session.rollback()

        user_read = conversation_service.message_read(user_message)
        assistant_read = conversation_service.message_read(assistant_message)

    return ChatResponse(
        user_message=user_read,
        assistant_message=assistant_read,
        model=ai_service.chat_model_info(model),
        usage=ai_service.chat_usage(result.usage),
    )


# ---------------------------------------------------------------------------
# Orquestación multiagente (Fase 8, ADR-0020)
# ---------------------------------------------------------------------------


@router.post(
    "/orchestrate",
    response_model=OrchestrateResponse,
    summary="Orquesta razonamiento, escritura y revisión sobre la misma solicitud",
    dependencies=[QuotaGuard],
)
async def orchestrate_endpoint(
    payload: OrchestrateInput, session: ControlSessionDep
) -> OrchestrateResponse:
    """Modo "manual" o "auto" del chat narrativo (RF-08.1-08.5, ADR-0020).

    El modo de un solo modelo sigue siendo `/ai/chat`, sin cambios. Aquí se
    resuelve un modelo por función (razonamiento/escritura/revisión), se fusiona
    el perfil de escritura en tres capas y se ejecuta el pipeline del
    orquestador; solo el mensaje final del asistente se persiste como turno de
    la conversación.
    """
    settings = get_settings()
    max_tokens = payload.max_tokens or settings.ai_default_max_tokens
    gateway = get_gateway()

    async with _story_node_session(session, payload.story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, payload.story_id, payload.conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(payload.conversation_id)},
            )

        story_settings = await stories_repo.get_story_settings(node_session, payload.story_id)
        ai_config: dict[str, object] = (
            story_settings.ai_config if story_settings is not None else {}
        )
        story_profile_fields = _extract_profile_fields(
            story_settings.writing_preferences if story_settings is not None else {}
        )

        # 1) Resolver un modelo por función. La escritura es obligatoria; las
        #    demás se omiten si no están habilitadas o no tienen asignación
        #    (manual) o caen al modelo de escritura (auto, ADR-0020).
        writing_model_id = payload.writing_model_id or _extract_uuid(ai_config, "writing_model_id")
        writing_model = await ai_service.resolve_model(session, writing_model_id)
        gateway.ensure_ready(writing_model)

        reasoning_model = None
        if payload.enable_reasoning:
            reasoning_model_id = payload.reasoning_model_id or _extract_uuid(
                ai_config, "reasoning_model_id"
            )
            if reasoning_model_id is not None:
                reasoning_model = await ai_service.resolve_model(session, reasoning_model_id)
                gateway.ensure_ready(reasoning_model)
            elif payload.mode == "auto":
                reasoning_model = writing_model

        review_model = None
        if payload.enable_review:
            review_model_id = payload.review_model_id or _extract_uuid(
                ai_config, "review_model_id"
            )
            if review_model_id is not None:
                review_model = await ai_service.resolve_model(session, review_model_id)
                gateway.ensure_ready(review_model)
            elif payload.mode == "auto":
                review_model = writing_model

        # 2) Fusionar el perfil de escritura: global < Historia < conversación
        #    (ADR-0020). La anulación de conversación nunca se persiste.
        global_profile_fields: dict[str, str] = {}
        profile_id = _extract_uuid(ai_config, "writing_profile_id")
        if profile_id is not None:
            try:
                profile = await ai_profiles_repo.get_profile(session, profile_id)
                global_profile_fields = ai_profiles_repo.profile_to_style_dict(profile)
            except NotFoundError:
                global_profile_fields = {}
        merged_profile = orchestrator.merge_writing_profile(
            global_profile=global_profile_fields,
            story_overrides=story_profile_fields,
            conversation_override=payload.writing_profile_override,
        )
        profile_block = orchestrator.render_profile_block(merged_profile)

        # 3) Contexto e historial, igual que en `/ai/chat`.
        past, _ = await conversations_repo.list_messages(
            node_session,
            payload.story_id,
            payload.conversation_id,
            limit=payload.history_limit,
            ascending=False,
        )
        history_pairs = ai_service.history_from_messages(list(reversed(past)))
        shared_entries, conversation_entries = await context_builder_service.gather_context(
            node_session,
            story_id=payload.story_id,
            conversation_id=payload.conversation_id,
            shared_limit=settings.memory_context_shared_limit,
            conversation_limit=settings.memory_context_conversation_limit,
        )
        relevant_characters, relevant_relationships = (
            await context_builder_service.gather_fandom_context(
                node_session, story_id=payload.story_id, user_content=payload.content
            )
        )
        relevant_attachment_fragments = await context_builder_service.gather_attachment_context(
            node_session,
            story_id=payload.story_id,
            story_settings=story_settings,
            user_content=payload.content,
            max_fragments=settings.attachments_context_max_fragments,
        )
        built_context = context_builder_service.build_system_prompt(
            story_settings=story_settings,
            shared_entries=shared_entries,
            conversation_entries=conversation_entries,
            conversation=conversation,
            extra_system_prompt=payload.system_prompt,
            context_limit=writing_model.context_limit,
            reserved_tokens=max_tokens,
            relevant_characters=relevant_characters,
            relevant_relationships=relevant_relationships,
            relevant_attachment_fragments=relevant_attachment_fragments,
        )
        # El historial recortado al presupuesto de contexto se reutiliza tal
        # cual en cada paso del pipeline (reasoning_model/writing_model/
        # review_model pueden tener ventanas distintas; se usa la de escritura
        # como referencia común, igual que el resto del system prompt).
        trimmed_history = ai_service.build_messages(
            system_prompt=None,
            history=history_pairs,
            user_content="",
            context_limit=writing_model.context_limit,
            max_tokens=max_tokens,
        )[:-1]

        # 4) Persistir el mensaje del usuario antes de generar.
        user_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="user",
            content=payload.content,
            state="completed",
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, user_message)
        now = utc_now()
        conversation.last_activity_at = now
        conversation.updated_at = now
        await node_session.commit()
        await node_session.refresh(user_message)

        # 4.5) Clasificar el tipo de tarea (Fase 8.1), solo en modo "auto": en
        #      modo "manual" el usuario ya decidió explícitamente qué agentes
        #      usar y una clasificación automática no cambiaría nada ni debe
        #      sugerir que sí lo hizo. Es puramente informativo (ver docstring
        #      de ``classify_task_type``): nunca altera qué agentes se ejecutan.
        task_type = (
            orchestrator.classify_task_type(payload.content) if payload.mode == "auto" else None
        )

        # 4.6) Detección proactiva de memoria (Fase 4.3), best-effort: nunca
        #      debe impedir que se ejecute el pipeline multiagente.
        await _propose_memory_from_user_message(
            node_session,
            story_id=payload.story_id,
            conversation_id=payload.conversation_id,
            user_message=user_message,
        )

        # 5) Ejecutar el pipeline multiagente.
        orchestration_result = await orchestrator.run_orchestration(
            gateway,
            reasoning_model=reasoning_model,
            writing_model=writing_model,
            review_model=review_model,
            enable_review=payload.enable_review,
            max_review_iterations=payload.max_review_iterations,
            base_system_prompt=built_context.system_prompt or "",
            profile_block=profile_block,
            user_content=payload.content,
            history=trimmed_history,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )

        # 6) Persistir solo el mensaje final del asistente, con una traza
        #    compacta de qué agentes intervinieron (ADR-0020): los borradores
        #    intermedios se devuelven en la respuesta, no se duplican aquí.
        final_step = orchestration_result.steps[-1]
        metadata = ai_service.message_metadata(writing_model, final_step.usage)
        metadata["context_references"] = [
            {"kind": ref.kind, "entry_id": ref.entry_id, "status": ref.status}
            for ref in built_context.references
        ]
        metadata["orchestration"] = {
            "mode": payload.mode,
            "task_type": task_type,
            "agents_used": orchestration_result.agents_used,
            "review_iterations": orchestration_result.review_iterations,
            "accepted": orchestration_result.accepted,
            "warnings": orchestration_result.warnings,
            "steps": [
                {"role": step.role, "model_id": str(step.model.model_id)}
                for step in orchestration_result.steps
            ],
        }
        assistant_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="assistant",
            content=orchestration_result.final_content,
            state="completed",
            model_name=writing_model.model_name,
            message_metadata=metadata,
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, assistant_message)
        conversation.last_activity_at = utc_now()
        await node_session.commit()
        await node_session.refresh(assistant_message)

        user_read = conversation_service.message_read(user_message)
        assistant_read = conversation_service.message_read(assistant_message)

    return OrchestrateResponse(
        user_message=user_read,
        assistant_message=assistant_read,
        model=ai_service.chat_model_info(writing_model),
        steps=[
            OrchestrateAgentStepRead(
                role=step.role,
                model=ai_service.chat_model_info(step.model),
                content=step.content,
                usage=ai_service.chat_usage(step.usage),
            )
            for step in orchestration_result.steps
        ],
        agents_used=orchestration_result.agents_used,
        review_iterations=orchestration_result.review_iterations,
        accepted=orchestration_result.accepted,
        task_type=task_type,
        warnings=orchestration_result.warnings,
    )


# ---------------------------------------------------------------------------
# Herramientas narrativas del chat (Fase 7.1)
# ---------------------------------------------------------------------------


@router.get(
    "/tools",
    response_model=list[NarrativeToolRead],
    summary="Lista el catálogo de herramientas narrativas del chat",
)
async def list_narrative_tools_endpoint() -> list[NarrativeToolRead]:
    """Catálogo fijo de las 13 herramientas narrativas (sección 6.7, Fase 7.1).

    No requiere una Historia ni una sesión: es la misma lista para todos.
    """
    return [
        NarrativeToolRead(
            task_type=tool.task_type,
            label=tool.label,
            description=tool.description,
            input_description=tool.input_description,
            output_description=tool.output_description,
            acceptance_criteria=list(tool.acceptance_criteria),
            requires_review=tool.requires_review,
        )
        for tool in narrative_tools_service.list_tools()
    ]


@router.post(
    "/tools/run",
    response_model=NarrativeToolRunResponse,
    summary="Ejecuta una herramienta narrativa sobre una conversación",
    dependencies=[QuotaGuard],
)
async def run_narrative_tool_endpoint(
    payload: NarrativeToolRunInput, session: ControlSessionDep
) -> NarrativeToolRunResponse:
    """Ejecuta una de las 13 herramientas narrativas (Fase 7.1, RF-06.7.x).

    Reutiliza exactamente el mismo contexto que `POST /ai/chat` (reglas del
    AU, memoria pertinente, personajes/relaciones relevantes e historial) y el
    mismo AI Gateway (Fase 3): solo cambia el *system prompt*, que incorpora la
    instrucción especializada de la herramienta elegida. Con ``persist`` en
    ``False`` no se escribe ningún mensaje en la conversación.
    """
    tool = narrative_tools_service.get_tool(payload.task_type)
    settings = get_settings()
    model = await ai_service.resolve_model(session, payload.model_id)
    gateway = get_gateway()
    gateway.ensure_ready(model)

    max_tokens = payload.max_tokens or settings.ai_default_max_tokens

    async with _story_node_session(session, payload.story_id) as (_node, node_session):
        conversation = await conversations_repo.get_conversation(
            node_session, payload.story_id, payload.conversation_id
        )
        if conversation is None:
            raise NotFoundError(
                "La conversación indicada no existe",
                details={"conversation_id": str(payload.conversation_id)},
            )

        past, _ = await conversations_repo.list_messages(
            node_session,
            payload.story_id,
            payload.conversation_id,
            limit=payload.history_limit,
            ascending=False,
        )
        history = ai_service.history_from_messages(list(reversed(past)))

        story_settings = await stories_repo.get_story_settings(node_session, payload.story_id)
        shared_entries, conversation_entries = await context_builder_service.gather_context(
            node_session,
            story_id=payload.story_id,
            conversation_id=payload.conversation_id,
            shared_limit=settings.memory_context_shared_limit,
            conversation_limit=settings.memory_context_conversation_limit,
        )
        relevant_characters, relevant_relationships = (
            await context_builder_service.gather_fandom_context(
                node_session, story_id=payload.story_id, user_content=payload.content
            )
        )
        relevant_attachment_fragments = await context_builder_service.gather_attachment_context(
            node_session,
            story_id=payload.story_id,
            story_settings=story_settings,
            user_content=payload.content,
            max_fragments=settings.attachments_context_max_fragments,
        )
        built_context = context_builder_service.build_system_prompt(
            story_settings=story_settings,
            shared_entries=shared_entries,
            conversation_entries=conversation_entries,
            conversation=conversation,
            extra_system_prompt=None,
            context_limit=model.context_limit,
            reserved_tokens=max_tokens,
            relevant_characters=relevant_characters,
            relevant_relationships=relevant_relationships,
            relevant_attachment_fragments=relevant_attachment_fragments,
        )
        tool_system_prompt = narrative_tools_service.build_tool_system_prompt(
            tool, base_system_prompt=built_context.system_prompt
        )
        messages = ai_service.build_messages(
            system_prompt=tool_system_prompt,
            history=history,
            user_content=payload.content,
            context_limit=model.context_limit,
            max_tokens=max_tokens,
        )

        result = await gateway.chat(
            model,
            messages,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )

        if not payload.persist:
            return NarrativeToolRunResponse(
                task_type=tool.task_type,
                label=tool.label,
                result=result.content,
                model=ai_service.chat_model_info(model),
                usage=ai_service.chat_usage(result.usage),
                persisted=False,
            )

        user_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="user",
            content=payload.content,
            state="completed",
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, user_message)
        now = utc_now()
        conversation.last_activity_at = now
        conversation.updated_at = now
        await node_session.commit()
        await node_session.refresh(user_message)

        metadata = ai_service.message_metadata(model, result.usage)
        metadata["context_references"] = [
            {"kind": ref.kind, "entry_id": ref.entry_id, "status": ref.status}
            for ref in built_context.references
        ]
        metadata["narrative_tool"] = tool.task_type
        assistant_message = Message(
            conversation_id=payload.conversation_id,
            story_id=payload.story_id,
            role="assistant",
            content=result.content,
            state="completed",
            model_name=result.model or model.model_name,
            message_metadata=metadata,
            sequence=await conversations_repo.next_message_sequence(
                node_session, payload.conversation_id
            ),
        )
        await conversations_repo.add_message(node_session, assistant_message)
        conversation.last_activity_at = utc_now()
        await node_session.commit()
        await node_session.refresh(assistant_message)

        user_read = conversation_service.message_read(user_message)
        assistant_read = conversation_service.message_read(assistant_message)

    return NarrativeToolRunResponse(
        task_type=tool.task_type,
        label=tool.label,
        result=result.content,
        model=ai_service.chat_model_info(model),
        usage=ai_service.chat_usage(result.usage),
        persisted=True,
        user_message=user_read,
        assistant_message=assistant_read,
    )


# ---------------------------------------------------------------------------
# Mejorador de prompts (Fase 7.2)
# ---------------------------------------------------------------------------


@router.post(
    "/prompt-improver/improve",
    response_model=PromptImproveResponse,
    summary="Mejora un prompt informal sin generar contenido narrativo",
)
async def improve_prompt_endpoint(
    payload: PromptImproveInput, session: ControlSessionDep
) -> PromptImproveResponse:
    """Mejora la petición informal del usuario (Fase 7.2, sección 6.8).

    Nunca escribe contenido narrativo ni persiste nada: el resultado solo se
    guarda si el usuario decide hacerlo explícitamente con
    `POST /ai/prompt-templates`, y solo se envía al chat narrativo si el
    usuario lo decide desde el cliente (como un mensaje más, sin generar
    automáticamente la respuesta del asistente).
    """
    model = await ai_service.resolve_model(session, payload.model_id)
    gateway = get_gateway()
    gateway.ensure_ready(model)

    story_context: str | None = None
    if payload.context_mode == "story":
        if payload.story_id is None:
            raise ValidationError(
                "El modo de contexto 'story' requiere indicar story_id",
                details={"context_mode": payload.context_mode},
            )
        async with _story_node_session(session, payload.story_id) as (_node, node_session):
            story_settings = await stories_repo.get_story_settings(
                node_session, payload.story_id
            )
            relevant_characters, relevant_relationships = (
                await context_builder_service.gather_fandom_context(
                    node_session, story_id=payload.story_id, user_content=payload.request_text
                )
            )
        general_instructions = (
            story_settings.general_instructions if story_settings is not None else None
        )
        context_lines: list[str] = []
        if general_instructions:
            context_lines.append(f"Reglas del AU: {general_instructions}")
        if relevant_characters:
            context_lines.append(
                "Personajes mencionados: "
                + ", ".join(character.name for character in relevant_characters)
            )
        if relevant_relationships:
            context_lines.append(
                f"Relaciones relevantes: {len(relevant_relationships)} encontradas"
            )
        story_context = "\n".join(context_lines) or None
    elif payload.context_mode == "selected":
        story_context = payload.selected_context

    parsed, result = await prompt_improver_service.improve_prompt(
        gateway,
        model,
        request_text=payload.request_text,
        context_mode=payload.context_mode,
        story_context=story_context,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
    )

    return PromptImproveResponse(
        improved_prompt=parsed.improved_prompt,
        requirements=list(parsed.requirements),
        contradictions=list(parsed.contradictions),
        model=ai_service.chat_model_info(model),
        usage=ai_service.chat_usage(result.usage),
    )


def _prompt_template_read(template: object) -> PromptTemplateRead:
    return PromptTemplateRead.model_validate(template)


@router.get(
    "/prompt-templates",
    response_model=Page[PromptTemplateRead],
    summary="Lista las plantillas guardadas del Mejorador de prompts",
)
async def list_prompt_templates_endpoint(
    session: ControlSessionDep,
    pagination: PaginationDep,
    story_id: uuid.UUID | None = None,
) -> Page[PromptTemplateRead]:
    """Plantillas globales y, si se indica ``story_id``, también las de esa Historia."""
    templates, total = await prompt_templates_repo.list_templates(
        session, story_id=story_id, limit=pagination.limit, offset=pagination.offset
    )
    return Page[PromptTemplateRead](
        items=[_prompt_template_read(template) for template in templates],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "/prompt-templates",
    response_model=PromptTemplateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Guarda una plantilla del Mejorador de prompts",
)
async def create_prompt_template_endpoint(
    payload: PromptTemplateCreate, session: ControlSessionDep
) -> PromptTemplateRead:
    """Guarda el resultado de una mejora de prompt como plantilla reutilizable."""
    template = await prompt_templates_repo.create_template(session, payload=payload.model_dump())
    return _prompt_template_read(template)


@router.get(
    "/prompt-templates/{template_id}",
    response_model=PromptTemplateRead,
    summary="Consulta una plantilla del Mejorador de prompts",
)
async def get_prompt_template_endpoint(
    template_id: uuid.UUID, session: ControlSessionDep
) -> PromptTemplateRead:
    template = await prompt_templates_repo.get_template(session, template_id)
    return _prompt_template_read(template)


@router.patch(
    "/prompt-templates/{template_id}",
    response_model=PromptTemplateRead,
    summary="Edita una plantilla del Mejorador de prompts",
)
async def update_prompt_template_endpoint(
    template_id: uuid.UUID, payload: PromptTemplateUpdate, session: ControlSessionDep
) -> PromptTemplateRead:
    data = payload.model_dump(exclude_unset=True)
    template = await prompt_templates_repo.update_template(session, template_id, payload=data)
    return _prompt_template_read(template)


@router.delete(
    "/prompt-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Elimina una plantilla del Mejorador de prompts",
)
async def delete_prompt_template_endpoint(
    template_id: uuid.UUID, session: ControlSessionDep, _: ConfirmationDep
) -> Response:
    await prompt_templates_repo.delete_template(session, template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
