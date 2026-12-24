"""Modelos del esquema narrativo de un Storage Node.

Fase 1 implementa la raíz de aislamiento (``stories``) y su configuración
(``story_settings``). La Fase 2 añade las conversaciones y los mensajes que
cuelgan de cada Historia. El resto de entidades narrativas se añaden en fases
posteriores sobre este mismo esquema (``modelo-datos.md`` §4).

Toda entidad narrativa lleva ``story_id``: es la raíz de aislamiento y toda
consulta se filtra por él (``modelo-datos.md`` §4.1).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.nodes.base import NodeBase
from app.shared.utils import new_uuid, utc_now

__all__ = [
    "Attachment",
    "AttachmentChunk",
    "Book",
    "Chapter",
    "Conversation",
    "Fandom",
    "FandomCharacter",
    "FandomRelationship",
    "FandomSource",
    "MemoryEntry",
    "Message",
    "Scene",
    "Story",
    "StoryCharacter",
    "StoryFandom",
    "StoryRelationship",
    "StorySettings",
    "TextVersion",
]


class Story(NodeBase):
    """Historia: unidad principal y raíz de aislamiento narrativo."""

    __tablename__ = "stories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="es")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StorySettings(NodeBase):
    """Configuración del AU asociada a una Historia."""

    __tablename__ = "story_settings"

    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True
    )
    general_instructions: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    writing_preferences: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    ai_config: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class Conversation(NodeBase):
    """Conversación dentro de una Historia (varias por Historia).

    El historial completo vive en ``messages``: la ``summary`` nunca sustituye al
    historial (``modelo-datos.md`` §4, RF-03.2).
    """

    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_story_id_created_at", "story_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    # Resumen automático (Fase 4, RF-04.4): ``summarized_through_sequence`` marca
    # hasta qué ``sequence`` de ``messages`` cubre el resumen vigente, para saber
    # qué mensajes son nuevos sin volver a procesar los ya resumidos.
    summarized_through_sequence: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    summary_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Message(NodeBase):
    """Mensaje de una conversación (del usuario o de la IA).

    ``sequence`` garantiza un orden estable; ``state`` refleja el ciclo de vida
    (pendiente, generando, completado, error, cancelado) y ``metadata`` guarda
    metadatos técnicos sin secretos (``modelo-datos.md`` §4.1, RF-03.3).
    """

    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_conversation_id_sequence", "conversation_id", "sequence"),
        Index("ix_messages_story_id_created_at", "story_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(Text, nullable=False, default="user")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    state: Mapped[str] = mapped_column(Text, nullable=False, default="completed")
    model_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    # ``metadata`` es un nombre reservado en la base declarativa; el atributo
    # Python se llama ``message_metadata`` y mapea a la columna ``metadata``.
    message_metadata: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class MemoryEntry(NodeBase):
    """Entrada de memoria narrativa (Fase 4, ``modelo-datos.md`` §4, RF-04).

    Cubre tanto la memoria compartida de Historia (``scope="story"``) como la
    memoria específica de una conversación (``scope="conversation"``, requiere
    ``conversation_id``). Una propuesta pendiente de aprobación es la misma
    entidad con ``status="pending_approval"``: no existe una tabla separada de
    propuestas, de modo que la procedencia y el historial no se pierden al
    aprobarla o rechazarla (RF-04.3).

    ``history`` conserva el contenido y el estado previos de cada cambio
    (procedencia y versiones, RF-04.1); ``related_entry_ids`` enlaza relaciones
    entre recuerdos (por ejemplo, una promoción de conversación a Historia).
    """

    __tablename__ = "memory_entries"
    __table_args__ = (
        Index("ix_memory_entries_story_id_scope_status", "story_id", "scope", "status"),
        Index("ix_memory_entries_conversation_id", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=True
    )
    # "story" (memoria compartida de Historia) | "conversation" (memoria de
    # conversación, RF-04.2).
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="story")
    # Categoría libre y acotada por la capa de API: rule, character,
    # relationship, event, fact, instruction, note, other.
    entry_type: Mapped[str] = mapped_column(Text, nullable=False, default="note")
    # canon_confirmed | stable | temporary | contextual | hypothesis |
    # pending_approval | discarded (RF-04.1).
    status: Mapped[str] = mapped_column(Text, nullable=False, default="contextual", index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Procedencia: de dónde viene el dato (p. ej. "message:<uuid>",
    # "user_input", "import:<archivo>"). Nunca se presenta como hecho si no
    # está confirmado (RF-04.1, RF-05.2 por analogía).
    source: Mapped[str | None] = mapped_column(Text, nullable=True)
    # user | ai | import.
    author: Mapped[str] = mapped_column(Text, nullable=False, default="user")
    approved: Mapped[bool] = mapped_column(nullable=False, default=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Notas de clasificación (p. ej. motivo de bajo riesgo, posible
    # contradicción detectada). Nunca se usan como hechos.
    classification_notes: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    related_entry_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    history: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


# ---------------------------------------------------------------------------
# Fandoms, personajes y relaciones (Fase 5, ``modelo-datos.md`` §2, ADR-0011)
# ---------------------------------------------------------------------------
#
# Las fichas base (``Fandom``, ``FandomSource``, ``FandomCharacter``,
# ``FandomRelationship``) usan el mismo esquema que las tablas narrativas,
# pero **no** se leen por ``story_id``: viven físicamente en el nodo de
# referencia que resuelve ``fandom_service`` (ADR-0011), y se comparten entre
# Historias por referencia (``fandom_id`` / ``base_character_id``), nunca por
# copia. Las adaptaciones (``StoryCharacter``, ``StoryRelationship``,
# ``StoryFandom``) sí llevan ``story_id`` y viven siempre en el nodo de la
# propia Historia: no hay transacción distribuida entre ambos nodos, por lo
# que una referencia a una ficha base es solo un ``uuid`` suelto, sin clave
# foránea de base de datos entre nodos distintos.


class Fandom(NodeBase):
    """Fandom: repositorio reutilizable de información, independiente de AU."""

    __tablename__ = "fandoms"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # active | archived | merged (fusionado en otro fandom, RF-05.1).
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FandomSource(NodeBase):
    """Fuente asociada a un fandom (obra, enlace, documento importado)."""

    __tablename__ = "fandom_sources"
    __table_args__ = (Index("ix_fandom_sources_fandom_id", "fandom_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    fandom_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(Text, nullable=False, default="other")
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )


class FandomCharacter(NodeBase):
    """Ficha base de personaje de fandom (canon), independiente de cualquier AU.

    ``origin`` registra la procedencia del dato (RF-05.2): ``user_input``,
    ``import``, ``extracted``, ``ai_suggested``, ``ai_inferred`` o
    ``user_confirmed``. Un dato ``ai_suggested``/``ai_inferred`` nunca debe
    presentarse como canon confirmado.
    """

    __tablename__ = "fandom_characters"
    __table_args__ = (Index("ix_fandom_characters_fandom_id", "fandom_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    fandom_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    aliases: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # identity, appearance, personality, history, voice, custom_fields.
    profile: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    origin: Mapped[str] = mapped_column(Text, nullable=False, default="user_input")
    # active | archived | merged.
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    history: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FandomRelationship(NodeBase):
    """Relación canónica entre personajes base de un mismo fandom."""

    __tablename__ = "fandom_relationships"
    __table_args__ = (Index("ix_fandom_relationships_fandom_id", "fandom_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    fandom_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=False
    )
    from_character_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("fandom_characters.id", ondelete="CASCADE"), nullable=False
    )
    to_character_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("fandom_characters.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="other")
    # canon | interpretation | fanon (RF-05.5): un fanon nunca se asume canon.
    confirmation_state: Mapped[str] = mapped_column(Text, nullable=False, default="canon")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evolution: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class StoryFandom(NodeBase):
    """Asociación de un fandom (ficha base, en el nodo de referencia) a una Historia."""

    __tablename__ = "story_fandoms"
    __table_args__ = (
        Index("ix_story_fandoms_story_id", "story_id"),
        Index("ix_story_fandoms_story_id_fandom_id", "story_id", "fandom_id", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    # Referencia de solo lectura al fandom en el nodo de referencia (ADR-0011):
    # nunca una FK de base de datos, porque puede vivir en otro nodo físico.
    fandom_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    local_notes: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )


class StoryCharacter(NodeBase):
    """Personaje dentro de una Historia: adaptación de una ficha base u original.

    ``base_character_id`` referencia una ``FandomCharacter`` del nodo de
    referencia (RF-05.4): es una adaptación. Si es ``None``, es un personaje
    original de la Historia (nunca pertenece al fandom salvo que el usuario lo
    incorpore explícitamente). ``overrides`` guarda **solo** lo que esta
    Historia cambia respecto a la ficha base: la ficha base nunca se copia ni
    se sobrescribe al editar una adaptación.
    """

    __tablename__ = "story_characters"
    __table_args__ = (Index("ix_story_characters_story_id", "story_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    base_character_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    # adaptation | original.
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="original")
    # Campos propios de un personaje original, o adicionales de una adaptación
    # que no existen en la ficha base.
    profile: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    # Solo lo que esta Historia sobrescribe de la ficha base (adaptación).
    overrides: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    origin: Mapped[str] = mapped_column(Text, nullable=False, default="user_input")
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StoryRelationship(NodeBase):
    """Relación entre personajes dentro de una Historia (propia del AU).

    ``perspective`` admite perspectivas asimétricas (RF-05.5): por ejemplo
    ``{"from_to": "lo admira", "to_from": "lo ignora"}``.
    """

    __tablename__ = "story_relationships"
    __table_args__ = (Index("ix_story_relationships_story_id", "story_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    from_character_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("story_characters.id", ondelete="CASCADE"), nullable=False
    )
    to_character_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("story_characters.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="other")
    perspective: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    # canon | interpretation | fanon (no se asume que un fanon sea canon).
    confirmation_state: Mapped[str] = mapped_column(Text, nullable=False, default="canon")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evolution: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class Book(NodeBase):
    """Libro o parte: agrupación opcional de capítulos (Fase 6, RF-06.1).

    Es opcional a propósito (``roadmap.md`` §6.8: "Libro o parte opcional"):
    una Historia puede organizar sus capítulos directamente, sin libros.
    """

    __tablename__ = "books"
    __table_args__ = (Index("ix_books_story_id", "story_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Chapter(NodeBase):
    """Capítulo de una Historia, agrupado opcionalmente en un ``Book``."""

    __tablename__ = "chapters"
    __table_args__ = (
        Index("ix_chapters_story_id", "story_id"),
        Index("ix_chapters_book_id", "book_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    # Opcional: un capítulo puede no pertenecer a ningún libro/parte. Si se
    # archiva el libro no se arrastra el capítulo (ondelete="SET NULL"): el
    # capítulo pasa a quedar sin agrupar, nunca se pierde (RF-06.1).
    book_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("books.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Scene(NodeBase):
    """Escena: unidad editable del manuscrito (``modelo-datos.md`` §4, RF-06.1).

    ``content`` es el HTML enriquecido del editor (TipTap); ``word_count`` se
    deriva de ``content`` en el servicio (``manuscript_service``) y nunca se
    confía al cliente. ``notes`` son notas privadas del autor, nunca se
    incluyen en exportaciones ni se envían a un proveedor de IA. ``version``
    habilita el control de concurrencia optimista (ADR-0017): varias pestañas
    pueden editar la misma escena y una edición obsoleta se rechaza con
    ``409 VERSION_CONFLICT`` en vez de sobrescribir en silencio.
    """

    __tablename__ = "scenes"
    __table_args__ = (
        Index("ix_scenes_story_id", "story_id"),
        Index("ix_scenes_chapter_id_position", "chapter_id", "position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Referencia informativa a la conversación de origen (RF-06.2: insertar
    # una respuesta de la IA en el manuscrito); deliberadamente sin FK
    # (``modelo-datos.md`` §4): la conversación puede archivarse sin arrastrar
    # ni bloquear la escena que nació de ella.
    source_conversation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TextVersion(NodeBase):
    """Versión guardada del contenido de una escena (RF-06.1: versiones,

    restauración y comparación). ``version_type`` distingue el punto de
    guardado automático (``auto``), un punto de control manual (``manual``) y
    la versión creada al restaurar una anterior (``restore``, que nunca
    sobrescribe el historial: restaurar añade una versión nueva).
    ``parent_version_id`` enlaza con la versión de la que deriva, para poder
    reconstruir la cadena de cambios; deliberadamente sin FK
    (``modelo-datos.md`` §4), igual que ``source_conversation_id`` en
    ``Scene``.
    """

    __tablename__ = "text_versions"
    __table_args__ = (Index("ix_text_versions_scene_id_created_at", "scene_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=False
    )
    scene_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checksum: Mapped[str] = mapped_column(Text, nullable=False)
    version_type: Mapped[str] = mapped_column(Text, nullable=False, default="auto")
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )


class Attachment(NodeBase):
    """Archivo adjunto a una Historia o a un fandom (Fase 9, sección 6.9).

    Solo la metadata y el texto extraído viven aquí: los bytes originales se
    guardan aparte, vía ``app.modules.attachments.blob_store`` (``storage_key``
    es la referencia opaca a esa ubicación; nunca una ruta de archivo local de
    confianza). Exactamente uno de ``story_id``/``fandom_id`` debe estar
    presente (``ck_attachments_single_scope``): un adjunto pertenece a una
    Historia o a un fandom, nunca a ambos ni a ninguno; ``conversation_id`` es
    un alcance adicional opcional (solo tiene sentido junto con ``story_id``,
    ya que una conversación siempre cuelga de una Historia).

    ``sha256`` permite detectar duplicados dentro del mismo alcance antes de
    guardar una copia redundante (RF-09.1). ``status`` sigue el ciclo
    ``uploaded`` → ``processing`` → ``processed``/``failed``; un reemplazo
    (subir contenido nuevo sobre el mismo adjunto) vuelve a ``uploaded`` y
    reprocesa, incrementando ``version`` sin crear un adjunto nuevo, para que
    las referencias existentes a este ``id`` seguro sigan siendo válidas.
    """

    __tablename__ = "attachments"
    __table_args__ = (
        Index("ix_attachments_story_id", "story_id"),
        Index("ix_attachments_fandom_id", "fandom_id"),
        Index("ix_attachments_conversation_id", "conversation_id"),
        Index("ix_attachments_sha256", "sha256"),
        CheckConstraint(
            "(story_id IS NOT NULL) <> (fandom_id IS NOT NULL)",
            name="ck_attachments_single_scope",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    story_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("stories.id", ondelete="CASCADE"), nullable=True
    )
    fandom_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("fandoms.id", ondelete="CASCADE"), nullable=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=True
    )
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    declared_mime_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    # txt | markdown | pdf | docx | rtf | epub | image | other (detectado por
    # firma de bytes, nunca confiado desde la extensión declarada).
    format: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    storage_backend: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    # uploaded | processing | processed | failed | needs_reprocessing.
    status: Mapped[str] = mapped_column(Text, nullable=False, default="uploaded", index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # La extensión declarada no coincide con el formato real detectado
    # (sección 9.2): se guarda igual (no es malicioso por sí solo, p. ej. un
    # ".txt" que en realidad es Markdown), pero se señala en la interfaz.
    extension_mismatch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class AttachmentChunk(NodeBase):
    """Fragmento indexable del texto extraído de un adjunto (RF-09.2/9.3).

    ``page_number`` se rellena solo cuando el formato tiene noción de página
    (PDF); el resto de formatos lo dejan en ``NULL``. La búsqueda de texto
    completo (``GET .../attachments/search``) opera sobre ``content`` vía
    ``to_tsvector``/``plainto_tsquery`` de PostgreSQL (índice funcional GIN
    creado en la migración), evaluada como mejora opcional la búsqueda
    semántica/vectorial (RF-09.3), no como requisito de esta fase.
    """

    __tablename__ = "attachment_chunks"
    __table_args__ = (Index("ix_attachment_chunks_attachment_id", "attachment_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    attachment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("attachments.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, server_default=func.now()
    )
