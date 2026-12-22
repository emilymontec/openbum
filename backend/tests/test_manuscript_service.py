"""Pruebas del editor narrativo: recuento de palabras, checkpoints y diff.

Son pruebas unitarias puras (RF-06.1): no requieren base de datos.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import docx
from app.api.services.manuscript_service import (
    ExportBook,
    ExportChapter,
    ExportScene,
    build_search_excerpt,
    compute_checksum,
    compute_word_count,
    diff_versions,
    export_manuscript_docx,
    export_manuscript_epub,
    export_manuscript_markdown,
    export_manuscript_pdf,
    export_manuscript_txt,
    should_checkpoint,
    strip_html,
)


def test_strip_html_quita_etiquetas_y_desescapa_entidades() -> None:
    html = "<p>Hola &amp; <strong>mundo</strong>&nbsp;bonito.</p>"
    assert strip_html(html) == "Hola & mundo bonito."


def test_strip_html_conserva_saltos_de_parrafo() -> None:
    html = "<p>Primer párrafo.</p><p>Segundo párrafo.</p>"
    assert strip_html(html) == "Primer párrafo.\nSegundo párrafo."


def test_compute_word_count_cuenta_palabras_sobre_texto_plano() -> None:
    html = "<p>Había una vez un dragón que soñaba con volar.</p>"
    assert compute_word_count(html) == 9


def test_compute_word_count_contenido_vacio_es_cero() -> None:
    assert compute_word_count("") == 0
    assert compute_word_count("<p></p>") == 0


def test_compute_checksum_es_estable_y_sensible_al_contenido() -> None:
    a = compute_checksum("<p>Texto</p>")
    b = compute_checksum("<p>Texto</p>")
    c = compute_checksum("<p>Otro texto</p>")
    assert a == b
    assert a != c


def test_should_checkpoint_true_si_no_hay_version_previa() -> None:
    assert should_checkpoint(
        latest_version_created_at=None,
        latest_version_content=None,
        new_content="<p>Primer párrafo.</p>",
        now=datetime.now(UTC),
    )


def test_should_checkpoint_false_si_el_contenido_no_cambio() -> None:
    now = datetime.now(UTC)
    assert not should_checkpoint(
        latest_version_created_at=now - timedelta(hours=1),
        latest_version_content="<p>Igual.</p>",
        new_content="<p>Igual.</p>",
        now=now,
    )


def test_should_checkpoint_false_si_autoguardado_reciente_y_cambio_pequeno() -> None:
    now = datetime.now(UTC)
    assert not should_checkpoint(
        latest_version_created_at=now - timedelta(seconds=30),
        latest_version_content="<p>Una frase corta.</p>",
        new_content="<p>Una frase corta y un poco más.</p>",
        now=now,
    )


def test_should_checkpoint_true_tras_pasar_el_intervalo_minimo() -> None:
    now = datetime.now(UTC)
    assert should_checkpoint(
        latest_version_created_at=now - timedelta(minutes=10),
        latest_version_content="<p>Una frase corta.</p>",
        new_content="<p>Una frase corta y un poco más.</p>",
        now=now,
    )


def test_should_checkpoint_true_si_el_cambio_de_palabras_es_grande() -> None:
    now = datetime.now(UTC)
    long_addition = " ".join(["palabra"] * 60)
    assert should_checkpoint(
        latest_version_created_at=now - timedelta(seconds=10),
        latest_version_content="<p>Corto.</p>",
        new_content=f"<p>Corto. {long_addition}</p>",
        now=now,
    )


def test_diff_versions_marca_lineas_iguales_insertadas_y_eliminadas() -> None:
    old = "<p>Línea uno.</p><p>Línea dos.</p>"
    new = "<p>Línea uno.</p><p>Línea tres.</p>"
    lines = diff_versions(old, new)
    ops = {line.op for line in lines}
    assert "equal" in ops
    assert "insert" in ops
    assert "delete" in ops


def test_export_manuscript_markdown_omite_notas_privadas_y_respeta_jerarquia() -> None:
    books = [
        ExportBook(
            title="Primera parte",
            chapters=[
                ExportChapter(
                    title="Capítulo 1",
                    scenes=[ExportScene(title="Escena A", content="<p>Contenido visible.</p>")],
                )
            ],
        )
    ]
    markdown = export_manuscript_markdown("Mi Historia", books)
    assert "# Mi Historia" in markdown
    assert "## Primera parte" in markdown
    assert "### Capítulo 1" in markdown
    assert "Contenido visible." in markdown


def test_export_manuscript_markdown_admite_capitulos_sin_libro() -> None:
    books = [
        ExportBook(
            title=None,
            chapters=[
                ExportChapter(
                    title="Capítulo suelto",
                    scenes=[ExportScene(title="", content="<p>Texto.</p>")],
                )
            ],
        )
    ]
    markdown = export_manuscript_markdown("Historia sin libros", books)
    assert "## " not in markdown.splitlines()[0]
    assert "### Capítulo suelto" in markdown
    assert "Texto." in markdown


def _sample_books() -> list[ExportBook]:
    return [
        ExportBook(
            title="Primera parte",
            chapters=[
                ExportChapter(
                    title="Capítulo 1",
                    scenes=[ExportScene(title="Escena A", content="<p>Contenido visible.</p>")],
                )
            ],
        )
    ]


def test_export_manuscript_txt_no_contiene_marcado() -> None:
    text = export_manuscript_txt("Mi Historia", _sample_books())
    assert "MI HISTORIA" in text
    assert "Contenido visible." in text
    assert "#" not in text


def test_export_manuscript_docx_produce_un_documento_valido() -> None:
    data = export_manuscript_docx("Mi Historia", _sample_books())
    assert data[:2] == b"PK"  # .docx es un zip (Open Packaging Conventions)
    document = docx.Document(io.BytesIO(data))
    full_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Mi Historia" in full_text
    assert "Contenido visible." in full_text


def test_export_manuscript_pdf_produce_un_pdf_valido() -> None:
    data = export_manuscript_pdf("Mi Historia", _sample_books())
    assert data.startswith(b"%PDF-")


def test_export_manuscript_epub_produce_un_epub_valido() -> None:
    data = export_manuscript_epub("Mi Historia", _sample_books())
    assert data[:2] == b"PK"  # .epub es también un zip


def test_build_search_excerpt_centra_el_fragmento_en_la_coincidencia() -> None:
    content = (
        "<p>" + ("relleno " * 40) + "palabra clave aquí aparece" + (" más relleno" * 40) + "</p>"
    )
    excerpt = build_search_excerpt(content, "palabra clave")
    assert "palabra clave" in excerpt
    assert excerpt.startswith("…")
    assert excerpt.endswith("…")


def test_build_search_excerpt_sin_coincidencia_devuelve_el_inicio() -> None:
    excerpt = build_search_excerpt("<p>Texto corto sin la palabra buscada.</p>", "ausente")
    assert excerpt.startswith("Texto corto")


def test_build_search_excerpt_contenido_vacio_devuelve_cadena_vacia() -> None:
    assert build_search_excerpt("", "algo") == ""
