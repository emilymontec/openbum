"""Pruebas de detección de formato y extracción de texto de adjuntos (Fase 9)."""

from __future__ import annotations

import io

import pytest
from app.modules.attachments import processing
from docx import Document
from ebooklib import epub
from reportlab.pdfgen import canvas


def _build_pdf_bytes(text: str) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(100, 750, text)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _build_docx_bytes(paragraphs: list[str]) -> bytes:
    buffer = io.BytesIO()
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    document.save(buffer)
    return buffer.getvalue()


def _build_epub_bytes(chapter_html: str) -> bytes:
    book = epub.EpubBook()
    book.set_identifier("test-id")
    book.set_title("Historia de prueba")
    book.set_language("es")
    chapter = epub.EpubHtml(title="Capítulo 1", file_name="chap1.xhtml", lang="es")
    chapter.content = chapter_html
    book.add_item(chapter)
    book.toc = (chapter,)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", chapter]
    buffer = io.BytesIO()
    epub.write_epub(buffer, book)
    return buffer.getvalue()


# --- sniff_format -------------------------------------------------------------


def test_sniff_format_txt() -> None:
    assert processing.sniff_format(b"Hola mundo.", declared_filename="nota.txt") == "txt"


def test_sniff_format_markdown_por_extension() -> None:
    assert (
        processing.sniff_format(b"# Titulo\n\nTexto.", declared_filename="nota.md") == "markdown"
    )


def test_sniff_format_pdf() -> None:
    data = _build_pdf_bytes("Hola desde PDF.")
    assert processing.sniff_format(data, declared_filename="documento.pdf") == "pdf"


def test_sniff_format_docx() -> None:
    data = _build_docx_bytes(["Hola desde DOCX."])
    assert processing.sniff_format(data, declared_filename="documento.docx") == "docx"


def test_sniff_format_epub() -> None:
    data = _build_epub_bytes("<p>Hola desde EPUB.</p>")
    assert processing.sniff_format(data, declared_filename="libro.epub") == "epub"


def test_sniff_format_rtf() -> None:
    data = rb"{\rtf1\ansi Hola desde RTF.}"
    assert processing.sniff_format(data, declared_filename="documento.rtf") == "rtf"


def test_sniff_format_imagen_png() -> None:
    png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    assert processing.sniff_format(png_header, declared_filename="foto.png") == "image"


def test_sniff_format_vacio_lanza_unsupported() -> None:
    with pytest.raises(processing.UnsupportedAttachmentFormatError):
        processing.sniff_format(b"", declared_filename="vacio.txt")


def test_sniff_format_ejecutable_windows_se_rechaza() -> None:
    with pytest.raises(processing.RejectedAttachmentContentError):
        processing.sniff_format(b"MZ\x90\x00\x03", declared_filename="programa.txt")


def test_sniff_format_ejecutable_elf_se_rechaza() -> None:
    with pytest.raises(processing.RejectedAttachmentContentError):
        processing.sniff_format(b"\x7fELF\x02\x01", declared_filename="programa.docx")


def test_sniff_format_script_con_shebang_se_rechaza() -> None:
    with pytest.raises(processing.RejectedAttachmentContentError):
        processing.sniff_format(b"#!/bin/sh\necho hola", declared_filename="nota.txt")


def test_sniff_format_zip_corrupto_lanza_unsupported() -> None:
    with pytest.raises(processing.UnsupportedAttachmentFormatError):
        processing.sniff_format(b"PK\x03\x04" + b"\x00" * 10, declared_filename="a.docx")


def test_sniff_format_zip_no_docx_ni_epub() -> None:
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("algo.txt", "contenido")
    with pytest.raises(processing.UnsupportedAttachmentFormatError):
        processing.sniff_format(buffer.getvalue(), declared_filename="archivo.zip")


# --- extension_matches_format --------------------------------------------------


def test_extension_matches_format_coincide() -> None:
    assert processing.extension_matches_format("documento.pdf", "pdf") is True


def test_extension_matches_format_no_coincide() -> None:
    assert processing.extension_matches_format("documento.exe.txt", "pdf") is False


def test_extension_matches_format_sin_extension_no_es_desajuste() -> None:
    assert processing.extension_matches_format("documento", "pdf") is True


# --- extract_text ---------------------------------------------------------------


def test_extract_text_txt() -> None:
    doc = processing.extract_text(b"Primer parrafo.\n\nSegundo parrafo.", "txt")
    assert "Primer parrafo." in doc.full_text
    assert "Segundo parrafo." in doc.full_text
    assert len(doc.fragments) >= 1


def test_extract_text_pdf_incluye_numero_de_pagina() -> None:
    data = _build_pdf_bytes("Contenido de la pagina uno.")
    doc = processing.extract_text(data, "pdf")
    assert doc.fragments
    assert all(fragment.page_number == 1 for fragment in doc.fragments)
    assert "Contenido de la pagina uno." in doc.full_text


def test_extract_text_docx() -> None:
    data = _build_docx_bytes(["Parrafo uno.", "Parrafo dos."])
    doc = processing.extract_text(data, "docx")
    assert "Parrafo uno." in doc.full_text
    assert "Parrafo dos." in doc.full_text


def test_extract_text_rtf() -> None:
    data = rb"{\rtf1\ansi Hola desde un documento RTF de prueba.}"
    doc = processing.extract_text(data, "rtf")
    assert "Hola desde un documento RTF de prueba." in doc.full_text


def test_extract_text_epub_excluye_la_pagina_de_navegacion() -> None:
    data = _build_epub_bytes("<h1>Capitulo 1</h1><p>Contenido real del capitulo.</p>")
    doc = processing.extract_text(data, "epub")
    assert "Contenido real del capitulo." in doc.full_text
    # La portada de navegación de EbookLib no debe colarse como contenido narrativo.
    assert "Historia de prueba" not in doc.full_text


def test_extract_text_formato_no_procesable_lanza() -> None:
    with pytest.raises(processing.UnsupportedAttachmentFormatError):
        processing.extract_text(b"\x89PNG\r\n\x1a\n", "image")


def test_is_processable() -> None:
    assert processing.is_processable("pdf") is True
    assert processing.is_processable("image") is False
    assert processing.is_processable("other") is False


# --- chunk_text -------------------------------------------------------------------


def test_chunk_text_texto_vacio_no_produce_fragmentos() -> None:
    assert processing.chunk_text("   ") == []


def test_chunk_text_respeta_parrafos_completos() -> None:
    text = "Parrafo uno.\n\nParrafo dos.\n\nParrafo tres."
    fragments = processing.chunk_text(text, target_chars=10_000)
    # Con un objetivo grande, todo cabe en un único fragmento.
    assert len(fragments) == 1
    assert fragments[0].content == text


def test_chunk_text_divide_cuando_supera_el_objetivo() -> None:
    paragraph = "Palabra " * 50  # ~400 caracteres
    text = "\n\n".join([paragraph] * 5)
    fragments = processing.chunk_text(text, target_chars=500)
    assert len(fragments) > 1
    # Los offsets deben corresponder al texto original.
    for fragment in fragments:
        assert text[fragment.char_start : fragment.char_end] == fragment.content
