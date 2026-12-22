"""Pruebas puras del catálogo de herramientas narrativas (Fase 7.1).

No usan base de datos: el catálogo y la construcción del *system prompt* son
funciones puras sobre datos en memoria.
"""

from __future__ import annotations

import pytest
from app.api.services import narrative_tools_service
from app.core.exceptions import NotFoundError
from app.modules.ai.orchestrator import TASK_TYPE_LABELS, TaskType


def test_catalogo_tiene_las_13_herramientas_sin_general() -> None:
    tools = narrative_tools_service.list_tools()
    task_types = {tool.task_type for tool in tools}

    assert len(tools) == 13
    assert "general" not in task_types
    # Debe coincidir exactamente con las categorías del orquestador (Fase 8.1),
    # salvo "general", que no tiene herramienta propia.
    assert task_types == set(TASK_TYPE_LABELS) - {"general"}


def test_cada_herramienta_tiene_instrucciones_entradas_salidas_y_criterios() -> None:
    for tool in narrative_tools_service.list_tools():
        assert tool.label == TASK_TYPE_LABELS[tool.task_type]
        assert tool.description
        assert tool.input_description
        assert tool.output_description
        assert len(tool.acceptance_criteria) >= 1
        assert tool.instruction


def test_get_tool_devuelve_la_herramienta_pedida() -> None:
    tool = narrative_tools_service.get_tool("scene_writing")
    assert tool.task_type == "scene_writing"


def test_get_tool_general_lanza_not_found() -> None:
    with pytest.raises(NotFoundError):
        narrative_tools_service.get_tool("general")


def test_get_tool_tipo_desconocido_lanza_not_found() -> None:
    with pytest.raises(NotFoundError):
        narrative_tools_service.get_tool("no_existe")  # type: ignore[arg-type]


def test_build_tool_system_prompt_combina_contexto_e_instruccion() -> None:
    tool = narrative_tools_service.get_tool("continuity_review")
    combined = narrative_tools_service.build_tool_system_prompt(
        tool, base_system_prompt="Reglas del AU: ..."
    )

    assert "Reglas del AU: ..." in combined
    assert tool.instruction in combined
    assert combined.index("Reglas del AU") < combined.index(tool.instruction)


def test_build_tool_system_prompt_sin_contexto_base() -> None:
    tool = narrative_tools_service.get_tool("summary")
    combined = narrative_tools_service.build_tool_system_prompt(tool, base_system_prompt=None)

    assert tool.instruction in combined


@pytest.mark.parametrize("task_type", list(TASK_TYPE_LABELS))
def test_task_type_sigue_siendo_literal_valido(task_type: TaskType) -> None:
    # Si el Literal de orchestrator cambia sin actualizar el catálogo, este
    # test documenta el desajuste en vez de fallar en tiempo de ejecución.
    if task_type == "general":
        with pytest.raises(NotFoundError):
            narrative_tools_service.get_tool(task_type)
    else:
        assert narrative_tools_service.get_tool(task_type).task_type == task_type
