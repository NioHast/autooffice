"""Tes komponen tabel varian, code, quote, dan verifikasinya."""

import shutil
from importlib import resources
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

from autooffice.deck.errors import DECK_FIT, DECK_OUTPUT, DeckError
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR, TableIR
from autooffice.deck.render.binder import AsposeBinder
from autooffice.deck.render.build import normalize_package
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import resolve_theme


def _template_copy(tmp_path: Path) -> Path:
    """Salin template indigo ke tmp_path untuk fixture sementara."""
    target = tmp_path / "template.pptx"
    resource = resources.files("autooffice.deck").joinpath(
        "data",
        "templates",
        "template-indigo.pptx",
    )
    with resources.as_file(resource) as source:
        shutil.copy2(source, target)
    return target


def _resize_shape(
    template: Path,
    slide_index: int,
    name: str,
    *,
    new_name: str | None = None,
    height_pt: float,
    width_pt: float | None = None,
) -> None:
    """Ganti nama opsional dan patok ukuran satu shape untuk uji kapasitas."""
    presentation = Presentation(str(template))
    slide = presentation.slides[slide_index]
    shape = next(item for item in slide.shapes if item.name == name)
    if new_name is not None:
        shape.name = new_name
    shape.height = Pt(height_pt)
    if width_pt is not None:
        shape.width = Pt(width_pt)
    presentation.save(str(template))


def _rename_content_shape(
    template: Path,
    name: str,
    *,
    height_pt: float,
    width_pt: float | None = None,
) -> None:
    """Ganti nama shape isi content dan patok ukuran area untuk kapasitas."""
    _resize_shape(
        template,
        2,
        "ph_points",
        new_name=name,
        height_pt=height_pt,
        width_pt=width_pt,
    )


def _clone_with_slot(template: Path, layout: str, slot: str) -> AsposeBinder:
    """Buka template, clone satu layout, dan sisakan satu placeholder."""
    binder = AsposeBinder()
    binder.open(template)
    binder.clone_layout(layout)
    for name in binder.placeholder_names():
        if name != slot:
            binder.remove_placeholder(name)
    return binder


def _shape(slide: object, name: str) -> object:
    """Cari shape berdasarkan nama pada slide hasil."""
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _deck(block: BlockIR, *, layout: str = "content") -> DeckIR:
    """Bentuk DeckIR satu slide untuk verifikasi output."""
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Komponen", "author": "Tim"},
        theme_name="indigo",
        slides=(SlideIR(slide_id="s01", layout=layout, order=0, blocks=(block,)),),
    )


def _render_code(template: Path, output: Path, text: str) -> None:
    """Render satu blok kode ke shape kode pada template fixture."""
    binder = _clone_with_slot(template, "content", "ph_code")
    try:
        binder.fill_code("ph_code", text)
        binder.rename_placeholder("ph_code", "code1")
        binder.save(output)
    finally:
        binder.close()


def _render_quote(
    template: Path,
    output: Path,
    text: str,
    source: str | None = None,
) -> None:
    """Render satu kutipan beserta sumber opsional."""
    binder = _clone_with_slot(template, "content", "ph_quote")
    try:
        binder.fill_quote("ph_quote", text, source)
        binder.rename_placeholder("ph_quote", "quote1")
        binder.save(output)
    finally:
        binder.close()


def test_fill_code_keeps_lines_and_uses_monospace_token(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=300)
    output = tmp_path / "code.pptx"
    theme = resolve_theme("indigo")

    _render_code(template, output, "alpha()\nbeta()")

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "code1")
    assert shape.text_frame.word_wrap is False
    paragraphs = shape.text_frame.paragraphs
    assert [paragraph.text for paragraph in paragraphs] == ["alpha()", "beta()"]
    for paragraph in paragraphs:
        run = paragraph.runs[0]
        assert run.font.name == theme.code.family
        assert run.font.size == Pt(theme.code.size_pt)
        assert run.font.italic is False
        assert paragraph.alignment == PP_ALIGN.LEFT
        properties = paragraph._p.pPr
        assert properties is not None
        assert properties.find(qn("a:buNone")) is not None
        assert properties.find(qn("a:buChar")) is None
        spacing = properties.find(qn("a:lnSpc")).find(qn("a:spcPts"))
        assert spacing.get("val") == str(round(theme.code.size_pt * theme.code.line_height * 100))


def test_fill_code_rejects_overflow_with_slide_slot_and_numbers(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=20)
    binder = _clone_with_slot(template, "content", "ph_code")

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_code("ph_code", "satu\ndua\ntiga")
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].code" in error.path
    assert "48.6 pt" in error.message
    assert "20.0 pt" in error.message


def test_fill_code_rejects_line_longer_than_monospace_capacity(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=300)
    binder = _clone_with_slot(template, "content", "ph_code")
    text = "x" * 200

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_code("ph_code", text)
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].code" in error.path
    assert "200 unit lebar" in error.message
    assert "maksimum 109 unit" in error.message
    assert "butuh 1440.0 pt" in error.message
    assert "tersedia 787.0 pt" in error.message


def test_fill_code_counts_cjk_characters_as_two_units(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=300)
    binder = _clone_with_slot(template, "content", "ph_code")

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_code("ph_code", "漢" * 57)
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].code" in error.path
    assert "114 unit lebar" in error.message
    assert "maksimum 109 unit" in error.message


def test_fill_quote_counts_cjk_characters_as_two_units(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=30, width_pt=400)
    binder = _clone_with_slot(template, "content", "ph_quote")

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_quote("ph_quote", "漢" * 30)
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].quote" in error.path
    assert "butuh 43.2 pt" in error.message
    assert "tersedia 30.0 pt" in error.message


def test_fill_quote_uses_italic_and_smaller_source_paragraph(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=300)
    output = tmp_path / "quote.pptx"
    theme = resolve_theme("indigo")

    _render_quote(template, output, "Kutipan satu\nKutipan dua", "Sumber: wawancara")

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "quote1")
    paragraphs = shape.text_frame.paragraphs
    assert [paragraph.text for paragraph in paragraphs] == [
        "Kutipan satu",
        "Kutipan dua",
        "Sumber: wawancara",
    ]
    for paragraph in paragraphs[:2]:
        run = paragraph.runs[0]
        assert run.font.size == Pt(theme.quote.size_pt)
        assert run.font.italic is True
        assert paragraph._p.pPr.find(qn("a:buNone")) is not None
    source_run = paragraphs[2].runs[0]
    assert source_run.font.size == Pt(theme.typography.caption_pt)
    assert source_run.font.italic is False


def test_fill_quote_rejects_overflow_with_slide_slot_and_numbers(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=40)
    binder = _clone_with_slot(template, "content", "ph_quote")

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_quote("ph_quote", "Kutipan satu\nKutipan dua", "Sumber")
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].quote" in error.path
    assert "54.0 pt" in error.message
    assert "40.0 pt" in error.message


def test_fill_quote_rejects_wrapped_text_over_capacity(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=200, width_pt=400)
    binder = _clone_with_slot(template, "content", "ph_quote")
    text = ("kata " * 120)[:600]

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_quote("ph_quote", text)
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].quote" in error.path
    assert "butuh 324.0 pt" in error.message
    assert "tersedia 200.0 pt" in error.message


def test_fill_quote_accepts_short_text_that_wraps(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=200, width_pt=400)
    output = tmp_path / "quote.pptx"
    text = ("kata " * 20)[:100]

    _render_quote(template, output, text)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "quote1")
    assert shape.text_frame.word_wrap is True
    assert [paragraph.text for paragraph in shape.text_frame.paragraphs] == [text]


def test_fill_quote_rejects_one_long_paragraph_that_only_overflows_after_wrap(
    tmp_path: Path,
) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=60, width_pt=400)
    binder = _clone_with_slot(template, "content", "ph_quote")
    text = ("kata " * 20)[:100]

    try:
        with pytest.raises(DeckError) as caught:
            binder.fill_quote("ph_quote", text)
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].quote" in error.path
    assert "butuh 64.8 pt" in error.message
    assert "tersedia 60.0 pt" in error.message


def test_replace_table_counts_long_url_without_spaces_as_wrapped_lines(
    tmp_path: Path,
) -> None:
    template = _template_copy(tmp_path)
    _resize_shape(template, 6, "ph_table1", height_pt=60)
    binder = _clone_with_slot(template, "table", "ph_table1")
    url = "https://example.com/" + "a" * 300

    try:
        with pytest.raises(DeckError) as caught:
            binder.replace_table("ph_table1", TableIR(columns=("URL",), rows=((url,),)))
    finally:
        binder.close()

    error = caught.value
    assert error.code == DECK_FIT
    assert "slides[0].table1" in error.path
    assert "tabel 'table1' meluap" in error.message


@pytest.mark.parametrize("size", ["s", "m", "l"])
def test_table_size_variant_selects_token_font_and_minimum_height(
    tmp_path: Path,
    size: str,
) -> None:
    template = _template_copy(tmp_path)
    output = tmp_path / f"table-{size}.pptx"
    theme = resolve_theme("indigo")
    variant = theme.table.variants[size]
    binder = _clone_with_slot(template, "table", "ph_table1")

    try:
        fit = binder.replace_table(
            "ph_table1",
            TableIR(columns=("Nama", "Nilai"), rows=(("A", "1"), ("B", "2")), size=size),
        )
        binder.save(output)
    finally:
        binder.close()

    assert fit.required_height_pt == pytest.approx(
        theme.table.header_row_height_pt + 2 * theme.table.body_row_height_pt
    )
    presentation = Presentation(str(output))
    shape = next(item for item in presentation.slides[0].shapes if item.has_table)
    for row_index, row in enumerate(shape.table.rows):
        expected = theme.table.header_size_pt if row_index == 0 else variant.size_pt
        for cell in row.cells:
            run = cell.text_frame.paragraphs[0].runs[0]
            assert run.font.size == Pt(expected)


def test_verify_output_accepts_code_then_rejects_wrong_font(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=300)
    output = tmp_path / "code.pptx"
    text = "baris satu\nbaris dua"
    _render_code(template, output, text)
    deck = _deck(BlockIR(slot="code1", kind="code", payload={"text": text}))

    verify_output(output, deck)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "code1")
    shape.text_frame.paragraphs[0].runs[0].font.size = Pt(9)
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "code 'code1' paragraf[0] ukuran font" in caught.value.message


def test_verify_output_rejects_wrong_code_family(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_code", height_pt=300)
    output = tmp_path / "code.pptx"
    text = "baris satu"
    _render_code(template, output, text)
    deck = _deck(BlockIR(slot="code1", kind="code", payload={"text": text}))
    verify_output(output, deck)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "code1")
    shape.text_frame.paragraphs[0].runs[0].font.name = "Courier New"
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "family font" in caught.value.message
    assert "Courier New" in caught.value.message


def test_verify_output_rejects_wrong_quote_italic(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=300)
    output = tmp_path / "quote.pptx"
    _render_quote(template, output, "Kutipan")
    deck = _deck(BlockIR(slot="quote1", kind="quote", payload={"text": "Kutipan"}))
    verify_output(output, deck)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "quote1")
    shape.text_frame.paragraphs[0].runs[0].font.italic = False
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "italic" in caught.value.message


def test_verify_output_rejects_wrong_quote_line_spacing(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=300)
    output = tmp_path / "quote.pptx"
    _render_quote(template, output, "Kutipan")
    deck = _deck(BlockIR(slot="quote1", kind="quote", payload={"text": "Kutipan"}))
    verify_output(output, deck)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "quote1")
    paragraph = shape.text_frame.paragraphs[0]
    spacing = paragraph._p.pPr.find(qn("a:lnSpc")).find(qn("a:spcPts"))
    spacing.set("val", "999")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "line spacing" in caught.value.message


def test_verify_output_requires_declared_quote_source(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    _rename_content_shape(template, "ph_quote", height_pt=300)
    output = tmp_path / "quote.pptx"
    _render_quote(template, output, "Kutipan", "Sumber: wawancara")
    deck = _deck(
        BlockIR(
            slot="quote1",
            kind="quote",
            payload={"text": "Kutipan", "source": "Sumber: wawancara"},
        )
    )

    verify_output(output, deck)

    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "quote1")
    source_paragraph = shape.text_frame.paragraphs[-1]._p
    source_paragraph.getparent().remove(source_paragraph)
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "source" in caught.value.message


def test_verify_output_rejects_table_font_from_wrong_variant(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    output = tmp_path / "table.pptx"
    binder = _clone_with_slot(template, "table", "ph_table1")
    try:
        binder.replace_table(
            "ph_table1",
            TableIR(columns=("Nama", "Nilai"), rows=(("A", "1"),), size="l"),
        )
        binder.save(output)
    finally:
        binder.close()
    payload = {"columns": ["Nama", "Nilai"], "rows": [["A", "1"]], "size": "l"}
    verify_output(
        output,
        _deck(BlockIR(slot="table1", kind="table", payload=payload), layout="table"),
    )

    with pytest.raises(DeckError) as caught:
        verify_output(
            output,
            _deck(
                BlockIR(
                    slot="table1",
                    kind="table",
                    payload={"columns": ["Nama", "Nilai"], "rows": [["A", "1"]]},
                ),
                layout="table",
            ),
        )

    assert caught.value.code == DECK_OUTPUT
    assert "ukuran font" in caught.value.message
    assert "13.00 pt" in caught.value.message


def test_code_quote_binder_output_is_byte_identical(tmp_path: Path) -> None:
    template = _template_copy(tmp_path)
    presentation = Presentation(str(template))
    content = presentation.slides[2]
    code_shape = next(item for item in content.shapes if item.name == "ph_points")
    code_shape.name = "ph_code"
    quote_shape = next(item for item in content.shapes if item.name == "ph_title")
    quote_shape.name = "ph_quote"
    quote_shape.height = Pt(100)
    presentation.save(str(template))

    def render(path: Path) -> bytes:
        binder = AsposeBinder()
        binder.open(template)
        binder.clone_layout("content")
        try:
            for name in binder.placeholder_names():
                if name not in {"ph_code", "ph_quote"}:
                    binder.remove_placeholder(name)
            binder.fill_code("ph_code", "satu\ndua")
            binder.rename_placeholder("ph_code", "code1")
            binder.fill_quote("ph_quote", "Kutipan", "Sumber")
            binder.rename_placeholder("ph_quote", "quote1")
            binder.save(path)
        finally:
            binder.close()
        return normalize_package(path.read_bytes(), title="Komponen", author="Tim")

    first = render(tmp_path / "first.pptx")
    second = render(tmp_path / "second.pptx")

    assert first == second
