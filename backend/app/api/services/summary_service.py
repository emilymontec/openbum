"""Resúmenes automáticos de conversación (Fase 4, ``roadmap.md`` §4.4).

El resumen **nunca sustituye** el historial original (``modelo-datos.md``
§4, RF-03.2): vive en ``conversations.summary`` como una capa adicional que el
Context Builder puede citar. Se genera a través del AI Gateway (capa única,
Fase 3): este módulo no habla con ningún proveedor directamente.
"""

from __future__ import annotations

from app.database.nodes.models import Conversation, Message
from app.modules.ai.gateway import AiGateway, ResolvedModel
from app.modules.ai.types import ChatMessage
from app.shared.utils import utc_now

_SUMMARY_SYSTEM_PROMPT = (
    "Resume fielmente la conversación narrativa para que sirva de memoria de "
    "contexto. No inventes acontecimientos ni elimines restricciones o reglas "
    "mencionadas. Si el resumen anterior ya cubre parte de la historia, "
    "amplíalo en vez de repetirlo o contradecirlo. Responde solo con el "
    "resumen actualizado, en pocos párrafos, en el mismo idioma de la "
    "conversación."
)


def should_update_summary(
    conversation: Conversation, *, threshold: int, total_messages: int
) -> bool:
    """Indica si hay mensajes suficientes sin resumir para regenerar el resumen."""
    pending = total_messages - conversation.summarized_through_sequence
    return pending >= threshold


async def generate_summary(
    gateway: AiGateway,
    model: ResolvedModel,
    *,
    previous_summary: str | None,
    new_messages: list[Message],
) -> str:
    """Genera (o amplía) el resumen de una conversación a partir de lo nuevo.

    No decide la clasificación de los acontecimientos como memoria confirmada:
    eso sigue el flujo de aprobación de ``memory_service``.
    """
    history_text = "\n".join(
        f"{message.role}: {message.content}" for message in new_messages if message.content
    )
    user_block = (
        f"Resumen previo:\n{previous_summary}\n\nMensajes nuevos:\n{history_text}"
        if previous_summary
        else f"Mensajes:\n{history_text}"
    )
    messages = [
        ChatMessage(role="system", content=_SUMMARY_SYSTEM_PROMPT),
        ChatMessage(role="user", content=user_block),
    ]
    result = await gateway.chat(model, messages, temperature=0.2)
    return result.content.strip()


def apply_summary(
    conversation: Conversation, *, summary: str, through_sequence: int
) -> None:
    """Persiste el nuevo resumen y su versión en la conversación."""
    conversation.summary = summary
    conversation.summary_version += 1
    conversation.summarized_through_sequence = through_sequence
    conversation.summary_updated_at = utc_now()


def apply_manual_correction(conversation: Conversation, *, summary: str) -> None:
    """Persiste una corrección manual del texto del resumen (Fase 4.4).

    A diferencia de :func:`apply_summary`, esta función **no** avanza
    ``summarized_through_sequence``: una corrección manual arregla la
    redacción del resumen vigente, pero no implica que se haya vuelto a
    procesar ningún mensaje nuevo. El resumen nunca sustituye el historial
    original (``modelo-datos.md`` §4, RF-03.2); esta función solo permite que
    el usuario inspeccione y corrija el texto generado automáticamente.
    """
    conversation.summary = summary
    conversation.summary_version += 1
    conversation.summary_updated_at = utc_now()


__all__ = [
    "apply_manual_correction",
    "apply_summary",
    "generate_summary",
    "should_update_summary",
]
