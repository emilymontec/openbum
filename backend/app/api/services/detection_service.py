"""Detección híbrida de Historias y propuesta de configuración inicial.

Implementación **heurística y determinista** (reglas locales), sin llamar a
ningún proveedor de IA: el AI Gateway llega en la Fase 3. Estas funciones son
puras y por tanto verificables con pruebas unitarias sin base de datos.

Principio rector (``modelo-datos.md`` §1.6): nunca presentar una inferencia como
un hecho. Cada indicio se clasifica como ``explicit`` (presente en el texto) o
``inferred`` (derivado por reglas), y toda propuesta requiere aprobación.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence

from app.api.schemas.detection import (
    ConfigProposal,
    DetectionCandidate,
    DetectionIndicators,
    DetectionResult,
)

#: Marcadores de universo alternativo reconocidos por reglas.
AU_MARKERS: tuple[str, ...] = (
    "universo alternativo",
    "universo alterno",
    "canon divergente",
    "crossover",
    "qué pasaría si",
    "que pasaria si",
    "what if",
    " au ",
)

#: Umbrales de decisión de la detección.
_ASSIGN_THRESHOLD = 0.6
_ASK_THRESHOLD = 0.3
_AMBIGUITY_MARGIN = 0.2

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_PROPER_NOUN_RE = re.compile(r"\b([A-ZÁÉÍÓÚÑ][\w'ÁÉÍÓÚÑáéíóúñ]{2,})\b", re.UNICODE)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "into", "una", "uno",
        "unos", "unas", "para", "como", "pero", "porque", "cuando", "donde", "sobre",
        "entre", "hasta", "desde", "este", "esta", "estos", "estas", "ese", "esa",
        "los", "las", "del", "que", "con", "por", "sin", "más", "mas",
    }
)

#: Nota común a todos los resultados: la coincidencia es una propuesta.
_PROPOSAL_NOTE = (
    "Las coincidencias se basan en reglas locales sobre el texto aportado: son "
    "propuestas, no hechos confirmados."
)


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN_RE.findall(text)]


def _character_mentions(text: str) -> list[str]:
    """Nombres propios probables (inferidos), ignorando inicio de frase."""
    mentions: list[str] = []
    for match in _PROPER_NOUN_RE.finditer(text):
        start = match.start()
        if start == 0:
            continue
        previous = text[:start].rstrip()
        if previous and previous[-1] in ".!?…":
            continue
        word = match.group(1)
        if word.lower() in _STOPWORDS:
            continue
        if word not in mentions:
            mentions.append(word)
    return mentions[:10]


def _au_markers(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for marker in AU_MARKERS:
        if marker in lower:
            found.append(marker.strip())
    return found


def analyze(
    text: str,
    candidates: Sequence[tuple[uuid.UUID, str]],
    *,
    active_story_id: uuid.UUID | None = None,
) -> DetectionResult:
    """Compara el texto con las Historias existentes y recomienda una acción.

    ``candidates`` son pares ``(story_id, title)`` del catálogo de la Historia.
    """
    lower = text.lower()
    text_token_set = set(_tokens(text))

    evaluated: list[DetectionCandidate] = []
    for story_id, title in candidates:
        title_clean = title.strip()
        title_tokens = set(_tokens(title_clean))
        if not title_tokens:
            continue
        phrase_match = len(title_clean) >= 3 and title_clean.lower() in lower
        matched_tokens = sorted(token for token in title_tokens if token in text_token_set)
        overlap = len(matched_tokens) / len(title_tokens)
        score = 1.0 if phrase_match else round(overlap, 4)
        if score <= 0:
            continue
        if phrase_match:
            evidence = [f"El texto menciona «{title_clean}»"]
        else:
            evidence = ["Coinciden palabras del título: " + ", ".join(matched_tokens)]
        evaluated.append(
            DetectionCandidate(
                story_id=story_id,
                title=title_clean,
                score=score,
                matched_indicators=evidence,
                basis="explicit" if phrase_match else "inferred",
            )
        )

    evaluated.sort(key=lambda candidate: (-candidate.score, candidate.title))

    reasons: list[str] = []
    if not evaluated:
        recommended_action = "create_new"
        confidence = "low"
        reasons.append(
            "Ninguna Historia existente comparte indicios suficientes con el texto."
        )
    else:
        best = evaluated[0]
        second = evaluated[1].score if len(evaluated) > 1 else 0.0
        reasons.append(
            f"La Historia «{best.title}» es la mejor coincidencia (puntuación {best.score:.2f})."
        )
        if best.score >= _ASSIGN_THRESHOLD and (best.score - second) >= _AMBIGUITY_MARGIN:
            recommended_action = "assign"
            confidence = "high"
            reasons.append("La coincidencia es clara y no hay otra Historia tan próxima.")
        elif best.score >= _ASK_THRESHOLD:
            recommended_action = "ask"
            confidence = "medium"
            if len(evaluated) > 1 and best.score - second < _AMBIGUITY_MARGIN:
                reasons.append("Hay más de una Historia plausible: se requiere confirmación.")
            else:
                reasons.append("La coincidencia es parcial: conviene confirmarla con el usuario.")
        else:
            recommended_action = "create_new"
            confidence = "low"
            reasons.append(
                "La coincidencia es débil; probablemente corresponda a una Historia nueva."
            )

    if active_story_id is not None:
        reasons.append("Se ha tenido en cuenta la Historia activa indicada por el usuario.")

    indicators = DetectionIndicators(
        au_markers=_au_markers(text),
        fandom_mentions=[
            candidate.title for candidate in evaluated if candidate.basis == "explicit"
        ],
        character_mentions=_character_mentions(text),
    )

    return DetectionResult(
        recommended_action=recommended_action,
        confidence=confidence,
        active_story_id=active_story_id,
        candidates=evaluated,
        indicators=indicators,
        reasons=reasons,
        notes=[_PROPOSAL_NOTE],
    )


def build_config_proposal(text: str) -> ConfigProposal:
    """Propone una configuración inicial separando explícito, inferido y sugerido."""
    au_markers = _au_markers(text)
    characters = _character_mentions(text)

    explicit: dict[str, object] = {}
    if au_markers:
        explicit["au_markers"] = au_markers

    inferred: dict[str, object] = {"language": "es"}
    if characters:
        inferred["characters"] = characters
    inferred["character_mentions_provided"] = bool(characters)

    instructions: list[str] = [
        "Mantén la coherencia interna del AU y no mezcles el canon base con las adaptaciones.",
        "Pregunta antes de introducir cambios importantes en el canon o en las reglas "
        "del universo.",
    ]
    if au_markers:
        instructions.append(
            "Respeta las reglas del universo alternativo descritas en el texto aportado."
        )

    suggested: dict[str, object] = {
        "general_instructions": instructions,
        "writing_preferences": {"language": "es", "pov": "no especificado"},
    }

    notes = [
        "Propuesta generada con reglas locales; el AI Gateway (Fase 3) la enriquecerá.",
        "Nada se aplica automáticamente: el usuario debe aceptar, editar o rechazar.",
        "Los elementos inferidos y sugeridos no son hechos confirmados.",
    ]
    if not au_markers:
        notes.append("No se detectaron marcadores explícitos de AU en el texto.")

    return ConfigProposal(
        explicit=explicit,
        inferred=inferred,
        suggested=suggested,
        requires_approval=True,
        notes=notes,
    )


__all__ = ["AU_MARKERS", "analyze", "build_config_proposal"]
