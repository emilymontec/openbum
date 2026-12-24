"""Procesamiento de adjuntos: detección de formato real y extracción de texto.

Fase 9.2 de la especificación. Funciones puras (sin acceso a red ni base de
datos) para poder probarlas sin PostgreSQL ni un entorno completo.

Formatos cubiertos, con la librería oficial de cada uno:

- ``txt`` / ``markdown``: decodificación directa (UTF-8, con reserva a
  Latin-1 para archivos antiguos).
- ``pdf``: `pypdf <https://pypdf.readthedocs.io/>`_ (pura Python).
- ``docx``: ``python-docx`` (ya usada en la Fase 6 para exportar manuscritos).
- ``rtf``: `striprtf <https://github.com/joshy/striprtf>`_ (pura Python).
- ``epub``: ``EbookLib`` (ya usada en la Fase 6), reutilizando
  ``manuscript_service.strip_html`` para limpiar el HTML de cada capítulo.

OCR de imágenes y búsqueda semántica/vectorial son explícitamente opcionales
en la especificación ("si se incorpora" / "mejora, no requisito") y no se
implementan aquí: no hay forma de verificar un motor de OCR en este entorno
de desarrollo sin introducir una dependencia de sistema no confirmada
(Tesseract u otro), lo que violaría la regla de no afirmar que algo funciona
sin haberlo probado. Las imágenes se aceptan y se guardan, pero quedan sin
texto extraído (``status="processed"`` sin fragmentos).
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Literal

import ebooklib
from docx import Document as DocxDocument
from ebooklib import epub
from pypdf import PdfReader
from striprtf.striprtf import rtf_to_text

from app.api.services.manuscript_service import strip_html

AttachmentFormat = Literal[
    "txt", "markdown", "pdf", "docx", "rtf", "epub", "image", "other"
]

#: Formatos cuyo contenido se intenta extraer y fragmentar para indexación.
#: ``image`` y ``other`` se guardan pero no se procesan (ver docstring).
_PROCESSABLE_FORMATS: frozenset[AttachmentFormat] = frozenset(
    {"txt", "markdown", "pdf", "docx", "rtf", "epub"}
)

#: Extensiones aceptadas por formato declarado, para detectar un desajuste
#: evidente entre la extensión del nombre de archivo y el formato real
#: detectado por firma de bytes (protección básica contra archivos
#: disfrazados, sección 9.2 "validar tipo real del archivo").
_EXTENSIONS_BY_FORMAT: dict[AttachmentFormat, frozenset[str]] = {
    "txt": frozenset({"txt"}),
    "markdown": frozenset({"md", "markdown"}),
    "pdf": frozenset({"pdf"}),
    "docx": frozenset({"docx"}),
    "rtf": frozenset({"rtf"}),
    "epub": frozenset({"epub"}),
    "image": frozenset({"png", "jpg", "jpeg", "gif", "webp", "bmp"}),
    "other": frozenset(),
}

#: Firmas de archivos ejecutables u otros binarios que nunca se aceptan,
#: independientemente de la extensión declarada (protección básica contra
#: archivos maliciosos, sección 9.2; no sustituye un antivirus real, que no
#: se puede verificar en este entorno).
_REJECTED_SIGNATURES: tuple[bytes, ...] = (
    b"MZ",  # Ejecutable de Windows (PE).
    b"\x7fELF",  # Ejecutable de Linux (ELF).
    b"\xca\xfe\xba\xbe",  # Mach-O (macOS, fat binary) / class de Java.
    b"#!",  # Script con shebang.
)

_IMAGE_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"RIFF", "webp"),  # Cabecera genérica RIFF; WEBP se confirma por "WEBP" en offset 8.
    (b"BM", "bmp"),
)


class UnsupportedAttachmentFormatError(Exception):
    """El contenido no corresponde a ningún formato soportado por OpenBum."""


class RejectedAttachmentContentError(Exception):
    """El contenido coincide con una firma de archivo rechazada (ejecutable, script)."""


@dataclass(slots=True)
class ExtractedFragment:
    """Un fragmento indexable del texto extraído de un adjunto (RF-09.2/9.3)."""

    content: str
    char_start: int
    char_end: int
    page_number: int | None = None


@dataclass(slots=True)
class ExtractedDocument:
    """Resultado de extraer texto de un adjunto."""

    full_text: str
    fragments: list[ExtractedFragment] = field(default_factory=list)


def sniff_format(data: bytes, *, declared_filename: str) -> AttachmentFormat:
    """Determina el formato real a partir de la firma de los bytes, no de la extensión.

    Lanza ``RejectedAttachmentContentError`` si el contenido coincide con la
    firma de un ejecutable o script, sea cual sea la extensión declarada.
    """
    if not data:
        raise UnsupportedAttachmentFormatError("El archivo está vacío")

    head = data[:16]
    for signature in _REJECTED_SIGNATURES:
        if head.startswith(signature):
            raise RejectedAttachmentContentError(
                "El contenido del archivo coincide con un ejecutable o script, "
                "que OpenBum no acepta como adjunto"
            )

    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        # DOCX y EPUB son ambos ZIP; se distinguen por su contenido interno.
        return _sniff_zip_format(data)
    if _looks_like_rtf(head):
        return "rtf"
    for signature, _image_format in _IMAGE_SIGNATURES:
        if head.startswith(signature):
            return "image"

    # Sin firma binaria reconocida: se intenta como texto plano/Markdown.
    if _looks_like_text(data):
        extension = declared_filename.rsplit(".", 1)[-1].lower() if "." in declared_filename else ""
        return "markdown" if extension in _EXTENSIONS_BY_FORMAT["markdown"] else "txt"

    raise UnsupportedAttachmentFormatError(
        "No se reconoce el formato del archivo; formatos soportados: "
        "TXT, Markdown, PDF, DOCX, RTF, EPUB e imágenes (PNG/JPG/GIF/WEBP/BMP)"
    )


def _looks_like_rtf(head: bytes) -> bool:
    return head.startswith(b"{\\rtf1") or head.startswith(b"{\\rtf")


def _looks_like_text(data: bytes) -> bool:
    sample = data[:8192]
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError:
        try:
            sample.decode("latin-1")
        except UnicodeDecodeError:
            return False
    return True


def _sniff_zip_format(data: bytes) -> AttachmentFormat:
    import zipfile

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise UnsupportedAttachmentFormatError("El archivo ZIP está corrupto o incompleto") from exc

    if "word/document.xml" in names:
        return "docx"
    if "mimetype" in names or any(name.endswith(".opf") for name in names):
        return "epub"
    raise UnsupportedAttachmentFormatError(
        "El archivo es un ZIP, pero no es un DOCX ni un EPUB reconocible"
    )


def extension_matches_format(declared_filename: str, detected_format: AttachmentFormat) -> bool:
    """``False`` si la extensión declarada no coincide con el formato real detectado.

    Un archivo sin extensión no se considera un desajuste (muchos adjuntos
    legítimos no la llevan); solo se marca desajuste cuando hay extensión y
    no está entre las esperadas para el formato detectado.
    """
    if "." not in declared_filename:
        return True
    extension = declared_filename.rsplit(".", 1)[-1].lower()
    allowed = _EXTENSIONS_BY_FORMAT.get(detected_format, frozenset())
    if not allowed:
        return True
    return extension in allowed


def is_processable(fmt: AttachmentFormat) -> bool:
    return fmt in _PROCESSABLE_FORMATS


def extract_text(data: bytes, fmt: AttachmentFormat) -> ExtractedDocument:
    """Extrae el texto completo de un adjunto procesable.

    Lanza ``UnsupportedAttachmentFormatError`` si ``fmt`` no es procesable
    (``image``/``other``): el llamador debe comprobar ``is_processable``
    antes si quiere distinguir ese caso de un error real de extracción.
    """
    if fmt == "txt" or fmt == "markdown":
        return _extract_plain_text(data)
    if fmt == "pdf":
        return _extract_pdf(data)
    if fmt == "docx":
        return _extract_docx(data)
    if fmt == "rtf":
        return _extract_rtf(data)
    if fmt == "epub":
        return _extract_epub(data)
    raise UnsupportedAttachmentFormatError(
        f"El formato {fmt!r} no se puede procesar para extraer texto"
    )


def _decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


def _extract_plain_text(data: bytes) -> ExtractedDocument:
    text = _decode_text(data)
    return ExtractedDocument(full_text=text, fragments=list(chunk_text(text)))


def _extract_pdf(data: bytes) -> ExtractedDocument:
    reader = PdfReader(io.BytesIO(data))
    pages_text: list[str] = []
    fragments: list[ExtractedFragment] = []
    cursor = 0
    for page_number, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        pages_text.append(page_text)
        if not page_text:
            continue
        for fragment in chunk_text(page_text):
            fragments.append(
                ExtractedFragment(
                    content=fragment.content,
                    char_start=cursor + fragment.char_start,
                    char_end=cursor + fragment.char_end,
                    page_number=page_number,
                )
            )
        cursor += len(page_text) + 2
    full_text = "\n\n".join(pages_text)
    return ExtractedDocument(full_text=full_text, fragments=fragments)


def _extract_docx(data: bytes) -> ExtractedDocument:
    document = DocxDocument(io.BytesIO(data))
    paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    full_text = "\n\n".join(paragraphs)
    return ExtractedDocument(full_text=full_text, fragments=list(chunk_text(full_text)))


def _extract_rtf(data: bytes) -> ExtractedDocument:
    # striprtf no publica anotaciones de tipos (ver override de mypy en pyproject.toml).
    text: str = rtf_to_text(_decode_text(data))  # type: ignore[no-untyped-call]
    return ExtractedDocument(full_text=text, fragments=list(chunk_text(text)))


def _extract_epub(data: bytes) -> ExtractedDocument:
    book = epub.read_epub(io.BytesIO(data), options={"ignore_ncx": True})
    chapter_texts: list[str] = []
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        # La página de navegación (tabla de contenidos generada por EbookLib)
        # no es contenido narrativo: se excluye para no indexarla como si lo fuera.
        if isinstance(item, epub.EpubNav | epub.EpubCoverHtml):
            continue
        raw_content = item.get_content()
        html = (
            raw_content.decode("utf-8", errors="replace")
            if isinstance(raw_content, bytes)
            else raw_content
        )
        chapter_texts.append(strip_html(html))
    full_text = "\n\n".join(text for text in chapter_texts if text.strip())
    return ExtractedDocument(full_text=full_text, fragments=list(chunk_text(full_text)))


def chunk_text(
    text: str, *, target_chars: int = 1200
) -> list[ExtractedFragment]:
    """Divide un texto en fragmentos indexables, respetando párrafos completos.

    Acumula párrafos (separados por línea en blanco) hasta acercarse a
    ``target_chars`` antes de cerrar un fragmento, en vez de cortar a tamaño
    fijo: evita partir una frase a la mitad y mantiene cada fragmento legible
    por sí solo, igual que ``manuscript_service.build_search_excerpt`` prioriza
    un contexto legible sobre un recorte mecánico.
    """
    if not text.strip():
        return []

    paragraphs = [paragraph for paragraph in text.split("\n\n") if paragraph.strip()]
    if not paragraphs:
        paragraphs = [text]

    fragments: list[ExtractedFragment] = []
    current_parts: list[str] = []
    current_len = 0
    search_from = 0

    def flush() -> None:
        nonlocal current_parts, current_len, search_from
        if not current_parts:
            return
        content = "\n\n".join(current_parts)
        start = text.index(current_parts[0], search_from)
        end = start + len(content)
        fragments.append(ExtractedFragment(content=content, char_start=start, char_end=end))
        search_from = end
        current_parts = []
        current_len = 0

    for paragraph in paragraphs:
        if current_len + len(paragraph) > target_chars and current_parts:
            flush()
        current_parts.append(paragraph)
        current_len += len(paragraph)
    flush()
    return fragments


__all__ = [
    "AttachmentFormat",
    "ExtractedDocument",
    "ExtractedFragment",
    "RejectedAttachmentContentError",
    "UnsupportedAttachmentFormatError",
    "chunk_text",
    "extension_matches_format",
    "extract_text",
    "is_processable",
    "sniff_format",
]
