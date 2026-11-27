"""Tes build pipeline deck v2: teks, tabel native, dan diagram."""

import base64
import hashlib
import io
import json
import zipfile
from copy import deepcopy
from pathlib import Path

import pytest
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

import autooffice.deck.render.build as build_module
from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FIT, DECK_OUTPUT, DECK_TOOL, DeckError
from autooffice.deck.render.binder import _contain_rect, _Rect
from autooffice.deck.render.build import build_deck
from autooffice.deck.template.contract import check_template
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import resolve_theme

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

DECK_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Laporan Uji
  author: Penulis Uji
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Judul Uji
    author: Penulis Uji
  - id: s02
    layout: content
    title: Isi
    lead: Ringkasan
    points:
      - Satu
      - Dua
      - Tiga
    note: Sumber internal
  - id: s03
    layout: table
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
        - [B, "2"]
  - id: s04
    layout: diagram
    title: Diagram
    diagram1:
      source: diagram.puml
      alt: Diagram alur proses
"""

KPI_YAML = """\
schema: autooffice.deck/v2
meta:
  title: KPI
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: kpi
    title: KPI
    kpi1:
      value: "92%"
      label: Kepuasan
      status: success
    kpi2:
      value: "12"
      label: Mitra
"""


NOTES_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Notes
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: content
    title: Isi
    points:
      - Satu
    notes: |-
      Baris pertama
      Baris kedua

      Baris keempat
  - id: s02
    layout: content
    title: Tanpa Notes
    points:
      - Dua
"""


COMBINED_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Gabungan
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    title: Penjualan
    chart1:
      kind: bar
      title: Penjualan per bulan
      alt: Grafik batang penjualan
      categories: [Jan, Feb]
      series:
        - name: Penjualan
          values: [10, 20]
  - id: s02
    layout: content
    title: Rumus
    lead: "Nilai $x+1$ benar"
    points:
      - Satu
  - id: s03
    layout: diagram
    title: Diagram
    diagram1:
      source: diagram.puml
      alt: Diagram alur proses
"""


# Isi persis s14 metpen: 6 kolom x 10 baris pada rect tabel 259,3 pt.
_METPEN_TABLE_COLUMNS = ["Kegiatan", "Bulan 1", "Bulan 2", "Bulan 3", "Bulan 4", "Bulan 5"]
_METPEN_TABLE_ROWS = [
    ["Finalisasi proposal dan pembaruan SLR", "X", "-", "-", "-", "-"],
    ["Audit data dan konstruksi event", "X", "-", "-", "-", "-"],
    ["Baseline survival models", "-", "X", "-", "-", "-"],
    ["ML/DL survival dan UQ", "-", "X", "-", "-", "-"],
    ["Modul keputusan biaya-risiko", "-", "-", "X", "-", "-"],
    ["Implementasi DSS", "-", "-", "X", "-", "-"],
    ["Evaluasi model, keputusan, pengguna", "-", "-", "-", "X", "-"],
    ["Penulisan tesis dan artikel", "-", "-", "-", "-", "X"],
    ["Seminar dan ujian", "-", "-", "-", "-", "X"],
]


def _table_deck(
    columns: list[str],
    rows: list[list[str]],
    *,
    emphasis_column: int | None = None,
    size: str | None = None,
) -> str:
    """Susun deck YAML satu slide tabel dari daftar kolom dan baris."""
    table: dict[str, object] = {"columns": columns, "rows": rows}
    if emphasis_column is not None:
        table["emphasis_column"] = emphasis_column
    if size is not None:
        table["size"] = size
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Tabel Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        "  - id: s01\n"
        "    layout: table\n"
        "    title: Tabel\n"
        "    table1: " + json.dumps(table, ensure_ascii=False) + "\n"
    )


def _prose_deck(body: dict[str, object]) -> str:
    """Susun deck YAML satu slide prose dengan payload body yang diberikan."""
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Prosa Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        "  - id: s01\n"
        "    layout: prose\n"
        "    title: Prosa Uji\n"
        "    body: " + json.dumps(body, ensure_ascii=False) + "\n"
    )


def _png_bytes(width: int, height: int) -> bytes:
    """Buat PNG berukuran tetap untuk menguji geometri contain."""
    stream = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(stream, format="PNG")
    return stream.getvalue()


class _FakeRenderer:
    """Renderer diagram palsu untuk build tanpa Java."""

    def __init__(self, png: bytes = PNG_1X1) -> None:
        self.calls = 0
        self._png = png

    def render(self, source: Path) -> bytes:
        """Kembalikan PNG valid dan catat pemanggilan."""
        assert source.suffix == ".puml"
        self.calls += 1
        return self._png


class _FakeMathConverter:
    """Konverter OMML palsu untuk build tanpa Pandoc."""

    def __init__(self) -> None:
        self.calls = 0

    def convert(self, latex: str, kind: str, *, path: str) -> etree._Element:
        """Kembalikan elemen a14:m inline minimal untuk satu ekspresi."""
        del path
        assert kind == "inline"
        self.calls += 1
        return etree.fromstring(
            f'<a14:m xmlns:a14="{A14_NS}" xmlns:m="{M_NS}">'
            f"<m:oMath><m:r><m:t>{latex}</m:t></m:r></m:oMath></a14:m>"
        )


@pytest.fixture()
def deck_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Fixture deck kecil dengan renderer diagram palsu."""
    root = tmp_path / "deck"
    root.mkdir()
    (root / "diagram.puml").write_text("@startuml\nA -> B\n@enduml\n", encoding="utf-8")
    (root / "deck.yaml").write_text(DECK_YAML, encoding="utf-8")
    monkeypatch.setattr(build_module, "_create_renderer", lambda cache_dir: _FakeRenderer())
    return root


def _shape(slide: object, name: str) -> object:
    """Cari shape berdasarkan nama."""
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _shape_text(slide: object, name: str) -> str:
    """Teks satu shape berdasarkan nama."""
    return _shape(slide, name).text_frame.text  # type: ignore[attr-defined]


def _manifest(path: Path) -> dict[str, object]:
    """Baca manifest JSON."""
    return json.loads(path.read_text(encoding="utf-8"))


def test_build_produces_verified_pptx(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(deck_root / "deck.yaml", output)

    assert result.output == output
    assert result.slide_count == 4
    assert result.warnings == ()
    assert result.manifest == output.parent / "build.json"
    assert result.output_sha256 == hashlib.sha256(output.read_bytes()).hexdigest()
    verify_output(output, load_deck(deck_root / "deck.yaml"))

    presentation = Presentation(str(output))
    assert len(presentation.slides) == 4
    assert _shape_text(presentation.slides[0], "title") == "Judul Uji"
    assert _shape_text(presentation.slides[1], "title") == "Isi"
    assert _shape_text(presentation.slides[1], "points") == "Satu\nDua\nTiga"
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    assert len(table_shape.table.rows) == 3
    assert [table_shape.table.cell(0, index).text for index in range(2)] == ["Nama", "Nilai"]
    assert table_shape.table.cell(1, 0).text == "A"
    assert table_shape.table.cell(2, 1).text == "2"
    pictures = [
        shape
        for shape in presentation.slides[3].shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]
    assert len(pictures) == 1
    assert pictures[0]._element.nvPicPr.cNvPr.get("descr") == "Diagram alur proses"
    assert all(
        not shape.name.startswith("ph_") for slide in presentation.slides for shape in slide.shapes
    )


@pytest.mark.parametrize(
    ("columns", "rows"),
    [
        (["Nama", "Nilai"], [["A", "1"], ["B", "2"]]),
        (
            ["Kegiatan", "Bulan 1", "Bulan 2", "Bulan 3", "Bulan 4", "Bulan 5"],
            [
                ["Finalisasi proposal", "X", "-", "-", "-", "-"],
                ["Audit data", "X", "-", "-", "-", "-"],
            ],
        ),
    ],
    ids=("dua-kolom", "enam-kolom"),
)
def test_table_renders_exact_header_and_row_count(
    tmp_path: Path,
    columns: list[str],
    rows: list[list[str]],
) -> None:
    source = tmp_path / "table.yaml"
    source.write_text(_table_deck(columns, rows), encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[0].shapes if shape.has_table)
    table = table_shape.table
    assert len(table.rows) == 1 + len(rows)
    assert [table.cell(0, index).text for index in range(len(columns))] == columns
    for row_index, row in enumerate(rows, start=1):
        assert [table.cell(row_index, index).text for index in range(len(columns))] == row
    table_properties = table_shape._element.find(".//" + qn("a:tblPr"))
    assert table_properties is not None
    assert table_properties.get("firstRow") == "1"


def test_table_header_and_zebra_styles_come_from_theme(tmp_path: Path) -> None:
    source = tmp_path / "table.yaml"
    source.write_text(
        _table_deck(
            ["Model", "Peran"],
            [["Cox", "Baseline"], ["RSF", "Pohon"]],
            emphasis_column=2,
        ),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"
    theme = resolve_theme("indigo")

    build_deck(source, output)

    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[0].shapes if shape.has_table)
    table = table_shape.table
    header_run = table.cell(0, 1).text_frame.paragraphs[0].runs[0]
    emphasized_run = table.cell(1, 1).text_frame.paragraphs[0].runs[0]
    assert str(table.cell(0, 1).fill.fore_color.rgb) == theme.colors.accent.lstrip("#").upper()
    assert header_run.font.bold is True
    assert str(header_run.font.color.rgb) == theme.colors.accent_ink.lstrip("#").upper()
    assert str(table.cell(1, 0).fill.fore_color.rgb) == theme.colors.surface.lstrip("#").upper()
    assert str(table.cell(2, 0).fill.fore_color.rgb) == theme.colors.surface_alt.lstrip("#").upper()
    assert str(table.cell(1, 1).fill.fore_color.rgb) == theme.colors.accent_soft.lstrip("#").upper()
    assert emphasized_run.font.bold is True
    assert str(emphasized_run.font.color.rgb) == theme.colors.accent_deep.lstrip("#").upper()


def test_table_borders_are_visible_on_header_and_data_cells(tmp_path: Path) -> None:
    source = tmp_path / "table.yaml"
    source.write_text(
        _table_deck(["Nama", "Nilai"], [["A", "1"], ["B", "2"]]),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"
    theme = resolve_theme("indigo")

    build_deck(source, output)

    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[0].shapes if shape.has_table)
    table = table_shape.table
    table_properties = table_shape._element.find(".//" + qn("a:tblPr"))
    assert table_properties is not None
    style_id = table_properties.find(qn("a:tableStyleId"))
    assert style_id is not None
    assert style_id.text == "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    border_color = theme.colors.border.lstrip("#").upper()
    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            cell_properties = cell._tc.find(qn("a:tcPr"))
            assert cell_properties is not None
            for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                line = cell_properties.find(qn(tag))
                assert line is not None, (row_index, column_index, tag)
                assert int(line.get("w", "0")) > 0, (row_index, column_index, tag)
                fill = line.find(qn("a:solidFill"))
                assert fill is not None, (row_index, column_index, tag)
                color = fill.find(qn("a:srgbClr"))
                assert color is not None, (row_index, column_index, tag)
                assert color.get("val") == border_color, (row_index, column_index, tag)


def test_contain_rect_fits_landscape_and_centers_vertically() -> None:
    left, top, width, height = _contain_rect(_Rect(0.0, 0.0, 800.0, 800.0), 400, 200)

    assert (left, top) == pytest.approx((0.0, 200.0))
    assert (width, height) == pytest.approx((800.0, 400.0))
    assert abs(width - height * (400 / 200)) <= 1.0


def test_contain_rect_fits_portrait_and_centers_horizontally() -> None:
    left, top, width, height = _contain_rect(_Rect(0.0, 0.0, 800.0, 800.0), 200, 400)

    assert (left, top) == pytest.approx((200.0, 0.0))
    assert (width, height) == pytest.approx((400.0, 800.0))
    assert abs(height - width * (400 / 200)) <= 1.0


@pytest.mark.parametrize("image_size", [(400, 200), (200, 400)], ids=("landscape", "portrait"))
def test_diagram_picture_is_contained_with_source_aspect_ratio(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    image_size: tuple[int, int],
) -> None:
    root = tmp_path / "deck"
    root.mkdir()
    (root / "diagram.puml").write_text("@startuml\nA -> B\n@enduml\n", encoding="utf-8")
    (root / "deck.yaml").write_text(DECK_YAML, encoding="utf-8")
    renderer = _FakeRenderer(_png_bytes(*image_size))
    monkeypatch.setattr(build_module, "_create_renderer", lambda cache_dir: renderer)
    output = tmp_path / "out" / "deck.pptx"

    build_deck(root / "deck.yaml", output)

    presentation = Presentation(str(output))
    picture = next(
        shape
        for slide in presentation.slides
        for shape in slide.shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    )
    template = Presentation(
        str(
            Path(__file__).resolve().parents[2]
            / "src"
            / "autooffice"
            / "deck"
            / "data"
            / "templates"
            / "template-indigo.pptx"
        )
    )
    placeholder = next(
        shape for slide in template.slides for shape in slide.shapes if shape.name == "ph_diagram1"
    )
    image_ratio = image_size[0] / image_size[1]
    if image_ratio >= placeholder.width / placeholder.height:
        expected_width = placeholder.width
        expected_height = round(placeholder.width * image_size[1] / image_size[0])
    else:
        expected_height = placeholder.height
        expected_width = round(placeholder.height * image_size[0] / image_size[1])
    expected_left = placeholder.left + (placeholder.width - expected_width) // 2
    expected_top = placeholder.top + (placeholder.height - expected_height) // 2

    assert picture.width <= placeholder.width
    assert picture.height <= placeholder.height
    assert abs(picture.width - expected_width) <= 1
    assert abs(picture.height - expected_height) <= 1
    assert abs(picture.left - expected_left) <= 1
    assert abs(picture.top - expected_top) <= 1
    assert abs(picture.width - picture.height * image_ratio) <= 1
    assert abs((picture.top - placeholder.top) - (placeholder.height - picture.height) / 2) <= 1
    assert abs((picture.left - placeholder.left) - (placeholder.width - picture.width) / 2) <= 1


def test_absent_optional_slots_are_removed(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"

    build_deck(deck_root / "deck.yaml", output)

    presentation = Presentation(str(output))
    cover = presentation.slides[0]
    names = {shape.name for shape in cover.shapes}
    assert names == {"title", "author"}
    assert not any("subtitle" in name or "summary" in name for name in names)
    texts = {shape.text_frame.text for shape in cover.shapes if shape.has_text_frame}
    assert "Subjudul yang menjelaskan isi deck" not in texts
    assert "LAPORAN KINERJA 2026" not in texts
    assert "Peran atau unit" not in texts
    assert "18%" not in texts
    assert "Pertumbuhan" not in texts
    template_cover_shapes = check_template("indigo").shape_counts[0]
    assert len(cover.shapes) == 2
    assert len(cover.shapes) < template_cover_shapes


def test_build_is_byte_identical(deck_root: Path, tmp_path: Path) -> None:
    first = build_deck(deck_root / "deck.yaml", tmp_path / "first" / "deck.pptx")
    second = build_deck(deck_root / "deck.yaml", tmp_path / "second" / "deck.pptx")

    assert first.output.read_bytes() == second.output.read_bytes()
    first_manifest = _manifest(first.manifest)
    second_manifest = _manifest(second.manifest)
    first_manifest.pop("duration_ms")
    second_manifest.pop("duration_ms")
    assert first_manifest == second_manifest
    assert first_manifest["output_sha256"] == first.output_sha256


def test_math_chart_diagram_build_is_byte_identical(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "deck"
    root.mkdir()
    (root / "diagram.puml").write_text("@startuml\nA -> B\n@enduml\n", encoding="utf-8")
    (root / "deck.yaml").write_text(COMBINED_YAML, encoding="utf-8")
    renderer = _FakeRenderer()
    converter = _FakeMathConverter()
    monkeypatch.setattr(build_module, "_create_renderer", lambda cache_dir: renderer)
    monkeypatch.setattr(build_module, "_create_math_converter", lambda cache_dir: converter)

    first = build_deck(root / "deck.yaml", tmp_path / "first" / "deck.pptx")
    second = build_deck(root / "deck.yaml", tmp_path / "second" / "deck.pptx")

    assert first.output.read_bytes() == second.output.read_bytes()
    assert first.output_sha256 == second.output_sha256
    assert renderer.calls == 2
    assert converter.calls == 2

    presentation = Presentation(str(first.output))
    assert len(presentation.slides) == 3
    assert any(shape.has_chart for shape in presentation.slides[0].shapes)
    assert any(
        shape.shape_type == MSO_SHAPE_TYPE.PICTURE for shape in presentation.slides[2].shapes
    )
    with zipfile.ZipFile(first.output) as archive:
        slide_parts = [
            name
            for name in archive.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        ]
        math_found = any(
            etree.fromstring(archive.read(name)).findall(f".//{{{A14_NS}}}m")
            for name in slide_parts
        )
    assert math_found


def test_build_without_plantuml_environment_fails_loud(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "deck"
    root.mkdir()
    (root / "diagram.puml").write_text("@startuml\nA -> B\n@enduml\n", encoding="utf-8")
    (root / "deck.yaml").write_text(DECK_YAML, encoding="utf-8")
    monkeypatch.delenv("AUTOOFFICE_PLANTUML", raising=False)
    monkeypatch.delenv("AUTOOFFICE_JAVA", raising=False)

    with pytest.raises(DeckError) as caught:
        build_deck(root / "deck.yaml", tmp_path / "out" / "deck.pptx")

    assert caught.value.code == DECK_TOOL
    assert "AUTOOFFICE_PLANTUML" in caught.value.message
    assert "AUTOOFFICE_JAVA" in caught.value.message


def test_failed_build_keeps_existing_output(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    output.parent.mkdir()
    output.write_bytes(b"output lama")

    with pytest.raises(DeckError, match="DECK-TEMPLATE"):
        build_deck(deck_root / "deck.yaml", output, theme="tidak-ada")

    assert output.read_bytes() == b"output lama"


def test_build_fills_metric_value_and_label(tmp_path: Path) -> None:
    source = tmp_path / "kpi.yaml"
    source.write_text(KPI_YAML, encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    assert len(presentation.slides) == 1
    assert _shape_text(presentation.slides[0], "kpi1_value") == "92%"
    assert _shape_text(presentation.slides[0], "kpi1_label") == "Kepuasan"
    assert _shape_text(presentation.slides[0], "kpi2_value") == "12"


def test_build_renders_notes_exactly(tmp_path: Path) -> None:
    source = tmp_path / "notes.yaml"
    source.write_text(NOTES_YAML, encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"
    expected = "Baris pertama\nBaris kedua\n\nBaris keempat"

    result = build_deck(source, output)

    assert result.warnings == ()
    presentation = Presentation(str(output))
    assert presentation.slides[0].notes_slide.notes_text_frame.text == expected
    assert presentation.slides[1].has_notes_slide is False


def test_build_prose_code_body_passes_verifier(tmp_path: Path) -> None:
    source = tmp_path / "code.yaml"
    source.write_text(
        _prose_deck({"kind": "code", "text": "print('halo')\nbaris kedua"}),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(source, output)

    assert result.warnings == ()
    verify_output(output, load_deck(source))
    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "body")
    assert [paragraph.text for paragraph in shape.text_frame.paragraphs] == [
        "print('halo')",
        "baris kedua",
    ]


def test_build_prose_quote_body_with_source_passes_verifier(tmp_path: Path) -> None:
    source = tmp_path / "quote.yaml"
    source.write_text(
        _prose_deck(
            {
                "kind": "quote",
                "text": "Kutipan uji",
                "source": "Wawancara",
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(source, output)

    assert result.warnings == ()
    verify_output(output, load_deck(source))
    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "body")
    assert [paragraph.text for paragraph in shape.text_frame.paragraphs] == [
        "Kutipan uji",
        "Wawancara",
    ]


def test_build_prose_code_overflow_raises_deck_fit_without_output(tmp_path: Path) -> None:
    source = tmp_path / "code.yaml"
    source.write_text(
        _prose_deck({"kind": "code", "text": "\n".join(["baris"] * 17)}),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    error = caught.value
    assert error.code == DECK_FIT
    assert error.path == "slides[0].body"
    assert "butuh 275.4 pt" in error.message
    assert "tersedia 263.4 pt" in error.message
    assert not output.exists()


def test_table_overflow_raises_deck_fit_without_warning_or_output(tmp_path: Path) -> None:
    columns = [f"Kolom {index}" for index in range(1, 13)]
    rows = [
        [
            f"Baris {row} kolom {column} memuat teks panjang yang wajib dibungkus"
            for column in range(1, 13)
        ]
        for row in range(1, 31)
    ]
    source = tmp_path / "table.yaml"
    source.write_text(_table_deck(columns, rows), encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    error = caught.value
    assert error.code == DECK_FIT
    assert error.path == "slides[0].table1"
    assert "tabel 'table1' meluap" in error.message
    assert "butuh 5119.2 pt" in error.message
    assert "tersedia 259.3 pt" in error.message
    assert not output.exists()


def test_table_explicit_size_overflow_raises_deck_fit(tmp_path: Path) -> None:
    columns = [f"Kolom {index}" for index in range(1, 13)]
    rows = [
        [
            f"Baris {row} kolom {column} memuat teks panjang yang wajib dibungkus"
            for column in range(1, 13)
        ]
        for row in range(1, 31)
    ]
    source = tmp_path / "table.yaml"
    source.write_text(_table_deck(columns, rows, size="m"), encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    error = caught.value
    assert error.code == DECK_FIT
    assert error.path == "slides[0].table1"
    assert "tabel 'table1' meluap" in error.message
    assert "butuh 5119.2 pt" in error.message
    assert "tersedia 259.3 pt" in error.message
    assert not output.exists()


def test_normal_table_has_no_overflow_warning(tmp_path: Path) -> None:
    source = tmp_path / "table.yaml"
    source.write_text(
        _table_deck(["Nama", "Nilai"], [["A", "1"], ["B", "2"]]),
        encoding="utf-8",
    )

    result = build_deck(source, tmp_path / "out" / "deck.pptx")

    assert result.warnings == ()


def test_metpen_table_6x10_uses_15pt_without_overflow(tmp_path: Path) -> None:
    source = tmp_path / "table.yaml"
    source.write_text(
        _table_deck(_METPEN_TABLE_COLUMNS, _METPEN_TABLE_ROWS),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(source, output)

    assert result.warnings == ()
    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[0].shapes if shape.has_table)
    table = table_shape.table
    assert len(table.rows) == 10
    assert len(table.columns) == 6
    header_run = table.cell(0, 1).text_frame.paragraphs[0].runs[0]
    data_run = table.cell(9, 1).text_frame.paragraphs[0].runs[0]
    assert header_run.font.size is not None
    assert data_run.font.size is not None
    assert header_run.font.size.pt == 15.0
    assert data_run.font.size.pt == 15.0
    assert header_run.font.bold is True


def test_keep_preserves_intermediate_artifacts(deck_root: Path, tmp_path: Path) -> None:
    result = build_deck(deck_root / "deck.yaml", tmp_path / "out" / "deck.pptx", keep=True)

    assert result.work_dir is not None
    assert result.work_dir.is_dir()
    assert list(result.work_dir.glob("*.draft.pptx"))


def test_verify_output_rejects_leftover_template_sample(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    shape = presentation.slides[0].shapes.add_textbox(0, 0, 100, 100)
    shape.name = "ph_asing"
    shape.text_frame.text = "Subjudul yang menjelaskan isi deck"
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "ph_asing" in caught.value.message
    assert "Subjudul yang menjelaskan isi deck" in caught.value.message


def test_verify_output_rejects_sample_text_under_any_shape_name(
    deck_root: Path, tmp_path: Path
) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    shape = presentation.slides[0].shapes.add_textbox(0, 0, 100, 100)
    shape.name = "catatan_hias"
    shape.text_frame.text = "Subjudul yang menjelaskan isi deck"
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "Subjudul yang menjelaskan isi deck" in caught.value.message


def test_verify_output_rejects_merged_table_cell(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    table_shape.table.cell(0, 0)._tc.set("gridSpan", "2")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "merged cell" in caught.value.message


def test_verify_output_rejects_wrong_table_row_count(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    table = table_shape._element.find(".//" + qn("a:tbl"))
    assert table is not None
    table.append(deepcopy(table.findall(qn("a:tr"))[-1]))
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "baris" in caught.value.message
    assert "wajib 3" in caught.value.message


def test_verify_output_rejects_table_without_header(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    table = table_shape._element.find(".//" + qn("a:tbl"))
    assert table is not None
    rows = table.findall(qn("a:tr"))
    assert len(rows) == 3
    table.remove(rows[0])
    table.append(deepcopy(rows[-1]))
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "header" in caught.value.message


def test_verify_output_rejects_missing_first_row_flag(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    table_properties = table_shape._element.find(".//" + qn("a:tblPr"))
    assert table_properties is not None
    table_properties.set("firstRow", "0")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "firstRow" in caught.value.message


def test_verify_output_requires_exact_picture_alt(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    picture = next(
        shape
        for shape in presentation.slides[3].shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    )
    picture._element.nvPicPr.cNvPr.set("descr", "Diagram lain")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "Diagram alur proses" in caught.value.message
    assert "Diagram lain" in caught.value.message
