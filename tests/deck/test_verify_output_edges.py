"""Tes edge verifikasi output PPTX deck v2."""

import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Pt

from autooffice.deck.errors import DeckError
from autooffice.deck.model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR
from autooffice.deck.verify import output
from autooffice.design.theme import resolve_theme

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _q(ns: str, name: str) -> str:
    return f"{{{ns}}}{name}"


def _chart() -> ChartIR:
    return ChartIR(
        kind="bar",
        alt="Alt chart",
        categories=("A", "B"),
        series=(SeriesIR(name="S", values=(1.0, 2.0)),),
        legend=("L1", "L2"),
    )


def _deck(blocks: tuple[BlockIR, ...] = (), *, layout: str = "content") -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck", "author": "Tim"},
        theme_name="indigo",
        slides=(SlideIR(slide_id="s01", layout=layout, order=0, blocks=blocks),),
    )


def _cell(text: str, **attributes: str) -> etree._Element:
    cell = etree.Element(_q(A_NS, "tc"))
    for key, value in attributes.items():
        cell.set(key, value)
    paragraph = etree.SubElement(cell, _q(A_NS, "p"))
    run = etree.SubElement(paragraph, _q(A_NS, "t"))
    run.text = text
    return cell


def _table(
    rows: list[list[str]],
    *,
    first_row: bool = True,
    **cell_attributes: str,
) -> etree._Element:
    table = etree.Element(_q(A_NS, "tbl"))
    properties = etree.SubElement(table, _q(A_NS, "tblPr"))
    if first_row:
        properties.set("firstRow", "1")
    for row in rows:
        row_element = etree.SubElement(table, _q(A_NS, "tr"))
        for text in row:
            row_element.append(_cell(text, **cell_attributes))
    return table


def _block(slot: str, kind: str, payload: dict[str, object]) -> BlockIR:
    return BlockIR(slot=slot, kind=kind, payload=payload)


def test_mapping_and_payload_helpers() -> None:
    with pytest.raises(DeckError, match="wajib berupa mapping"):
        output._mapping([], "x")

    assert output._payload_texts("a\nb") == {"a", "b"}
    assert output._payload_texts({"x": ["y", 1]}) == {"y"}
    assert output._payload_texts(1) == set()


def test_sample_parts_skip_blank_lines() -> None:
    assert output._sample_parts(("a\n\n b ", "c")) == ("a", "b", "c")


def test_table_structure_reports_rows_header_columns_and_header_text() -> None:
    block = _block("table1", "table", {"columns": ["A", "B"], "rows": [["1", "2"]]})
    table = _table([["wrong"]], first_row=False)

    violations = output._table_block_violations(table, block, "p")

    assert any("memuat 1 baris" in item for item in violations)
    assert any("firstRow" in item for item in violations)
    assert any("kolom" in item for item in violations)
    assert any("header[0]" in item for item in violations)


def test_table_data_and_merge_violations() -> None:
    block = _block("table1", "table", {"columns": ["A"], "rows": [["expected"]]})
    table = _table([["A"], ["actual"]], hMerge="1")

    violations = output._table_block_violations(table, block, "p")

    assert any("tidak sama dengan IR" in item for item in violations)
    assert any("merged cell" in item for item in violations)


def test_table_violations_report_missing_frame_and_count_mismatch() -> None:
    slide = SimpleNamespace(shapes=())
    deck = _deck((_block("table1", "table", {"columns": ["A"], "rows": []}),))

    violations = output._table_violations(slide, deck.slides[0], "p")

    assert any("0 tabel native" in item for item in violations)
    assert any("tidak ditemukan sebagai a:tbl" in item for item in violations)


class _Description:
    def __init__(self, value: str) -> None:
        self._value = value

    def get(self, _key: str, _default: str = "") -> str:
        return self._value


def test_picture_violations_report_count_missing_alt_and_descr() -> None:
    picture = SimpleNamespace(
        name="image1",
        shape_type=MSO_SHAPE_TYPE.PICTURE,
        _element=SimpleNamespace(nvPicPr=SimpleNamespace(cNvPr=_Description("wrong"))),
    )
    slide = SimpleNamespace(shapes=(picture,))
    blocks = (
        _block("image1", "image", {"alt": "Alt"}),
        _block("image2", "image", {"alt": "Other"}),
    )

    violations = output._picture_violations(slide, _deck(blocks).slides[0], "p")

    assert any("wajib 2" in item for item in violations)
    assert any("image2" in item for item in violations)
    assert any("descr" in item for item in violations)


def test_picture_violations_report_missing_alt() -> None:
    picture = SimpleNamespace(
        name="image1",
        shape_type=MSO_SHAPE_TYPE.PICTURE,
        _element=SimpleNamespace(nvPicPr=SimpleNamespace(cNvPr=_Description(""))),
    )
    slide = SimpleNamespace(shapes=(picture,))
    block = _block("image1", "image", {})

    violations = output._picture_violations(slide, _deck((block,)).slides[0], "p")

    assert any("tidak memiliki alt" in item for item in violations)


def test_chart_plot_violations_compare_categories_series_and_values() -> None:
    block = _block("chart1", "chart", {})
    plot = SimpleNamespace(
        categories=("X",),
        series=(SimpleNamespace(name="Other", values=(9,)),),
    )

    violations = output._chart_plot_violations(plot, block, _chart(), "p")

    assert any("kategori" in item for item in violations)
    assert any("seri[0] name" in item for item in violations)
    assert any("nilai" in item for item in violations)


def test_chart_content_violations_report_native_title_axis_and_missing_plot() -> None:
    block = _block("chart1", "chart", {})
    chart = SimpleNamespace(
        has_title=True,
        has_legend=True,
        chart_title=SimpleNamespace(text_frame=SimpleNamespace(text="wrong")),
        value_axis=SimpleNamespace(has_title=True),
        category_axis=SimpleNamespace(has_title=True),
        plots=(),
    )

    violations = output._chart_content_violations(chart, block, _chart(), "p")

    assert any("title native wajib mati" in item for item in violations)
    assert any("legend native wajib mati" in item for item in violations)
    assert any("axis title value wajib mati" in item for item in violations)
    assert any("axis title category wajib mati" in item for item in violations)
    assert any("tidak memiliki plot" in item for item in violations)


def test_unit_violations_check_text_style_and_position() -> None:
    theme = resolve_theme("indigo")
    chart_ir = ChartIR(
        kind="bar",
        alt="Alt chart",
        categories=("A", "B"),
        series=(SeriesIR(name="S", values=(1.0, 2.0)),),
        unit="kg",
    )
    block = BlockIR(slot="chart1", kind="chart", payload={}, chart=chart_ir)
    run = SimpleNamespace(
        font=SimpleNamespace(
            size=Pt(theme.typography.caption_pt),
            color=SimpleNamespace(rgb=RGBColor.from_string(theme.colors.muted.lstrip("#"))),
        )
    )
    unit_shape = SimpleNamespace(
        name="unit",
        has_text_frame=True,
        text_frame=SimpleNamespace(
            text="kg",
            paragraphs=(SimpleNamespace(runs=(run,)),),
        ),
        top=1000,
        height=100,
    )
    note = SimpleNamespace(name="note", top=2000)
    present = SimpleNamespace(shapes=(unit_shape, note))
    missing = SimpleNamespace(shapes=())
    chart_shape = SimpleNamespace(top=0, height=900)

    assert output._unit_violations(present, chart_shape, block, theme, "p") == []
    assert any(
        "kehilangan teks unit" in item
        for item in output._unit_violations(missing, chart_shape, block, theme, "p")
    )
    without_unit = BlockIR(
        slot="chart1",
        kind="chart",
        payload={},
        chart=ChartIR(
            kind="bar",
            alt="Alt chart",
            categories=("A", "B"),
            series=(SeriesIR(name="S", values=(1.0, 2.0)),),
        ),
    )
    assert any(
        "tidak memakai unit" in item
        for item in output._unit_violations(present, chart_shape, without_unit, theme, "p")
    )


def test_chart_legend_violations() -> None:
    block = _block("chart1", "chart", {})
    slide_ir = _deck((block,), layout="chart").slides[0]
    missing = SimpleNamespace(shapes=())
    assert any(
        "kehilangan legend" in item
        for item in output._chart_legend_violations(missing, slide_ir, block, _chart(), "p")
    )

    wrong = SimpleNamespace(
        shapes=(
            SimpleNamespace(
                name="legend", has_text_frame=True, text_frame=SimpleNamespace(text="wrong")
            ),
        )
    )
    assert any(
        "tidak sama" in item
        for item in output._chart_legend_violations(wrong, slide_ir, block, _chart(), "p")
    )

    unexpected = SimpleNamespace(shapes=(SimpleNamespace(name="legend"),))
    content_ir = _deck((block,)).slides[0]
    assert any(
        "layout tanpa area legend" in item
        for item in output._chart_legend_violations(unexpected, content_ir, block, _chart(), "p")
    )


def test_chart_legend_violations_accept_generated_series_names() -> None:
    block = _block("chart1", "chart", {})
    slide_ir = _deck((block,), layout="chart").slides[0]
    generated = SimpleNamespace(
        shapes=(
            SimpleNamespace(
                name="legend", has_text_frame=True, text_frame=SimpleNamespace(text="S")
            ),
        )
    )
    chart_ir = ChartIR(
        kind="bar",
        alt="Alt chart",
        categories=("A", "B"),
        series=(SeriesIR(name="S", values=(1.0, 2.0)),),
    )

    assert output._chart_legend_violations(generated, slide_ir, block, chart_ir, "p") == []


def test_chart_shape_violations_report_broken_chart() -> None:
    block = BlockIR(slot="chart1", kind="chart", payload={}, chart=_chart())
    shape = SimpleNamespace(
        _element=SimpleNamespace(nvGraphicFramePr=SimpleNamespace(cNvPr=_Description("wrong"))),
        chart=SimpleNamespace(),
    )
    slide = SimpleNamespace(shapes=())
    slide_ir = _deck((block,)).slides[0]
    context = output._ChartContext(slide_ir=slide_ir, theme=resolve_theme("indigo"))

    violations = output._chart_shape_violations(
        slide,
        context,
        shape,
        block,
        "p",
    )

    assert any("descr" in item for item in violations)
    assert any("tidak dapat dibaca" in item for item in violations)


def test_chart_violations_report_missing_ir_and_shape() -> None:
    slide = SimpleNamespace(shapes=())
    block = _block("chart1", "chart", {})

    theme = resolve_theme("indigo")
    missing_ir = output._chart_violations(slide, _deck((block,)).slides[0], theme, "p")
    assert any("tidak memiliki data IR" in item for item in missing_ir)

    with_ir = _deck((BlockIR(slot="chart1", kind="chart", payload={}, chart=_chart()),))
    missing_shape = output._chart_violations(slide, with_ir.slides[0], theme, "p")
    assert any("tidak ditemukan" in item for item in missing_shape)


def test_notes_violations() -> None:
    slide = SimpleNamespace(has_notes_slide=False)
    with_notes = _deck((_block("t", "text", {"text": "x"}),)).slides[0]
    with_notes = SlideIR(
        slide_id="s01",
        layout="content",
        order=0,
        blocks=(),
        notes="Catatan",
    )

    assert output._notes_violations(slide, with_notes, "p") == ["p tidak memiliki notes slide"]

    list_notes = SlideIR(
        slide_id="s01",
        layout="list",
        order=0,
        blocks=(),
        notes="Catatan",
    )
    assert output._notes_violations(slide, list_notes, "p") == ["p tidak memiliki notes slide"]
    matching_slide = SimpleNamespace(
        has_notes_slide=True,
        notes_slide=SimpleNamespace(notes_text_frame=SimpleNamespace(text="Catatan")),
    )
    assert output._notes_violations(matching_slide, list_notes, "p") == []

    slide_with_notes = SimpleNamespace(
        has_notes_slide=True,
        notes_slide=SimpleNamespace(notes_text_frame=SimpleNamespace(text="wrong")),
    )
    assert any(
        "notes" in item for item in output._notes_violations(slide_with_notes, with_notes, "p")
    )


def test_xml_violations_report_invalid_and_forbidden_nodes() -> None:
    invalid = SimpleNamespace(part=SimpleNamespace(blob=b"<broken"))
    assert any("XML slide tidak valid" in item for item in output._xml_violations(invalid, "p"))

    root = etree.Element(_q(P_NS, "sld"))
    etree.SubElement(root, _q(P_NS, "timing"))
    etree.SubElement(root, _q(P_NS, "transition"))
    valid = SimpleNamespace(part=SimpleNamespace(blob=etree.tostring(root)))
    violations = output._xml_violations(valid, "p")

    assert any("p:timing" in item for item in violations)
    assert any("p:transition" in item for item in violations)


def test_slide_violations_report_placeholder_and_sample_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Element:
        def iter(self, _tag: str) -> tuple[SimpleNamespace, ...]:
            return (SimpleNamespace(text="sample"),)

    slide = SimpleNamespace(
        shapes=(SimpleNamespace(name="ph_title"),),
        _element=Element(),
        part=SimpleNamespace(blob=etree.tostring(etree.Element(_q(P_NS, "sld")))),
        has_notes_slide=False,
    )
    monkeypatch.setattr(output, "_layout_sample_parts", lambda: {"content": ("sample",)})
    for name in ("_table_violations", "_picture_violations", "_chart_violations"):
        monkeypatch.setattr(output, name, lambda *_args, **_kwargs: [])

    violations = output._slide_violations(slide, _deck().slides[0], 0, resolve_theme("indigo"))

    assert any("menyisakan placeholder" in item for item in violations)
    assert any("teks contoh" in item for item in violations)


def test_chart_part_violations_on_zip(tmp_path: Path) -> None:
    path = tmp_path / "deck.pptx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
    deck = _deck((BlockIR(slot="chart1", kind="chart", payload={}, chart=_chart()),))

    violations = output._chart_part_violations(path, deck)

    assert any("part chart" in item for item in violations)
    assert any("workbook tertanam" in item for item in violations)
    assert any(
        "tidak dapat dibaca" in item
        for item in output._chart_part_violations(tmp_path / "missing.pptx", deck)
    )


def test_verify_output_rejects_bad_file_and_slide_count(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak dapat dibuka"):
        output.verify_output(tmp_path / "missing.pptx", _deck())

    source = tmp_path / "native.pptx"
    presentation = Presentation()
    presentation.slides.add_slide(presentation.slide_layouts[6])
    presentation.save(str(source))
    empty = DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck"},
        theme_name="indigo",
        slides=(),
    )
    with pytest.raises(DeckError, match="jumlah slide"):
        output.verify_output(source, empty)
