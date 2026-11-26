"""Tes binder mempertahankan format run, paragraf, dan bullets."""

import shutil
from importlib import resources
from pathlib import Path

from aspose.slides_foss import FontData, NullableBool
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Pt

from autooffice.deck.render.binder import AsposeBinder


def _template_copy(tmp_path: Path) -> Path:
    """Salin template paket ke tmp_path agar binder punya berkas lokal."""
    target = tmp_path / "template.pptx"
    resource = resources.files("autooffice.deck").joinpath(
        "data",
        "templates",
        "template-indigo.pptx",
    )
    with resources.as_file(resource) as source:
        shutil.copy2(source, target)
    return target


def _shape(slide: object, name: str) -> object:
    """Cari shape berdasarkan nama."""
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def test_fill_text_preserves_run_and_paragraph_format(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    original = Presentation(str(template))
    original_paragraph = _shape(original.slides[2], "ph_title").text_frame.paragraphs[0]
    original_run = original_paragraph.runs[0]
    output = tmp_path / "out.pptx"

    binder = AsposeBinder(theme="indigo")
    binder.open(template)
    binder.clone_layout("content")
    binder.fill_text("ph_title", "Judul Baru")
    binder.save(output)

    served = Presentation(str(output))
    paragraph = _shape(served.slides[0], "ph_title").text_frame.paragraphs[0]
    run = paragraph.runs[0]
    assert paragraph.text == "Judul Baru"
    assert run.font.size == original_run.font.size
    assert run.font.bold == original_run.font.bold
    assert run.font.name == original_run.font.name
    assert paragraph.alignment == original_paragraph.alignment
    assert paragraph._p.pPr.get("algn") == original_paragraph._p.pPr.get("algn")


def test_fill_bullets_keeps_pPr_bullet_marL_and_indent(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    original = Presentation(str(template))
    original_paragraph = _shape(original.slides[2], "ph_points").text_frame.paragraphs[0]
    original_properties = original_paragraph._p.pPr
    assert original_properties is not None
    original_mar_left = original_properties.get("marL")
    original_indent = original_properties.get("indent")
    original_bullet = original_properties.find(qn("a:buChar"))
    assert original_bullet is not None
    output = tmp_path / "out.pptx"

    binder = AsposeBinder(theme="indigo")
    binder.open(template)
    binder.clone_layout("content")
    binder.fill_bullets("ph_points", ["Satu", "Dua", "Tiga"])
    binder.save(output)

    served = Presentation(str(output))
    paragraphs = _shape(served.slides[0], "ph_points").text_frame.paragraphs
    assert [paragraph.text for paragraph in paragraphs] == ["Satu", "Dua", "Tiga"]
    for paragraph in paragraphs:
        properties = paragraph._p.pPr
        assert properties is not None
        assert properties.get("marL") == original_mar_left
        assert properties.get("indent") == original_indent
        bullet = properties.find(qn("a:buChar"))
        assert bullet is not None
        assert bullet.get("char") == original_bullet.get("char")
        assert paragraph.runs[0].font.name == original_paragraph.runs[0].font.name
        assert paragraph.runs[0].font.size == original_paragraph.runs[0].font.size
        assert paragraph.runs[0].font.bold == original_paragraph.runs[0].font.bold


def test_add_notes_preserves_portion_format_and_paragraphs(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    output = tmp_path / "out.pptx"

    binder = AsposeBinder(theme="indigo")
    binder.open(template)
    binder.clone_layout("content")
    binder.add_notes("Catatan awal")

    notes_frame = binder._require_current().notes_slide_manager.notes_slide.notes_text_frame
    assert notes_frame is not None
    formatting = notes_frame.paragraphs[0].portions[0].portion_format
    formatting.font_height = 14
    formatting.latin_font = FontData("Georgia")
    formatting.font_bold = NullableBool.TRUE

    binder.add_notes("Baris pertama\nBaris kedua")
    binder.save(output)

    served = Presentation(str(output))
    notes = served.slides[0].notes_slide.notes_text_frame
    assert [paragraph.text for paragraph in notes.paragraphs] == [
        "Baris pertama",
        "Baris kedua",
    ]
    for paragraph in notes.paragraphs:
        run = paragraph.runs[0]
        assert run.font.size == Pt(14)
        assert run.font.name == "Georgia"
        assert run.font.bold is True
