"""Tes chart native bar, line, dan donut pada pipeline deck v2."""

import io
import zipfile
from dataclasses import replace
from pathlib import Path

import openpyxl
import pytest
from lxml import etree
from pptx import Presentation
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Pt

import autooffice.deck.render.build as build_module
from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_OUTPUT, DeckError
from autooffice.deck.model.ir import ChartIR, SeriesIR
from autooffice.deck.render.build import FIXED_CORE_TIME, FIXED_ZIP_TIME, build_deck
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import resolve_theme

DCTERMS_NS = "http://purl.org/dc/terms/"

CHART_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Grafik Uji
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    kicker: KONTEKS
    title: Penjualan
    chart1:
      kind: bar
      alt: Grafik batang penjualan per bulan
      categories: [Jan, Feb, Mar, Apr]
      series:
        - name: Penjualan
          values: [10, 20, 30, 40]
      orientation: vertical
      unit: kunjungan
      legend: [Penjualan]
    note: Sumber internal
  - id: s02
    layout: chart
    kicker: KONTEKS
    title: Adopsi
    chart1:
      kind: line
      alt: Grafik garis adopsi 2025 dan 2026
      categories: [Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8]
      series:
        - name: "2025"
          values: [1, 2, 3, 4, 5, 6, 7, 8]
        - name: "2026"
          values: [8, 7, 6, 5, 4, 3, 2, 1]
      unit: persen
  - id: s03
    layout: chart
    kicker: KONTEKS
    title: Komposisi
    chart1:
      kind: donut
      alt: Diagram donat komposisi bagian
      categories: [A, B, C, D]
      series:
        - name: Porsi
          values: [10, 20, 30, 40]
"""


@pytest.fixture()
def chart_source(tmp_path: Path) -> Path:
    """Tulis deck chart inline ke tmp_path."""
    source = tmp_path / "chart.yaml"
    source.write_text(CHART_DECK, encoding="utf-8")
    return source


def _chart_shapes(slide: object) -> list[object]:
    """Kumpulkan shape chart native pada satu slide."""
    return [shape for shape in slide.shapes if shape.has_chart]  # type: ignore[attr-defined]


def _chart_shape(slide: object) -> object:
    """Ambil satu chart native dari slide."""
    charts = _chart_shapes(slide)
    assert len(charts) == 1
    return charts[0]


def _chart_block(deck: object, slide_index: int) -> object:
    """Ambil BlockIR chart pada slide tertentu."""
    slide = deck.slides[slide_index]  # type: ignore[attr-defined]
    return next(block for block in slide.blocks if block.kind == "chart")


def _deck_with_chart(deck: object, slide_index: int, chart: ChartIR) -> object:
    """Ganti ChartIR satu blok tanpa mengubah slide lain."""
    slides = list(deck.slides)  # type: ignore[attr-defined]
    slide = slides[slide_index]
    blocks = tuple(
        replace(block, chart=chart) if block.kind == "chart" else block for block in slide.blocks
    )
    slides[slide_index] = replace(slide, blocks=blocks)
    return replace(deck, slides=tuple(slides))


def _embedded_workbooks(output: Path) -> dict[str, bytes]:
    """Baca seluruh workbook tertanam dari paket PPTX."""
    with zipfile.ZipFile(output) as archive:
        names = sorted(
            name
            for name in archive.namelist()
            if name.startswith("ppt/embeddings/") and name.lower().endswith(".xlsx")
        )
        return {name: archive.read(name) for name in names}


def test_build_bar_line_donut_is_native_and_verified(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(chart_source, output)

    assert result.slide_count == 3
    assert result.warnings == ()
    deck = load_deck(chart_source)
    verify_output(output, deck)
    presentation = Presentation(str(output))
    assert len(presentation.slides) == 3
    assert all(
        not shape.name.startswith("ph_") for slide in presentation.slides for shape in slide.shapes
    )
    assert all(
        shape.shape_type != MSO_SHAPE_TYPE.PICTURE
        for slide in presentation.slides
        for shape in slide.shapes
    )

    bar = _chart_shape(presentation.slides[0])
    assert bar.name == "chart1"
    assert bar.chart.chart_type == XL_CHART_TYPE.COLUMN_CLUSTERED
    assert bar.chart.has_legend is False
    assert bar.chart.has_title is False
    assert bar.chart.value_axis.has_title is False
    assert tuple(bar.chart.plots[0].categories) == ("Jan", "Feb", "Mar", "Apr")
    assert len(bar.chart.plots[0].series) == 1
    assert bar.chart.plots[0].series[0].name == "Penjualan"
    assert tuple(bar.chart.plots[0].series[0].values) == (10.0, 20.0, 30.0, 40.0)
    assert bar._element.nvGraphicFramePr.cNvPr.get("descr") == ("Grafik batang penjualan per bulan")
    legend = next(shape for shape in presentation.slides[0].shapes if shape.name == "legend")
    assert legend.text_frame.text == "Penjualan"
    unit = next(shape for shape in presentation.slides[0].shapes if shape.name == "unit")
    assert unit.text_frame.text == "kunjungan"

    line = _chart_shape(presentation.slides[1])
    assert line.chart.chart_type == XL_CHART_TYPE.LINE_MARKERS
    assert line.chart.has_legend is False
    assert line.chart.has_title is False
    assert line.chart.value_axis.has_title is False
    line_legend = next(shape for shape in presentation.slides[1].shapes if shape.name == "legend")
    assert line_legend.text_frame.text == "2025\n2026"
    assert tuple(line.chart.plots[0].categories) == (
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "Q5",
        "Q6",
        "Q7",
        "Q8",
    )
    assert len(line.chart.plots[0].series) == 2
    assert line.chart.plots[0].series[0].name == "2025"
    assert line.chart.plots[0].series[1].name == "2026"
    assert tuple(line.chart.plots[0].series[0].values) == (
        1.0,
        2.0,
        3.0,
        4.0,
        5.0,
        6.0,
        7.0,
        8.0,
    )

    donut = _chart_shape(presentation.slides[2])
    assert donut.chart.chart_type == XL_CHART_TYPE.DOUGHNUT
    assert donut.chart.has_legend is False
    assert donut.chart.has_title is False
    donut_legend = next(shape for shape in presentation.slides[2].shapes if shape.name == "legend")
    assert donut_legend.text_frame.text == "A\nB\nC\nD"
    assert tuple(donut.chart.plots[0].categories) == ("A", "B", "C", "D")
    assert len(donut.chart.plots[0].series) == 1
    assert tuple(donut.chart.plots[0].series[0].values) == (10.0, 20.0, 30.0, 40.0)


def test_horizontal_bar_uses_bar_clustered(tmp_path: Path) -> None:
    source = tmp_path / "horizontal.yaml"
    source.write_text(
        CHART_DECK.replace("orientation: vertical", "orientation: horizontal"),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "horizontal.pptx"

    build_deck(source, output)

    chart = _chart_shape(Presentation(str(output)).slides[0])
    assert chart.chart.chart_type == XL_CHART_TYPE.BAR_CLUSTERED
    assert chart.chart.has_title is False
    assert chart.chart.has_legend is False
    assert chart.chart.value_axis.has_title is False
    unit = next(
        shape for shape in Presentation(str(output)).slides[0].shapes if shape.name == "unit"
    )
    assert unit.text_frame.text == "kunjungan"


def test_unit_text_is_optional_below_plot_at_caption_size(tmp_path: Path) -> None:
    """Unit berada di bawah plot dan tetap di dalam area konten."""
    source = tmp_path / "unit.yaml"
    source.write_text(CHART_DECK, encoding="utf-8")
    output = tmp_path / "out" / "unit.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    unit = next(shape for shape in presentation.slides[0].shapes if shape.name == "unit")
    chart = _chart_shape(presentation.slides[0])
    run = unit.text_frame.paragraphs[0].runs[0]
    theme = resolve_theme("indigo")

    assert run.font.size.pt == theme.typography.caption_pt
    assert str(run.font.color.rgb) == theme.colors.muted.lstrip("#").upper()
    assert unit.top >= chart.top + chart.height
    assert unit.top + unit.height <= round(6.86 * 914400)

    without_unit = tmp_path / "without-unit.yaml"
    without_unit.write_text(
        CHART_DECK.replace("      unit: kunjungan\n", "").replace("      unit: persen\n", ""),
        encoding="utf-8",
    )
    without_output = tmp_path / "out" / "without-unit.pptx"
    build_deck(without_unit, without_output)
    no_unit = Presentation(str(without_output))
    assert all(shape.name != "unit" for slide in no_unit.slides for shape in slide.shapes)


def test_chart_shapes_do_not_overlap_unit_or_legend(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)

    slide = Presentation(str(output)).slides[0]
    chart = next(shape for shape in slide.shapes if shape.has_chart)
    legend = next(shape for shape in slide.shapes if shape.name == "legend")
    unit = next(shape for shape in slide.shapes if shape.name == "unit")

    assert chart.left + chart.width <= legend.left
    assert chart.top + chart.height <= unit.top
    assert legend.top + legend.height <= round(6.86 * 914400)
    assert unit.top + unit.height <= round(6.86 * 914400)


@pytest.mark.parametrize("mutation", ["font", "position"])
def test_verify_rejects_unit_style_or_position(
    chart_source: Path,
    tmp_path: Path,
    mutation: str,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)
    deck = load_deck(chart_source)
    presentation = Presentation(str(output))
    slide = presentation.slides[0]
    unit = next(shape for shape in slide.shapes if shape.name == "unit")
    chart = next(shape for shape in slide.shapes if shape.has_chart)
    if mutation == "font":
        unit.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    else:
        unit.top = chart.top
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "unit" in caught.value.message


def test_chart_split_has_unit_without_legend(tmp_path: Path) -> None:
    source = tmp_path / "split.yaml"
    source.write_text(
        """schema: autooffice.deck/v2
meta:
  title: Split
  author: Tim
theme:
  name: indigo
slides:
  - id: s01
    layout: chart-split
    kicker: KONTEKS
    title: Split
    chart1:
      kind: bar
      alt: Grafik split
      categories: [A, B]
      series:
        - name: S
          values: [1, 2]
      unit: poin
    text1: Teks pendamping.
""",
        encoding="utf-8",
    )
    output = tmp_path / "out" / "split.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    names = {shape.name for shape in presentation.slides[0].shapes}
    assert "unit" in names
    assert "legend" not in names
    chart = _chart_shape(presentation.slides[0])
    assert chart.chart.has_legend is False
    assert chart.chart.has_title is False


def test_embedded_workbook_contains_chart_data(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)

    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        chart_parts = [
            name for name in names if name.startswith("ppt/charts/chart") and name.endswith(".xml")
        ]
    assert len(chart_parts) == 3
    workbooks = _embedded_workbooks(output)
    assert len(workbooks) == 3
    rows = []
    for data in workbooks.values():
        workbook = openpyxl.load_workbook(filename=io.BytesIO(data), data_only=True)
        rows.append([tuple(row) for row in workbook.active.iter_rows(values_only=True)])
    assert rows[0][0] == (None, "Penjualan")
    assert rows[0][1] == ("Jan", 10)
    assert rows[0][4] == ("Apr", 40)
    assert rows[1][0] == (None, "2025", "2026")
    assert rows[1][8] == ("Q8", 8, 1)
    assert rows[2][0] == (None, "Porsi")
    assert rows[2][4] == ("D", 40)


def test_verify_rejects_mismatched_chart_alt(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)
    deck = load_deck(chart_source)
    presentation = Presentation(str(output))
    chart = _chart_shape(presentation.slides[0])
    chart._element.nvGraphicFramePr.cNvPr.set("descr", "Alt lain")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "Alt lain" in caught.value.message
    assert "Grafik batang penjualan per bulan" in caught.value.message


def test_verify_rejects_wrong_series_count(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)
    deck = load_deck(chart_source)
    block = _chart_block(deck, 0)
    assert block.chart is not None
    extra = SeriesIR(name="Ekstra", values=(0.0, 0.0, 0.0, 0.0))
    wrong = replace(block.chart, series=(*block.chart.series, extra))

    with pytest.raises(DeckError) as caught:
        verify_output(output, _deck_with_chart(deck, 0, wrong))

    assert caught.value.code == DECK_OUTPUT
    assert "seri" in caught.value.message


def test_verify_rejects_wrong_category_count(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(chart_source, output)
    deck = load_deck(chart_source)
    block = _chart_block(deck, 0)
    assert block.chart is not None
    series = tuple(SeriesIR(name=item.name, values=item.values[:3]) for item in block.chart.series)
    wrong = replace(block.chart, categories=block.chart.categories[:3], series=series)

    with pytest.raises(DeckError) as caught:
        verify_output(output, _deck_with_chart(deck, 0, wrong))

    assert caught.value.code == DECK_OUTPUT
    assert "kategori" in caught.value.message


def _retimestamp_workbook(data: bytes, date_time: tuple[int, int, int, int, int, int]) -> bytes:
    """Tulis ulang ZIP workbook dengan timestamp entry tertentu."""
    with zipfile.ZipFile(io.BytesIO(data)) as source:
        entries = [
            (info.filename, source.read(info.filename))
            for info in source.infolist()
            if not info.is_dir()
        ]
    stream = io.BytesIO()
    with zipfile.ZipFile(
        stream,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for name, payload in entries:
            info = zipfile.ZipInfo(name, date_time=date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload)
    return stream.getvalue()


def test_normalize_workbook_pins_timestamps_and_preserves_data() -> None:
    workbook = openpyxl.Workbook()
    workbook.active["A1"] = "nilai"
    raw = io.BytesIO()
    workbook.save(raw)

    first = _retimestamp_workbook(raw.getvalue(), (2026, 11, 25, 8, 34, 2))
    second = _retimestamp_workbook(raw.getvalue(), (2026, 11, 25, 8, 34, 4))
    normalized_first = build_module._normalize_workbook(first)
    normalized_second = build_module._normalize_workbook(second)

    assert normalized_first == normalized_second
    with zipfile.ZipFile(io.BytesIO(normalized_first)) as archive:
        assert archive.testzip() is None
        assert all(info.date_time == FIXED_ZIP_TIME for info in archive.infolist())
        core = etree.fromstring(archive.read("docProps/core.xml"))
    assert core.findtext(f"{{{DCTERMS_NS}}}created") == FIXED_CORE_TIME
    assert core.findtext(f"{{{DCTERMS_NS}}}modified") == FIXED_CORE_TIME

    loaded = openpyxl.load_workbook(filename=io.BytesIO(normalized_first), data_only=True)
    assert loaded.active["A1"].value == "nilai"


def test_chart_build_is_byte_identical(
    chart_source: Path,
    tmp_path: Path,
) -> None:
    results = [
        build_deck(chart_source, tmp_path / f"build{index:02d}" / "deck.pptx")
        for index in range(10)
    ]

    first_bytes = results[0].output.read_bytes()
    assert all(result.output.read_bytes() == first_bytes for result in results[1:])
    assert all(result.output_sha256 == results[0].output_sha256 for result in results)
