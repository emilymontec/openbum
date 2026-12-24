"""Evaluador de escenarios narrativos (Fase 11.4, ``roadmap.md`` §11.4).

La calidad narrativa no se puede garantizar solo con pruebas tradicionales. Este
paquete separa dos cosas:

* **Escenarios reproducibles** (``casos.json``): contexto, solicitud, criterios
  y respuestas de referencia (varias correctas y al menos una incorrecta por
  caso). Al vivir en datos versionados, el conjunto es portable y auditable.
* **Evaluador** (este módulo): aplica criterios explícitos sobre una respuesta y
  devuelve un resultado por criterio con puntuación agregada.

Regla del roadmap: *no tratar una única respuesta generada como prueba
suficiente*. Por eso ``muestras_minimas`` exige evaluar varias respuestas y un
escenario solo se considera aprobado si **todas** las muestras cumplen **todos**
los criterios.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: Archivo con los escenarios narrativos reproducibles.
RUTA_CASOS = Path(__file__).with_name("casos.json")


@dataclass(frozen=True, slots=True)
class Criterio:
    """Criterio verificable sobre una respuesta."""

    tipo: str
    descripcion: str
    valor: Any = None


@dataclass(frozen=True, slots=True)
class ResultadoCriterio:
    """Resultado de aplicar un criterio a una o varias respuestas."""

    descripcion: str
    tipo: str
    correcto: bool
    detalle: str


@dataclass(frozen=True, slots=True)
class Evaluacion:
    """Resultado agregado de evaluar un escenario con una o más respuestas."""

    escenario_id: str
    muestras: int
    resultados: list[ResultadoCriterio]

    @property
    def aprobado(self) -> bool:
        """Un escenario aprueba solo si **todos** sus criterios se cumplen."""
        return bool(self.resultados) and all(item.correcto for item in self.resultados)

    @property
    def puntuacion(self) -> float:
        """Proporción de criterios cumplidos (0.0 a 1.0)."""
        if not self.resultados:
            return 0.0
        cumplidos = sum(1 for item in self.resultados if item.correcto)
        return cumplidos / len(self.resultados)

    @property
    def fallos(self) -> list[ResultadoCriterio]:
        """Criterios incumplidos."""
        return [item for item in self.resultados if not item.correcto]


@dataclass(frozen=True, slots=True)
class Escenario:
    """Escenario de evaluación narrativa reproducible."""

    id: str
    categoria: str
    objetivo: str
    contexto: dict[str, Any]
    prompt: str
    criterios: list[Criterio]
    respuestas_correctas: dict[str, str]
    respuestas_incorrectas: dict[str, str]
    muestras_minimas: int = 1

    def construir_mensajes(self) -> list[dict[str, str]]:
        """Mensajes neutros (rol/contenido) para enviar a un proveedor de IA."""
        contexto = json.dumps(self.contexto, ensure_ascii=False, indent=2)
        return [
            {
                "role": "system",
                "content": "Escribes narrativa en español respetando el contexto dado.",
            },
            {"role": "user", "content": f"Contexto:\n{contexto}\n\nSolicitud:\n{self.prompt}"},
        ]


#: Tipos de criterio admitidos por el evaluador.
TIPOS_CRITERIO: tuple[str, ...] = (
    "must_contain",
    "must_not_contain",
    "regex",
    "min_palabras",
    "max_palabras",
    "num_lineas",
    "orden",
)


def _palabras(texto: str) -> list[str]:
    return [palabra for palabra in re.split(r"\s+", texto.strip()) if palabra]


def _lineas(texto: str) -> list[str]:
    return [linea for linea in texto.splitlines() if linea.strip()]


def _evaluar_criterio_unitario(criterio: Criterio, texto: str) -> tuple[bool, str]:
    """Aplica un criterio a una única respuesta."""
    if criterio.tipo == "must_contain":
        correcto = str(criterio.valor).casefold() in texto.casefold()
        return correcto, f"se exige incluir «{criterio.valor}»"
    if criterio.tipo == "must_not_contain":
        correcto = str(criterio.valor).casefold() not in texto.casefold()
        return correcto, f"se prohíbe incluir «{criterio.valor}»"
    if criterio.tipo == "regex":
        correcto = re.search(str(criterio.valor), texto, re.IGNORECASE | re.MULTILINE) is not None
        return correcto, f"debe casar el patrón /{criterio.valor}/"
    if criterio.tipo == "min_palabras":
        total = len(_palabras(texto))
        return total >= int(criterio.valor), f"{total} palabras (mínimo {criterio.valor})"
    if criterio.tipo == "max_palabras":
        total = len(_palabras(texto))
        return total <= int(criterio.valor), f"{total} palabras (máximo {criterio.valor})"
    if criterio.tipo == "num_lineas":
        total = len(_lineas(texto))
        return total == int(criterio.valor), f"{total} líneas (se exigen {criterio.valor})"
    if criterio.tipo == "orden":
        marcadores = [str(valor).casefold() for valor in criterio.valor]
        posiciones = []
        cursor = 0
        encontrados = 0
        plano = texto.casefold()
        for marcador in marcadores:
            indice = plano.find(marcador, cursor)
            if indice < 0:
                return False, f"falta el marcador «{marcador}»"
            posiciones.append(indice)
            cursor = indice + len(marcador)
            encontrados += 1
        correcto = encontrados == len(marcadores) and posiciones == sorted(posiciones)
        return correcto, "los marcadores aparecen en orden"
    raise ValueError(f"Tipo de criterio desconocido: {criterio.tipo}")


def evaluar_criterio(criterio: Criterio, respuestas: list[str]) -> ResultadoCriterio:
    """Aplica un criterio a todas las muestras; aprueba solo si todas lo cumplen."""
    correcto_global = True
    fallos: list[str] = []
    for indice, respuesta in enumerate(respuestas, start=1):
        correcto, detalle = _evaluar_criterio_unitario(criterio, respuesta)
        if not correcto:
            correcto_global = False
            fallos.append(f"muestra {indice}: {detalle}")
    detalle = "; ".join(fallos) if fallos else f"cumplido en {len(respuestas)} muestra(s)"
    return ResultadoCriterio(
        descripcion=criterio.descripcion,
        tipo=criterio.tipo,
        correcto=correcto_global,
        detalle=detalle,
    )


def evaluar(escenario: Escenario, respuestas: list[str]) -> Evaluacion:
    """Evalúa una o más respuestas de un escenario con sus criterios."""
    if not respuestas:
        raise ValueError("Se requiere al menos una respuesta para evaluar")
    resultados = [evaluar_criterio(criterio, respuestas) for criterio in escenario.criterios]
    return Evaluacion(
        escenario_id=escenario.id,
        muestras=len(respuestas),
        resultados=resultados,
    )


def _comprobar_escenario(datos: dict[str, Any], origen: str) -> None:
    if datos.get("tipo") not in TIPOS_CRITERIO:
        raise ValueError(f"{origen}: tipo de criterio desconocido «{datos.get('tipo')}»")
    if not datos.get("descripcion"):
        raise ValueError(f"{origen}: criterio sin descripción")


def cargar_escenarios(ruta: Path | None = None) -> list[Escenario]:
    """Carga y valida los escenarios narrativos desde ``casos.json``."""
    origen = ruta or RUTA_CASOS
    crudos = json.loads(origen.read_text(encoding="utf-8"))
    escenarios: list[Escenario] = []
    for item in crudos:
        criterios: list[Criterio] = []
        for indice, bruto in enumerate(item.get("criterios", []), start=1):
            _comprobar_escenario(bruto, f"{item.get('id')}#criterio{indice}")
            criterios.append(
                Criterio(
                    tipo=bruto["tipo"],
                    descripcion=bruto["descripcion"],
                    valor=bruto.get("valor"),
                )
            )
        escenarios.append(
            Escenario(
                id=item["id"],
                categoria=item["categoria"],
                objetivo=item["objetivo"],
                contexto=item.get("contexto", {}),
                prompt=item["prompt"],
                criterios=criterios,
                respuestas_correctas=item.get("respuestas_correctas", {}),
                respuestas_incorrectas=item.get("respuestas_incorrectas", {}),
                muestras_minimas=int(item.get("muestras_minimas", 1)),
            )
        )
    return escenarios


@dataclass(slots=True)
class Informe:
    """Informe agregado de una corrida de evaluación."""

    evaluaciones: list[Evaluacion] = field(default_factory=list)

    @property
    def aprobados(self) -> int:
        return sum(1 for evaluacion in self.evaluaciones if evaluacion.aprobado)

    @property
    def total(self) -> int:
        return len(self.evaluaciones)

    def resumen(self) -> str:
        """Texto legible con el resultado por escenario."""
        lineas = [f"Escenarios evaluados: {self.total}", f"Aprobados: {self.aprobados}"]
        for evaluacion in self.evaluaciones:
            estado = "APROBADO" if evaluacion.aprobado else "FALLIDO"
            lineas.append(
                f"- {evaluacion.escenario_id}: {estado} "
                f"({evaluacion.puntuacion:.0%}, {evaluacion.muestras} muestra(s))"
            )
            for fallo in evaluacion.fallos:
                lineas.append(f"    · {fallo.descripcion}: {fallo.detalle}")
        return "\n".join(lineas)


__all__ = [
    "RUTA_CASOS",
    "TIPOS_CRITERIO",
    "Criterio",
    "Escenario",
    "Evaluacion",
    "Informe",
    "ResultadoCriterio",
    "cargar_escenarios",
    "evaluar",
    "evaluar_criterio",
]
