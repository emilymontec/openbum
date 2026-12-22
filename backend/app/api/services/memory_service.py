"""Memoria narrativa: actualización híbrida y helpers de dominio (Fase 4).

La clasificación y la detección de contradicciones son **heurísticas y
deterministas** (reglas locales sobre el texto), igual que la detección de
Historias de la Fase 2: no llaman a ningún proveedor de IA, por lo que son
puras y verificables con pruebas unitarias sin base de datos. El Reasoning
Agent (Fase 8) podrá sustituirlas por una clasificación más fina sin cambiar
el contrato del módulo.

Principio rector (``roadmap.md`` §4.3): solo se incorporan automáticamente
datos de bajo riesgo; cualquier cambio importante —contenido largo, de
origen IA, de tipo "rule" o que contradiga una entrada confirmada— exige
aprobación explícita y nunca sobrescribe en silencio una entrada confirmada.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.core.config import get_settings
from app.database.nodes.models import MemoryEntry
from app.shared.utils import new_uuid, utc_now

#: Estados válidos de una entrada de memoria (``roadmap.md`` §4.1).
MemoryStatus = Literal[
    "canon_confirmed",
    "stable",
    "temporary",
    "contextual",
    "hypothesis",
    "pending_approval",
    "discarded",
]
#: Alcance de una entrada de memoria.
MemoryScope = Literal["story", "conversation"]
#: Procedencia del autor de una entrada.
MemoryAuthor = Literal["user", "ai", "import"]
#: Categorías de memoria soportadas por la capa de API.
MemoryEntryType = Literal[
    "rule", "character", "relationship", "event", "fact", "instruction", "note", "other"
]

#: Tipos que nunca se incorporan automáticamente: alteran reglas importantes
#: del AU y requieren siempre aprobación explícita (RF-04.3, igual que la
#: Fase 2 no aplica reglas narrativas sin aprobación).
_HIGH_RISK_TYPES: frozenset[str] = frozenset({"rule", "relationship"})

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_PROPER_NOUN_RE = re.compile(r"\b([A-ZÁÉÍÓÚÑ][\w'ÁÉÍÓÚÑáéíóúñ]{2,})\b", re.UNICODE)
#: Palabras funcionales muy frecuentes (artículos, preposiciones, conjunciones)
#: que se descartan al comparar similitud: de lo contrario, dos afirmaciones
#: sobre el mismo sujeto pero con datos opuestos pueden parecer «parecidas»
#: solo por compartir conectores, ocultando la contradicción.
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "into", "una", "uno",
        "unos", "unas", "para", "como", "pero", "porque", "cuando", "donde", "sobre",
        "entre", "hasta", "desde", "este", "esta", "estos", "estas", "ese", "esa",
        "los", "las", "del", "que", "con", "por", "sin", "más", "mas",
        "en", "y", "es", "de", "el", "la", "un", "al", "su", "sus", "lo", "le",
        "les", "se", "ya", "si", "no", "me", "mi", "tu", "o", "u", "e", "ha", "han",
        "fue", "son", "era", "eran",
    }
)

_HEURISTIC_NOTE = (
    "Clasificación generada con reglas locales (sin IA); una entrada de bajo "
    "riesgo no es infalible y puede corregirse manualmente."
)


def tokenize(text: str) -> set[str]:
    return {token.lower() for token in _TOKEN_RE.findall(text) if token.lower() not in _STOPWORDS}


def extract_subjects(text: str) -> list[str]:
    """Nombres propios probables mencionados en el texto (sujetos candidatos)."""
    subjects: list[str] = []
    for match in _PROPER_NOUN_RE.finditer(text):
        word = match.group(1)
        if word.lower() in _STOPWORDS:
            continue
        if word not in subjects:
            subjects.append(word)
    return subjects[:10]


@dataclass(slots=True)
class ContradictionCandidate:
    """Entrada confirmada que podría contradecir a la entrada propuesta."""

    entry_id: uuid.UUID
    shared_subjects: list[str]
    similarity: float


def detect_contradictions(
    content: str,
    existing: Sequence[MemoryEntry],
    *,
    similarity_threshold: float | None = None,
) -> list[ContradictionCandidate]:
    """Detecta entradas confirmadas que mencionan el mismo sujeto pero divergen.

    Heurística local (RF-04.3): si dos textos comparten un nombre propio pero su
    similitud global de tokens es baja, probablemente hablan del mismo sujeto
    con una afirmación distinta. No es una prueba semántica: solo basta para
    exigir revisión humana en vez de sobrescribir en silencio.
    """
    settings = get_settings()
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.memory_contradiction_similarity_threshold
    )
    candidate_subjects = {subject.lower() for subject in extract_subjects(content)}
    candidate_tokens = tokenize(content)
    if not candidate_subjects or not candidate_tokens:
        return []

    candidates: list[ContradictionCandidate] = []
    for entry in existing:
        existing_subjects = {subject.lower() for subject in extract_subjects(entry.content)}
        shared = candidate_subjects & existing_subjects
        if not shared:
            continue
        existing_tokens = tokenize(entry.content)
        union = candidate_tokens | existing_tokens
        similarity = len(candidate_tokens & existing_tokens) / len(union) if union else 0.0
        if similarity < threshold:
            candidates.append(
                ContradictionCandidate(
                    entry_id=entry.id,
                    shared_subjects=sorted(shared),
                    similarity=round(similarity, 4),
                )
            )
    return candidates


@dataclass(slots=True)
class ClassificationResult:
    """Resultado de clasificar una entrada de memoria candidata."""

    decision: Literal["auto_apply", "propose"]
    status: MemoryStatus
    reasons: list[str] = field(default_factory=list)
    contradictions: list[ContradictionCandidate] = field(default_factory=list)
    notes: list[str] = field(default_factory=lambda: [_HEURISTIC_NOTE])


def classify_candidate(
    content: str,
    *,
    scope: MemoryScope,
    author: MemoryAuthor,
    entry_type: MemoryEntryType,
    requested_status: MemoryStatus | None,
    existing_confirmed: Sequence[MemoryEntry],
) -> ClassificationResult:
    """Decide si una entrada se incorpora directamente o requiere aprobación.

    Regla de bajo riesgo (RF-04.3): autor humano, tipo no sensible, contenido
    corto y sin contradicción detectada frente a lo ya confirmado. Cualquier
    otro caso se convierte en propuesta (``status="pending_approval"``); nunca
    se decide automáticamente algo que contradiga una entrada confirmada ni se
    aplica sin aprobación un cambio de tipo "rule" o "relationship".
    """
    settings = get_settings()
    reasons: list[str] = []
    contradictions = detect_contradictions(content, existing_confirmed)

    if requested_status in {"canon_confirmed", "pending_approval", "discarded"}:
        reasons.append(f"El estado solicitado ({requested_status}) exige aprobación explícita.")
        return ClassificationResult(
            decision="propose", status="pending_approval", reasons=reasons,
            contradictions=contradictions,
        )

    if contradictions:
        reasons.append(
            "El contenido menciona un sujeto ya presente en memoria confirmada con una "
            "afirmación distinta: se requiere revisión antes de incorporarlo."
        )
        return ClassificationResult(
            decision="propose", status="pending_approval", reasons=reasons,
            contradictions=contradictions,
        )

    if author != "user":
        reasons.append("El origen no es el usuario: las sugerencias de IA requieren aprobación.")
        return ClassificationResult(
            decision="propose", status="pending_approval", reasons=reasons,
        )

    if entry_type in _HIGH_RISK_TYPES:
        reasons.append(
            f"El tipo «{entry_type}» puede alterar reglas importantes del AU: requiere aprobación."
        )
        return ClassificationResult(
            decision="propose", status="pending_approval", reasons=reasons,
        )

    if len(content) > settings.memory_low_risk_max_length:
        reasons.append("El contenido supera el umbral de bajo riesgo por longitud.")
        return ClassificationResult(
            decision="propose", status="pending_approval", reasons=reasons,
        )

    default_status: MemoryStatus = "contextual" if scope == "conversation" else "stable"
    status: MemoryStatus = requested_status or default_status
    reasons.append(
        "Dato explícito del usuario, de bajo riesgo y sin contradicción detectada: se "
        "incorpora directamente."
    )
    return ClassificationResult(decision="auto_apply", status=status, reasons=reasons)


def build_entry_from_content(
    *,
    story_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    scope: MemoryScope,
    content: str,
    entry_type: MemoryEntryType,
    author: MemoryAuthor,
    source: str | None,
    requested_status: MemoryStatus | None,
    existing_confirmed: Sequence[MemoryEntry],
) -> tuple[MemoryEntry, ClassificationResult]:
    """Clasifica y construye una entrada de memoria lista para persistir.

    Centraliza en un único lugar lo que antes estaba duplicado entre la
    creación manual (``POST /memory``) y la detección proactiva dentro del
    chat (RF-04.3): clasificar el contenido y construir el objeto
    :class:`MemoryEntry` resultante. No toca la base de datos —quien llama
    decide cuándo añadirla a la sesión y confirmar (``memory_repo.add_entry`` +
    ``commit``), igual que el resto de este módulo es puro y sin efectos.
    """
    classification = classify_candidate(
        content,
        scope=scope,
        author=author,
        entry_type=entry_type,
        requested_status=requested_status,
        existing_confirmed=existing_confirmed,
    )
    entry = MemoryEntry(
        id=new_uuid(),
        story_id=story_id,
        conversation_id=conversation_id if scope == "conversation" else None,
        scope=scope,
        entry_type=entry_type,
        status=classification.status,
        content=content,
        source=source,
        author=author,
        approved=classification.decision == "auto_apply",
        approved_at=utc_now() if classification.decision == "auto_apply" else None,
        classification_notes=[*classification.reasons, *classification.notes],
    )
    return entry, classification


#: Verbos declarativos de identidad, estado, posesión, lugar o parentesco que
#: suelen introducir un dato narrativo memorizable (4.3). Deliberadamente
#: conservador: prefiere no proponer nada a proponer ruido en cada mensaje del
#: chat. El Reasoning Agent (Fase 8) podrá sustituir esta heurística por una
#: detección más fina sin cambiar el contrato de esta función.
_DECLARATIVE_VERB_RE = re.compile(
    r"\b("
    r"es|son|era|eran|fue|nació en|nació el|muri[oó] en|vive en|vivía en|"
    r"trabaja (?:como|en)|tiene|tenía|se llama|es hij[oa] de|es herman[oa] de|"
    r"es (?:padre|madre) de|es (?:el|la) (?:dueñ[oa]|capitán|capitana|rey|reina|líder)"
    r")\b",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_MIN_CANDIDATE_LENGTH = 8
_MAX_CANDIDATE_LENGTH = 400


def detect_memory_candidates(content: str, *, max_candidates: int = 3) -> list[str]:
    """Detecta frases del chat candidatas a convertirse en memoria (4.3).

    Heurística local y determinista (igual criterio que ``classify_candidate``):
    una frase candidata menciona al menos un sujeto con nombre propio y
    contiene un verbo declarativo de los de arriba. No es NLU real —no
    entiende negaciones, preguntas ni hipótesis dentro de la frase—, así que
    el resultado siempre se propone como ``pending_approval`` (nunca se
    aplica solo); es una ayuda para no perder datos que el usuario mencionó de
    pasada, no una fuente de verdad.
    """
    candidates: list[str] = []
    for raw_sentence in _SENTENCE_SPLIT_RE.split(content.strip()):
        sentence = raw_sentence.strip()
        if not (_MIN_CANDIDATE_LENGTH <= len(sentence) <= _MAX_CANDIDATE_LENGTH):
            continue
        if "?" in sentence or "¿" in sentence:
            continue
        if not extract_subjects(sentence):
            continue
        if not _DECLARATIVE_VERB_RE.search(sentence):
            continue
        candidates.append(sentence)
        if len(candidates) >= max_candidates:
            break
    return candidates


def history_snapshot(entry: MemoryEntry, *, change: str, by: MemoryAuthor) -> dict[str, object]:
    """Construye el registro de historial previo a modificar una entrada."""
    return {
        "at": entry.updated_at.isoformat() if entry.updated_at else utc_now().isoformat(),
        "by": by,
        "change": change,
        "previous_content": entry.content,
        "previous_status": entry.status,
    }


def apply_history(entry: MemoryEntry, snapshot: dict[str, object]) -> None:
    """Añade una entrada al historial de cambios sin perder las anteriores."""
    entry.history = [*entry.history, snapshot]


__all__ = [
    "ClassificationResult",
    "ContradictionCandidate",
    "MemoryAuthor",
    "MemoryEntryType",
    "MemoryScope",
    "MemoryStatus",
    "apply_history",
    "build_entry_from_content",
    "classify_candidate",
    "detect_contradictions",
    "detect_memory_candidates",
    "extract_subjects",
    "history_snapshot",
    "tokenize",
]
