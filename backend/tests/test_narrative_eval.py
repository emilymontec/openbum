"""Runner de la evaluación narrativa (Fase 11.4, ``roadmap.md`` §11.4).

Comprueba el conjunto de escenarios y el evaluador con criterios explícitos:

* El conjunto cubre las diez dimensiones que pide el roadmap.
* Cada escenario exige **más de una muestra** (no se valida una respuesta suelta).
* Las respuestas de referencia aprueban todos los criterios y las respuestas
  incorrectas fallan al menos uno (el evaluador discrimina).
* El evaluador es determinista.
* Corrida opcional contra un proveedor real: se omite si no hay uno configurado
  (variables ``OPENBUM_EVAL_BASE_URL`` y ``OPENBUM_EVAL_MODEL``).
"""

from __future__ import annotations

import os

import pytest
from app.modules.ai.adapters.factory import build_adapter
from app.modules.ai.types import AdapterConfig, ChatMessage, ChatRequest

from narrative_eval import (
    TIPOS_CRITERIO,
    Informe,
    cargar_escenarios,
    evaluar,
)

#: Categorías obligatorias del bloque 11.4 del roadmap.
CATEGORIAS_ESPERADAS = {
    "Respeto de instrucciones",
    "Respeto de personalidad y voz",
    "Continuidad temporal",
    "Distinción entre canon y AU",
    "Recuperación correcta de memoria",
    "Manejo de contradicciones",
    "Respuestas cuando falta información",
    "Conservación de restricciones en prompts largos",
    "Comportamiento al cambiar de modelo",
    "Consistencia entre modo individual y multiagente",
}

ESCENARIOS = cargar_escenarios()
IDS = [escenario.id for escenario in ESCENARIOS]


def test_el_conjunto_cubre_las_diez_categorias() -> None:
    """El conjunto de escenarios cubre las diez dimensiones exigidas."""
    categorias = {escenario.categoria for escenario in ESCENARIOS}
    assert categorias >= CATEGORIAS_ESPERADAS
    assert len(ESCENARIOS) == len(CATEGORIAS_ESPERADAS)


def test_los_tipos_de_criterio_son_conocidos() -> None:
    """Todo criterio de todo escenario usa un tipo admitido por el evaluador."""
    for escenario in ESCENARIOS:
        assert escenario.criterios, f"{escenario.id} no define criterios"
        for criterio in escenario.criterios:
            assert criterio.tipo in TIPOS_CRITERIO


def test_los_escenarios_exigen_varias_muestras() -> None:
    """Ningún escenario se da por bueno con una única respuesta generada."""
    for escenario in ESCENARIOS:
        assert escenario.muestras_minimas >= 2, escenario.id
        assert len(escenario.respuestas_correctas) >= escenario.muestras_minimas, escenario.id
        assert escenario.respuestas_incorrectas, escenario.id


@pytest.mark.parametrize("escenario", ESCENARIOS, ids=IDS)
def test_las_respuestas_de_referencia_aprueban(escenario) -> None:
    """Las respuestas de referencia satisfacen todos los criterios del caso."""
    resultado = evaluar(escenario, list(escenario.respuestas_correctas.values()))
    assert resultado.aprobado, "\n".join(
        f"{item.descripcion}: {item.detalle}" for item in resultado.fallos
    )
    assert resultado.puntuacion == 1.0


@pytest.mark.parametrize("escenario", ESCENARIOS, ids=IDS)
def test_las_respuestas_incorrectas_fallan(escenario) -> None:
    """Las respuestas incorrectas incumplen al menos un criterio (discrimina)."""
    resultado = evaluar(escenario, list(escenario.respuestas_incorrectas.values()))
    assert not resultado.aprobado
    assert resultado.fallos


def test_el_evaluador_es_determinista() -> None:
    """La misma entrada produce siempre el mismo resultado."""
    escenario = ESCENARIOS[0]
    respuestas = list(escenario.respuestas_correctas.values())
    primera = evaluar(escenario, respuestas)
    segunda = evaluar(escenario, respuestas)
    assert primera.puntuacion == segunda.puntuacion
    assert [item.correcto for item in primera.resultados] == [
        item.correcto for item in segunda.resultados
    ]


def _proveedor_configurado() -> bool:
    base_url = os.environ.get("OPENBUM_EVAL_BASE_URL")
    model_name = os.environ.get("OPENBUM_EVAL_MODEL")
    return bool(base_url) and bool(model_name)


@pytest.mark.narrative_eval
async def test_corrida_real_contra_proveedor() -> None:
    """Evalúa los escenarios contra un proveedor OpenAI-compatible real.

    Repite cada escenario al menos ``muestras_minimas`` veces (por defecto tres,
    ajustable con ``OPENBUM_EVAL_MUESTRAS``) y exige que todas las muestras
    aprueben. Se omite si no hay proveedor configurado.
    """
    if not _proveedor_configurado():
        pytest.skip("No hay proveedor de IA configurado para la evaluación narrativa")

    base_url = os.environ["OPENBUM_EVAL_BASE_URL"]
    model_name = os.environ["OPENBUM_EVAL_MODEL"]
    muestras = int(os.environ.get("OPENBUM_EVAL_MUESTRAS", "3"))
    adapter = build_adapter(
        AdapterConfig(
            provider="openai_compatible",
            base_url=base_url,
            api_key=os.environ.get("OPENBUM_EVAL_API_KEY"),
            is_local=True,
        )
    )

    informe = Informe()
    for escenario in ESCENARIOS:
        respuestas: list[str] = []
        for _ in range(max(muestras, escenario.muestras_minimas)):
            messages = [
                ChatMessage(role=mensaje["role"], content=mensaje["content"])  # type: ignore[arg-type]
                for mensaje in escenario.construir_mensajes()
            ]
            resultado = await adapter.chat(
                ChatRequest(model=model_name, messages=messages, temperature=0.2)
            )
            respuestas.append(resultado.content)
        informe.evaluaciones.append(evaluar(escenario, respuestas))

    assert informe.aprobados == informe.total, informe.resumen()
