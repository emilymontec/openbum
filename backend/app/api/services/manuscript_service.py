"""Editor narrativo: recuento de palabras, checkpoints y comparación (Fase 6).

Igual que ``memory_service`` y ``detection_service``, la lógica de dominio de
este módulo es **pura y determinista** (sin llamadas a un proveedor de IA ni a
la base de datos), por lo que se puede probar sin PostgreSQL. El router se
limita a orquestar estas funciones con los repositorios.

Principio rector (``roadmap.md`` §6.8): el autoguardado nunca debe inundar el
historial de versiones con una entrada por cada pulsación. ``should_checkpoint``
decide cuándo una escritura de autoguardado merece, además, una nueva fila en
``text_versions``; el contenido vigente de la escena se actualiza siempre, se
cree o no un checkpoint.
"""

from __future__ import annotations

import difflib
import hashlib
import io
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

import docx
from docx.shared import Pt
from ebooklib import epub
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer

VersionType = Literal["auto", "manual", "restore"]
ExportFormat = Literal["markdown", "txt", "docx", "pdf", "epub"]

#: Un checkpoint automático nuevo requiere, como mínimo, este intervalo desde
#: el último, o un cambio de al menos ``_CHECKPOINT_MIN_WORD_DELTA`` palabras.
#: Evita que el autoguardado (cada pocos segundos desde el editor) genere una
#: versión por cada tecla, sin perder la capacidad de restaurar un estado
#: anterior razonable.
_CHECKPOINT_MIN_INTERVAL = timedelta(minutes=5)
_CHECKPOINT_MIN_WORD_DELTA = 50

#: Etiquetas de bloque del editor (TipTap): su cierre marca un salto de línea
#: en el texto plano, para no perder la separación entre párrafos al
#: exportar o comparar versiones (una escena nunca es una sola línea gigante).
_BLOCK_BREAK_RE = re.compile(
    r"</(?:p|div|li|h[1-6]|blockquote)\s*>|<br\s*/?>", re.IGNORECASE
)
_TAG_RE = re.compile(r"<[^>]+>")
_INTRALINE_WS_RE = re.compile(r"[ \t\f\v]+", re.UNICODE)
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


def strip_html(content: str) -> str:
    """Texto plano de un contenido HTML del editor (sin etiquetas ni entidades).

    Conserva los saltos de párrafo como líneas (en vez de aplanarlo todo a una
    sola línea): tanto ``compute_word_count`` como ``diff_versions`` y la
    exportación dependen de esa estructura.
    """
    with_breaks = _BLOCK_BREAK_RE.sub("\n", content)
    without_tags = _TAG_RE.sub("", with_breaks)
    unescaped = (
        without_tags.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    lines = [_INTRALINE_WS_RE.sub(" ", line).strip() for line in unescaped.splitlines()]
    return _MULTI_BLANK_RE.sub("\n\n", "\n".join(lines)).strip()


def compute_word_count(content: str) -> int:
    """Recuento de palabras del contenido (nunca se confía al cliente)."""
    plain = strip_html(content)
    if not plain:
        return 0
    return len(_WORD_RE.findall(plain))


def compute_checksum(content: str) -> str:
    """Huella del contenido, para detectar si una escritura no cambió nada."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def should_checkpoint(
    *,
    latest_version_created_at: datetime | None,
    latest_version_content: str | None,
    new_content: str,
    now: datetime,
    min_interval: timedelta = _CHECKPOINT_MIN_INTERVAL,
    min_word_delta: int = _CHECKPOINT_MIN_WORD_DELTA,
) -> bool:
    """Decide si una escritura de autoguardado merece una versión nueva.

    Siempre ``True`` si no existe ninguna versión previa (primer guardado) o si
    el contenido no cambió respecto al anterior checkpoint en absoluto no
    cuenta como checkpoint (se evita duplicar la misma foto). En el resto de
    casos, hace falta que haya pasado ``min_interval`` desde el último
    checkpoint **o** que el recuento de palabras haya cambiado en al menos
    ``min_word_delta`` desde entonces.
    """
    if latest_version_content is None or latest_version_created_at is None:
        return True
    if new_content == latest_version_content:
        return False
    elapsed = now - latest_version_created_at
    if elapsed >= min_interval:
        return True
    word_delta = abs(compute_word_count(new_content) - compute_word_count(latest_version_content))
    return word_delta >= min_word_delta


@dataclass(frozen=True, slots=True)
class DiffLine:
    """Una línea del resultado de comparar dos versiones de una escena."""

    op: Literal["equal", "insert", "delete"]
    text: str


def diff_versions(old_content: str, new_content: str) -> list[DiffLine]:
    """Comparación línea a línea de dos versiones (texto plano, sin etiquetas).

    Pensada para una vista de comparación legible en la interfaz, no para un
    parche aplicable: cada línea queda marcada como igual, añadida o
    eliminada, en el orden en que aparece en ``new_content``.
    """
    old_lines = strip_html(old_content).splitlines()
    new_lines = strip_html(new_content).splitlines()
    matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=False)
    diff: list[DiffLine] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            diff.extend(DiffLine(op="equal", text=line) for line in new_lines[j1:j2])
        elif tag == "delete":
            diff.extend(DiffLine(op="delete", text=line) for line in old_lines[i1:i2])
        elif tag == "insert":
            diff.extend(DiffLine(op="insert", text=line) for line in new_lines[j1:j2])
        elif tag == "replace":
            diff.extend(DiffLine(op="delete", text=line) for line in old_lines[i1:i2])
            diff.extend(DiffLine(op="insert", text=line) for line in new_lines[j1:j2])
    return diff


@dataclass(frozen=True, slots=True)
class ExportScene:
    title: str
    content: str


@dataclass(frozen=True, slots=True)
class ExportChapter:
    title: str
    scenes: list[ExportScene]


@dataclass(frozen=True, slots=True)
class ExportBook:
    title: str | None
    chapters: list[ExportChapter]


def export_manuscript_markdown(story_title: str, books: list[ExportBook]) -> str:
    """Exportación personal en Markdown (sección 6.8: "exportación personal").

    Nunca incluye notas privadas ni metadatos técnicos: solo el texto que el
    autor escribió, con la misma jerarquía Historia → libro → capítulo →
    escena que usa en el editor.
    """
    parts: list[str] = [f"# {story_title}", ""]
    for book in books:
        if book.title:
            parts.append(f"## {book.title}")
            parts.append("")
        for chapter in book.chapters:
            parts.append(f"### {chapter.title}")
            parts.append("")
            for scene in chapter.scenes:
                plain = strip_html(scene.content)
                if scene.title:
                    parts.append(f"**{scene.title}**")
                    parts.append("")
                if plain:
                    parts.append(plain)
                    parts.append("")
    return "\n".join(parts).strip() + "\n"


_EXCERPT_RADIUS = 80


def build_search_excerpt(content: str, query: str, *, radius: int = _EXCERPT_RADIUS) -> str:
    """Fragmento de contexto alrededor de la primera coincidencia de ``query``
    dentro de ``content`` (texto plano), para la vista de resultados de
    búsqueda (RF-06.2). Si no hay coincidencia textual (p. ej. coincidió por
    el título de la escena, no por su contenido), devuelve el inicio del
    contenido."""
    plain = strip_html(content)
    if not plain:
        return ""
    lowered = plain.lower()
    index = lowered.find(query.lower())
    if index == -1:
        excerpt = plain[: radius * 2]
        return excerpt if len(plain) <= len(excerpt) else excerpt.rstrip() + "…"
    start = max(0, index - radius)
    end = min(len(plain), index + len(query) + radius)
    excerpt = plain[start:end].strip()
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(plain) else ""
    return f"{prefix}{excerpt}{suffix}"


def export_manuscript_txt(story_title: str, books: list[ExportBook]) -> str:
    """Exportación personal en texto plano, sin ningún marcado."""
    parts: list[str] = [story_title.upper(), "=" * len(story_title), ""]
    for book in books:
        if book.title:
            parts.append(book.title.upper())
            parts.append("")
        for chapter in book.chapters:
            parts.append(chapter.title)
            parts.append("-" * len(chapter.title))
            parts.append("")
            for scene in chapter.scenes:
                plain = strip_html(scene.content)
                if scene.title:
                    parts.append(scene.title)
                    parts.append("")
                if plain:
                    parts.append(plain)
                    parts.append("")
    return "\n".join(parts).strip() + "\n"


def export_manuscript_docx(story_title: str, books: list[ExportBook]) -> bytes:
    """Exportación personal en Word (.docx), vía ``python-docx``."""
    document = docx.Document()
    title_heading = document.add_heading(story_title, level=0)
    title_heading.style.font.size = Pt(24)
    for book in books:
        if book.title:
            document.add_heading(book.title, level=1)
        for chapter in book.chapters:
            document.add_heading(chapter.title, level=2)
            for scene in chapter.scenes:
                plain = strip_html(scene.content)
                if scene.title:
                    heading = document.add_paragraph()
                    run = heading.add_run(scene.title)
                    run.bold = True
                if plain:
                    for paragraph_text in plain.split("\n\n"):
                        document.add_paragraph(paragraph_text.replace("\n", " "))
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def export_manuscript_pdf(story_title: str, books: list[ExportBook]) -> bytes:
    """Exportación personal en PDF, vía ``reportlab`` (texto, sin maquetación
    editorial avanzada: suficiente para lectura y copia personal)."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=inch,
        rightMargin=inch,
        topMargin=inch,
        bottomMargin=inch,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle("OpenBumBody", parent=styles["BodyText"], spaceAfter=10)
    story: list[Flowable] = [Paragraph(story_title, styles["Title"]), Spacer(1, 18)]
    for book in books:
        if book.title:
            story.append(Paragraph(book.title, styles["Heading1"]))
        for chapter in book.chapters:
            story.append(Paragraph(chapter.title, styles["Heading2"]))
            for scene in chapter.scenes:
                plain = strip_html(scene.content)
                if scene.title:
                    story.append(Paragraph(f"<b>{scene.title}</b>", body_style))
                for paragraph_text in plain.split("\n\n"):
                    if paragraph_text.strip():
                        story.append(Paragraph(paragraph_text.replace("\n", "<br/>"), body_style))
    document.build(story)
    return buffer.getvalue()


def export_manuscript_epub(story_title: str, books: list[ExportBook]) -> bytes:
    """Exportación personal en EPUB, vía ``ebooklib`` (un capítulo del libro
    electrónico por cada capítulo de la Historia; los libros/partes se usan
    solo para ordenar, no generan su propia página)."""
    book = epub.EpubBook()
    book.set_identifier(f"openbum-{uuid.uuid4()}")
    book.set_title(story_title)
    book.set_language("es")

    chapters: list[epub.EpubHtml] = []
    index = 0
    for export_book in books:
        for chapter in export_book.chapters:
            index += 1
            html_parts = [f"<h1>{chapter.title}</h1>"]
            for scene in chapter.scenes:
                plain = strip_html(scene.content)
                if scene.title:
                    html_parts.append(f"<h2>{scene.title}</h2>")
                for paragraph_text in plain.split("\n\n"):
                    if paragraph_text.strip():
                        html_parts.append(f"<p>{paragraph_text}</p>")
            epub_chapter = epub.EpubHtml(
                title=chapter.title, file_name=f"chap_{index}.xhtml", lang="es"
            )
            epub_chapter.content = "\n".join(html_parts)
            book.add_item(epub_chapter)
            chapters.append(epub_chapter)

    book.toc = tuple(chapters)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", *chapters]

    buffer = io.BytesIO()
    epub.write_epub(buffer, book)
    return buffer.getvalue()


__all__ = [
    "DiffLine",
    "ExportBook",
    "ExportChapter",
    "ExportFormat",
    "ExportScene",
    "VersionType",
    "build_search_excerpt",
    "compute_checksum",
    "compute_word_count",
    "diff_versions",
    "export_manuscript_docx",
    "export_manuscript_epub",
    "export_manuscript_markdown",
    "export_manuscript_pdf",
    "export_manuscript_txt",
    "should_checkpoint",
    "strip_html",
]
