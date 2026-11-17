"""Tes unit stage ``captions`` dengan fixture DOCX."""

import importlib.util
import shutil
import zipfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from ruamel.yaml import YAML

from autooffice.docx import paths
from autooffice.docx.config import load_format
from autooffice.docx.package.captions import (
    CaptionError,
    CaptionKind,
    CaptionSpec,
    CaptionSpecs,
    caption_prefix_re,
    caption_specs_from_format,
    caption_style,
    ensure_caption,
    find_caption,
    front_matter_elements,
    historical_caption_prefix_re,
    image_alt_text,
    iter_captions,
    iter_image_paragraphs,
    renumber_captions,
    set_caption,
)
from autooffice.docx.package.package import DOCUMENT_PART, DocumentPackage
from autooffice.docx.package.tables import table_style_from_format
from autooffice.docx.package.xml import sha256_c14n
from autooffice.docx.pipeline import ArtifactStore
from autooffice.docx.stages.captions import (
    TRANSPARENT_TABLE_MARKER,
    CaptionsStage,
    apply_captions,
)
from autooffice.docx.stages.code import apply_code

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "format_figures"
BUILDER_PATH = FIXTURES / "make_fixture.py"


def _load_builder():
    spec = importlib.util.spec_from_file_location("format_figures_make_fixture", BUILDER_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_builder = _load_builder()


@pytest.fixture(scope="session")
def docs(tmp_path_factory):
    root = tmp_path_factory.mktemp("captions_stage")
    return SimpleNamespace(
        main=_builder.build_main_fixture(root / "contoh.docx"),
        oversized=_builder.build_oversized_fixture(root / "gambar_besar.docx"),
        no_heading=_builder.build_no_heading_fixture(root / "tanpa_heading.docx"),
        generic=_builder.build_generic_caption_fixture(root / "caption_generic.docx"),
        field=_builder.build_field_caption_fixture(root / "caption_field.docx"),
        pandoc=_builder.build_pandoc_caption_fixture(root / "caption_pandoc.docx"),
        missing=_builder.build_missing_caption_fixture(root / "tanpa_caption.docx"),
        below_table=_builder.build_below_table_caption_fixture(root / "caption_di_bawah.docx"),
        cover_image=_builder.build_cover_image_fixture(root / "gambar_cover.docx"),
    )


def caption_texts(path: Path, style_id: str) -> list[str]:
    document = Document(path)
    return [
        paragraph.text for paragraph in document.paragraphs if paragraph.style.style_id == style_id
    ]


def body_index(document: Document, element) -> int:
    return list(document.element.body).index(element)


def assert_caption_style(
    paragraph,
    *,
    alignment: WD_ALIGN_PARAGRAPH,
    keep_next: bool,
) -> None:
    assert paragraph.alignment == alignment
    properties = paragraph._p.pPr
    assert properties is not None
    spacing = properties.find(qn("w:spacing"))
    assert spacing is not None
    assert spacing.get(qn("w:before")) == "0"
    assert spacing.get(qn("w:after")) == "0"
    assert spacing.get(qn("w:line")) == "240"
    assert spacing.get(qn("w:lineRule")) == "auto"

    keep = properties.find(qn("w:keepNext"))
    if keep_next:
        assert keep is not None
    else:
        assert keep is None

    for run in paragraph.runs:
        assert run.font.size == Pt(10)
        assert run.bold is False
        assert run.italic is False


# ---------------------------------------------------------------------------
# 1. Nomor caption per bab dan idempotensi
# ---------------------------------------------------------------------------


def test_caption_number_resets_per_chapter(docs, tmp_path):
    package = DocumentPackage.load(docs.main)
    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.heading1_count == 2
    assert report.chapter_headings == 2
    assert report.image_captions == 3
    assert report.table_captions == 2
    assert report.missing_captions == []

    assert caption_texts(output, "ImageCaption") == [
        "Gambar 1.1 Diagram alur",
        "Gambar 1.2 Foto hasil",
        "Gambar 2.1 Arsitektur sistem",
    ]
    assert caption_texts(output, "TableCaption") == [
        "Tabel 1.1 Data responden",
        "Tabel 2.1 Hasil pengujian",
    ]


def test_heading_ordinal_not_text_drives_chapter_number(tmp_path):
    document = Document()
    document.add_paragraph("Satu", style="Heading 1")
    document.add_paragraph("Dua", style="Heading 1")
    document.add_paragraph("Tiga", style="Heading 1")
    document.add_paragraph("Empat", style="Heading 1")
    document.styles.add_style("TableCaption", WD_STYLE_TYPE.PARAGRAPH)
    document.styles.add_style("ImageCaption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Tabel 1.1 Data", style="TableCaption")
    document.add_paragraph("Gambar 1.1 Diagram", style="ImageCaption")

    source = tmp_path / "ordinal.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.chapter_headings == 4
    assert caption_texts(output, "TableCaption") == ["Tabel 4.1 Data"]
    assert caption_texts(output, "ImageCaption") == ["Gambar 4.1 Diagram"]


def test_chapter_title_counts_as_chapter_for_captions(tmp_path):
    document = Document()
    heading = document.add_paragraph("BAB IV TINJAUAN")
    heading.style = document.styles.add_style("ChapterTitle", WD_STYLE_TYPE.PARAGRAPH)
    document.styles.add_style("ImageCaption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Gambar 1.1 Diagram", style="ImageCaption")

    source = tmp_path / "chapter-title.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.chapter_headings == 1
    assert caption_texts(output, "ImageCaption") == ["Gambar 1.1 Diagram"]


def test_caption_number_follows_inserted_chapter(tmp_path):
    document = Document()
    first = document.add_paragraph("Satu", style="Heading 1")
    document.styles.add_style("ImageCaption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Gambar 1.1 Diagram", style="ImageCaption")
    first.insert_paragraph_before("Nol", style="Heading 1")

    source = tmp_path / "inserted-chapter.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.chapter_headings == 2
    assert caption_texts(output, "ImageCaption") == ["Gambar 2.1 Diagram"]


def test_old_prefix_removed_and_idempotent(docs, tmp_path):
    package = DocumentPackage.load(docs.main)
    apply_captions(package)
    first_path = tmp_path / "first.docx"
    package.save(first_path)

    second_package = DocumentPackage.load(first_path)
    second_report = apply_captions(second_package)
    second_path = tmp_path / "second.docx"
    second_package.save(second_path)

    assert caption_texts(first_path, "ImageCaption") == [
        "Gambar 1.1 Diagram alur",
        "Gambar 1.2 Foto hasil",
        "Gambar 2.1 Arsitektur sistem",
    ]
    assert caption_texts(second_path, "ImageCaption") == [
        "Gambar 1.1 Diagram alur",
        "Gambar 1.2 Foto hasil",
        "Gambar 2.1 Arsitektur sistem",
    ]
    assert second_report.changed is False
    assert sha256_c14n(DocumentPackage.load(first_path).part(DOCUMENT_PART)) == sha256_c14n(
        DocumentPackage.load(second_path).part(DOCUMENT_PART)
    )

    document = Document(first_path)
    formatted = next(
        paragraph for paragraph in document.paragraphs if paragraph.text == "Gambar 1.2 Foto hasil"
    )
    assert formatted.runs[-1].italic is False


# ---------------------------------------------------------------------------
# 2. Caption wajib dari Pandoc dan caption di sisi yang benar
# ---------------------------------------------------------------------------


def test_caption_from_tblcaption_pandoc_paragraph_and_alt(docs, tmp_path):
    package = DocumentPackage.load(docs.pandoc)
    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.created_table_captions == 1
    assert report.created_image_captions == 2
    assert report.missing_captions == []

    assert caption_texts(output, "TableCaption") == [
        "Tabel 1.1 Data responden",
        "Tabel 1.2 Hasil pengujian",
    ]
    assert caption_texts(output, "ImageCaption") == [
        "Gambar 1.1 Diagram alur",
        "Gambar 1.2 Foto hasil",
        "Gambar 1.3 Foto tambahan",
    ]

    document = Document(output)
    table_captions = [
        paragraph for paragraph in document.paragraphs if paragraph.style.style_id == "TableCaption"
    ]
    image_paragraphs = [
        paragraph
        for paragraph in document.paragraphs
        if paragraph._p.findall(".//" + qn("w:drawing"))
    ]
    image_captions = [
        paragraph for paragraph in document.paragraphs if paragraph.style.style_id == "ImageCaption"
    ]

    for caption, table in zip(table_captions, document.tables, strict=True):
        assert body_index(document, caption._p) + 1 == body_index(document, table._tbl)
    for image, caption in zip(image_paragraphs, image_captions, strict=True):
        assert body_index(document, caption._p) == body_index(document, image._p) + 1

    assert_caption_style(
        table_captions[0],
        alignment=WD_ALIGN_PARAGRAPH.LEFT,
        keep_next=True,
    )
    assert_caption_style(
        image_captions[0],
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        keep_next=False,
    )


def test_table_caption_below_moved_above(docs, tmp_path):
    package = DocumentPackage.load(docs.below_table)
    apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert caption_texts(output, "TableCaption") == ["Tabel 1.1 Data responden"]
    document = Document(output)
    caption = next(
        paragraph for paragraph in document.paragraphs if paragraph.style.style_id == "TableCaption"
    )
    table = document.tables[0]
    assert body_index(document, caption._p) + 1 == body_index(document, table._tbl)


def test_table_image_without_caption_fails_stage(docs):
    package = DocumentPackage.load(docs.missing)

    with pytest.raises(CaptionError) as caught:
        apply_captions(package)

    error = caught.value
    assert error.code == "CAPTION-MISSING"
    assert len(error.missing) == 2
    assert any(item.startswith("Tabel #1") for item in error.missing)
    assert any(item.startswith("Gambar #1") for item in error.missing)

    root = package.xml(DOCUMENT_PART)
    captions = []
    for paragraph in root.iter(qn("w:p")):
        style = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        if style is not None and style.get(qn("w:val")) in {
            "TableCaption",
            "ImageCaption",
        }:
            captions.append(paragraph)
    assert captions == []


def test_caption_generic_style(docs, tmp_path):
    package = DocumentPackage.load(docs.generic)
    apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert caption_texts(output, "Caption") == [
        "Gambar 1.1 Diagram generik",
        "Tabel 1.1 Data generik",
        "Paragraf biasa, bukan caption.",
    ]


def test_caption_with_field_prefix_skipped(docs, tmp_path):
    package = DocumentPackage.load(docs.field)
    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.skipped_field == 1
    assert any("prefix nomornya" in warning for warning in report.warnings)

    document = Document(output)
    captions = [
        paragraph for paragraph in document.paragraphs if paragraph.style.style_id == "ImageCaption"
    ]
    assert len(captions) == 2
    assert captions[0]._p.find(".//" + qn("w:fldSimple")) is not None
    assert captions[0].text == "Gambar 1. Diagram field"
    assert captions[1].text == "Gambar 1.2 Diagram literal"


# ---------------------------------------------------------------------------
# 3. Gambar: clamp, perataan, dan cover
# ---------------------------------------------------------------------------


def test_large_image_clamped_proportionally(docs, tmp_path):
    package = DocumentPackage.load(docs.oversized)
    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.images_clamped == 1
    document = Document(output)
    big, small = document.inline_shapes

    assert big.width == 14 * 360_000
    assert big.height == 2_520_000
    assert small.width == 3_600_000
    assert small.height == 1_800_000

    image_paragraphs = [
        paragraph
        for paragraph in document.paragraphs
        if paragraph._p.findall(".//" + qn("w:drawing"))
    ]
    for paragraph in image_paragraphs:
        assert paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER
        assert paragraph.paragraph_format.space_before == 0
        assert paragraph.paragraph_format.space_after == 0


def test_cover_image_caption_not_required(docs, tmp_path):
    package = DocumentPackage.load(docs.cover_image)
    report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert report.missing_captions == []
    document = Document(output)
    assert document.paragraphs[0].style.style_id == "CoverImage"
    assert caption_texts(output, "ImageCaption") == []


# ---------------------------------------------------------------------------
# 4. Tabel data dan tabel kode
# ---------------------------------------------------------------------------


def test_default_format_uses_grid_table_style(docs, tmp_path):
    table_style = table_style_from_format(load_format("undip-msi"))
    assert table_style == "grid"

    package = DocumentPackage.load(docs.main)
    apply_captions(package, table_style=table_style)
    output = tmp_path / "out.docx"
    package.save(output)

    document = Document(output)
    assert len(document.tables) == 2

    for table in document.tables:
        properties = table._tbl.tblPr
        assert properties.find(qn("w:shd")) is None

        borders = properties.find(qn("w:tblBorders"))
        assert borders is not None
        expected = {
            "top": ("single", "4"),
            "bottom": ("single", "4"),
            "left": ("single", "4"),
            "right": ("single", "4"),
            "insideH": ("single", "4"),
            "insideV": ("single", "4"),
        }
        for side, values in expected.items():
            border = borders.find(qn(f"w:{side}"))
            assert border is not None
            assert (border.get(qn("w:val")), border.get(qn("w:sz"))) == values

        cell_margins = properties.find(qn("w:tblCellMar"))
        assert cell_margins is not None
        assert {
            side: cell_margins.find(qn(f"w:{side}")).get(qn("w:w"))
            for side in ("top", "left", "bottom", "right")
        } == {"top": "0", "left": "108", "bottom": "0", "right": "108"}

        header_row = table._tbl.findall(qn("w:tr"))[0]
        for cell in header_row.findall(qn("w:tc")):
            border = cell.find(f"{qn('w:tcPr')}/{qn('w:tcBorders')}/{qn('w:bottom')}")
            assert border is not None
            assert border.get(qn("w:val")) == "single"
            assert border.get(qn("w:sz")) == "4"

        for cell in header_row.findall(qn("w:tc")):
            for paragraph in cell.findall(qn("w:p")):
                for run in paragraph.findall(qn("w:r")):
                    bold = run.find(f"{qn('w:rPr')}/{qn('w:b')}")
                    if bold is not None:
                        assert bold.get(qn("w:val")) == "0"


def _layout_marker_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")

    layout = document.add_table(rows=2, cols=2)
    _builder._fill_table(layout, [["A", "B"], ["1", "2"]])

    data = document.add_table(rows=2, cols=2)
    _builder._fill_table(data, [["C", "D"], ["3", "4"]])
    _builder._set_table_caption(data, "Data biasa")

    source = tmp_path / "layout_table.docx"
    document.save(source)
    return source


LAYOUT_MARKDOWN = (
    f"{TRANSPARENT_TABLE_MARKER}\n\n"
    "| A | B |\n"
    "|---|---|\n"
    "| 1 | 2 |\n\n"
    "| C | D |\n"
    "|---|---|\n"
    "| 3 | 4 |\n\n"
    ": Data biasa\n"
)


def _no_caption_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")

    layout = document.add_table(rows=2, cols=2)
    _builder._fill_table(layout, [["A", "B"], ["1", "2"]])

    data = document.add_table(rows=2, cols=2)
    _builder._fill_table(data, [["C", "D"], ["3", "4"]])

    source = tmp_path / "no_caption_table.docx"
    document.save(source)
    return source


def _no_caption_markdown(marker: str) -> str:
    return (
        f"{TRANSPARENT_TABLE_MARKER}\n\n"
        "| A | B |\n"
        "|---|---|\n"
        "| 1 | 2 |\n\n"
        f"{marker}\n\n"
        "| C | D |\n"
        "|---|---|\n"
        "| 3 | 4 |\n"
    )


def test_layout_table_marker_skips_caption_and_sets_nil_borders(tmp_path):
    package = DocumentPackage.load(_layout_marker_document(tmp_path))

    report = apply_captions(package, markdown=LAYOUT_MARKDOWN)

    output = tmp_path / "out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_table_captions == 1
    assert report.table_captions == 1
    assert caption_texts(output, "TableCaption") == ["Tabel 1.1 Data biasa"]

    document = Document(output)
    assert len(document.tables) == 2
    layout_borders = document.tables[0]._tbl.tblPr.find(qn("w:tblBorders"))
    assert layout_borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = layout_borders.find(qn(f"w:{side}"))
        assert border is not None
        assert border.get(qn("w:val")) == "nil"

    data_borders = document.tables[1]._tbl.tblPr.find(qn("w:tblBorders"))
    assert data_borders is not None
    top = data_borders.find(qn("w:top"))
    assert top is not None
    assert (top.get(qn("w:val")), top.get(qn("w:sz"))) == ("single", "8")
    assert [[cell.text for cell in row.cells] for row in document.tables[0].rows] == [
        ["A", "B"],
        ["1", "2"],
    ]


def test_apply_captions_grid_style_sets_full_data_table_borders(tmp_path):
    package = DocumentPackage.load(_layout_marker_document(tmp_path))

    apply_captions(package, markdown=LAYOUT_MARKDOWN, table_style="grid")

    output = tmp_path / "grid.docx"
    package.save(output)
    document = Document(output)
    layout_borders = document.tables[0]._tbl.tblPr.find(qn("w:tblBorders"))
    assert layout_borders is not None
    assert layout_borders.find(qn("w:top")).get(qn("w:val")) == "nil"

    data_borders = document.tables[1]._tbl.tblPr.find(qn("w:tblBorders"))
    assert data_borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = data_borders.find(qn(f"w:{side}"))
        assert border is not None
        assert (border.get(qn("w:val")), border.get(qn("w:sz"))) == ("single", "4")


def test_no_caption_table_marker_skips_caption_but_keeps_grid_borders(
    tmp_path: Path,
) -> None:
    package = DocumentPackage.load(_no_caption_document(tmp_path))

    report = apply_captions(
        package,
        markdown=_no_caption_markdown("<!-- tabel-tanpa-caption -->"),
        table_style="grid",
    )

    output = tmp_path / "no_caption.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_table_captions == 0
    assert report.table_captions == 0
    assert caption_texts(output, "TableCaption") == []

    document = Document(output)
    assert len(document.tables) == 2
    layout_borders = document.tables[0]._tbl.tblPr.find(qn("w:tblBorders"))
    assert layout_borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = layout_borders.find(qn(f"w:{side}"))
        assert border is not None
        assert border.get(qn("w:val")) == "nil"

    data_borders = document.tables[1]._tbl.tblPr.find(qn("w:tblBorders"))
    assert data_borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = data_borders.find(qn(f"w:{side}"))
        assert border is not None
        assert (border.get(qn("w:val")), border.get(qn("w:sz"))) == ("single", "4")


def test_captions_stage_reads_layout_marker_from_markdown_artifact(tmp_path):
    source = _layout_marker_document(tmp_path)
    markdown_path = tmp_path / "markdown.md"
    markdown_path.write_text(LAYOUT_MARKDOWN, encoding="utf-8", newline="\n")
    artifacts = ArtifactStore()
    artifacts.put("markdown", markdown_path)

    package = DocumentPackage.load(source)
    ctx = SimpleNamespace(
        package=package,
        document=SimpleNamespace(path=source, body=""),
        format=load_format("undip-msi"),
        structure=SimpleNamespace(body=(), back_matter=()),
        artifacts=artifacts,
    )

    result = CaptionsStage().run(ctx)

    assert result.metrics["missing_captions"] == 0
    assert result.metrics["created_table_captions"] == 1
    output = tmp_path / "stage.docx"
    package.save(output)
    assert caption_texts(output, "TableCaption") == ["Tabel 1.1 Data biasa"]
    document = Document(output)
    layout_borders = document.tables[0]._tbl.tblPr.find(qn("w:tblBorders"))
    assert layout_borders is not None
    assert layout_borders.find(qn("w:top")).get(qn("w:val")) == "nil"


def test_code_table_not_given_caption(tmp_path):
    document = Document()
    code_style = document.styles.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH)
    for text in ("def main():", "    return 1"):
        paragraph = document.add_paragraph(style=code_style)
        paragraph.add_run(text)
    source = tmp_path / "kode.docx"
    document.save(source)

    package = DocumentPackage.load(source)
    code_report = apply_code(package)
    caption_report = apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    assert code_report.tables == 1
    assert caption_report.table_captions == 0
    assert caption_report.created_table_captions == 0

    result = Document(output)
    assert len(result.tables) == 1
    table = result.tables[0]
    assert len(table.rows) == 1
    assert len(table.columns) == 1
    assert not [
        paragraph for paragraph in result.paragraphs if paragraph.style.style_id == "TableCaption"
    ]


# ---------------------------------------------------------------------------
# 5. API caption, part non-target, dan metadata stage
# ---------------------------------------------------------------------------


def test_iter_captions_and_set_caption(docs, tmp_path):
    package = DocumentPackage.load(docs.main)
    apply_captions(package)

    captions = iter_captions(package)
    assert [caption.kind for caption in captions] == [
        CaptionKind.FIGURE,
        CaptionKind.FIGURE,
        CaptionKind.TABLE,
        CaptionKind.FIGURE,
        CaptionKind.TABLE,
    ]
    first = captions[0]
    assert first.number == "1.1"
    assert first.text == "Diagram alur"

    set_caption(package, first, text="Diagram baru", number="9.9")
    assert first.paragraph.find(".//" + qn("w:t")).text == "Gambar 9.9 Diagram baru"


def test_ensure_caption_creates_from_alt_text(tmp_path):
    document = Document()
    heading = document.styles["Heading 1"]
    document.add_paragraph("BAB I PENDAHULUAN", style=heading)

    # Gambar tanpa caption tetapi dengan alt text.
    import struct
    import zlib
    from io import BytesIO

    def png_bytes(width=20, height=10):
        def chunk(kind, data):
            checksum = zlib.crc32(kind + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)

        header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        row = bytes((200, 200, 200)) * width
        pixels = b"".join(b"\x00" + row for _ in range(height))
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels, 9))
            + chunk(b"IEND", b"")
        )

    paragraph = document.add_paragraph()
    paragraph.add_run().add_picture(BytesIO(png_bytes()), width=Pt(80))
    for doc_pr in paragraph._p.iter(qn("wp:docPr")):
        doc_pr.set("descr", "Diagram API")

    source = tmp_path / "api.docx"
    document.save(source)

    package = DocumentPackage.load(source)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    image_paragraph = body.findall(qn("w:p"))[-1]

    caption = ensure_caption(
        package,
        kind=CaptionKind.FIGURE,
        anchor=image_paragraph,
        text="Diagram API",
    )
    assert caption.text == "Diagram API"
    assert caption_style(CaptionKind.FIGURE) == "ImageCaption"
    assert image_paragraph.getnext() is caption.paragraph
    assert (
        caption.paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}").get(qn("w:val")) == "ImageCaption"
    )


def test_non_target_part_bytes_identical(docs, tmp_path):
    package = DocumentPackage.load(docs.main)
    original = {name: package.part(name) for name in package.part_names() if name != DOCUMENT_PART}

    apply_captions(package)
    output = tmp_path / "out.docx"
    package.save(output)

    with zipfile.ZipFile(docs.main) as _source, zipfile.ZipFile(output) as result:
        for name, payload in original.items():
            assert result.read(name) == payload


def test_caption_stage_metadata():
    stage = CaptionsStage()
    assert stage.name.value == "captions"
    assert stage.order == 70
    assert stage.mutates == frozenset({"word/document.xml"})
    assert stage.idempotent is True


# ---------------------------------------------------------------------------
# 6. Label caption kustom tidak menambah prefix dua kali
# ---------------------------------------------------------------------------


def test_renumber_uses_configured_custom_label(tmp_path):
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")
    document.add_paragraph("Grafik 1.1 Diagram alur", style="Table Caption")
    source = tmp_path / "label_kustom.docx"
    document.save(source)

    package = DocumentPackage.load(source)
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik", alignment="center"),
        table=CaptionSpec(label="Grafik", alignment="left"),
    )

    report = renumber_captions(package, spec=specs)

    assert report.table_captions == 1
    paragraph = next(
        item
        for item in package.xml(DOCUMENT_PART).iter(qn("w:p"))
        if item.find(qn("w:pPr")) is not None
        and item.find(f"{qn('w:pPr')}/{qn('w:pStyle')}").get(qn("w:val")) == "TableCaption"
    )
    assert "".join(node.text or "" for node in paragraph.iter(qn("w:t"))) == (
        "Grafik 1.1 Diagram alur"
    )


# ---------------------------------------------------------------------------
# 7. Separator config dipakai saat membaca prefix caption
# ---------------------------------------------------------------------------

CAPTION_STYLES = frozenset({"TableCaption", "ImageCaption", "Caption"})


def _caption_paragraphs(package):
    paragraphs = []
    for paragraph in package.xml(DOCUMENT_PART).iter(qn("w:p")):
        style = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        style_id = style.get(qn("w:val")) if style is not None else None
        if style_id in CAPTION_STYLES:
            paragraphs.append(paragraph)
    return paragraphs


def _caption_text(paragraph) -> str:
    return "".join(node.text or "" for node in paragraph.iter(qn("w:t")))


def _simple_caption_source(tmp_path, text: str, *, style: str = "Table Caption") -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, style)
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")
    document.add_paragraph(text, style=style)
    source = tmp_path / "caption.docx"
    document.save(source)
    return source


def _simple_caption_document(tmp_path, text: str, *, style: str = "Table Caption"):
    return DocumentPackage.load(_simple_caption_source(tmp_path, text, style=style))


@pytest.mark.parametrize("separator", [":", ".", "(", "|", "  ", "", "\\"])
def test_apply_captions_custom_separator_is_idempotent(tmp_path, separator):
    text = f"Tabel{separator}1.1 Judul"
    package = _simple_caption_document(tmp_path, text)
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Gambar", separator=separator),
        table=CaptionSpec(label="Tabel", separator=separator),
    )

    first = apply_captions(package, caption_specs=specs)
    assert first.changed is True
    assert [_caption_text(item) for item in _caption_paragraphs(package)] == [text]

    second = apply_captions(package, caption_specs=specs)
    assert second.changed is False
    assert [_caption_text(item) for item in _caption_paragraphs(package)] == [text]


# ---------------------------------------------------------------------------
# 8. Label kustom ditemukan find_caption/ensure_caption tanpa caption baru
# ---------------------------------------------------------------------------


def test_generic_caption_with_custom_label_is_not_duplicated(tmp_path):
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")
    document.add_paragraph("Grafik 1.1 Diagram alur", style="Caption")
    table = document.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    _builder._fill_table(table, [["A", "B"], ["C", "D"]])
    _builder._set_table_caption(table, "Diagram alur")
    source = tmp_path / "label_generic.docx"
    document.save(source)

    package = DocumentPackage.load(source)
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Diagram", alignment="center"),
        table=CaptionSpec(label="Grafik", alignment="left"),
    )

    report = apply_captions(package, caption_specs=specs)

    captions = _caption_paragraphs(package)
    assert len(captions) == 1
    assert _caption_text(captions[0]) == "Grafik 1.1 Diagram alur"
    assert report.table_captions == 1


def test_generic_caption_label_requires_token_boundary(tmp_path):
    package = _simple_caption_document(tmp_path, "GambarKerja 1.1 Diagram", style="Caption")

    report = renumber_captions(package)

    assert report.image_captions == 0
    assert report.table_captions == 0
    assert _caption_text(_caption_paragraphs(package)[0]) == "GambarKerja 1.1 Diagram"


def test_generic_caption_uses_custom_multi_character_label(tmp_path):
    package = _simple_caption_document(tmp_path, "GambarKerja 1.1 Diagram", style="Caption")
    specs = CaptionSpecs(figure=CaptionSpec(label="GambarKerja", alignment="center"))

    report = renumber_captions(package, spec=specs)

    assert report.image_captions == 1
    assert _caption_text(_caption_paragraphs(package)[0]) == "GambarKerja 1.1 Diagram"


# ---------------------------------------------------------------------------
# 9. Config -> specs -> caption: label/separator kustom end-to-end
# ---------------------------------------------------------------------------


def _format_with_table_caption(tmp_path, *, label: str, separator: str):
    root = tmp_path / "data"
    target = root / "formats" / "undip-msi"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(paths.format_dir("undip-msi"), target)
    path = target / "format.yaml"
    yaml = YAML()
    data = yaml.load(path)
    data["captions"]["table"]["label"] = label
    data["captions"]["table"]["separator"] = separator
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(data, handle)
    return load_format("undip-msi", root=root)


def test_custom_label_and_empty_separator_from_loaded_format(tmp_path):
    format_ = _format_with_table_caption(tmp_path, label="Grafik", separator="")
    specs = caption_specs_from_format(format_)
    assert specs.table.label == "Grafik"
    assert specs.table.separator == ""

    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("BAB I PENDAHULUAN", style="Heading 1")
    table = document.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    _builder._fill_table(table, [["A", "B"], ["C", "D"]])
    _builder._set_table_caption(table, "Diagram alur")
    source = tmp_path / "label_config.docx"
    document.save(source)

    package = DocumentPackage.load(source)
    report = apply_captions(package, caption_specs=specs, require_captions=False)

    captions = _caption_paragraphs(package)
    assert report.table_captions == 1
    assert len(captions) == 1
    assert _caption_text(captions[0]) == "Grafik1.1 Diagram alur"


# ---------------------------------------------------------------------------
# 10. Prefix lama dihapus utuh saat label/separator berubah
# ---------------------------------------------------------------------------


def _renumbered_caption_text(package) -> str:
    captions = _caption_paragraphs(package)
    assert len(captions) == 1
    return _caption_text(captions[0])


def test_separator_change_removes_old_number_from_prefix(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel 1.1 Data")
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Gambar", separator=":"),
        table=CaptionSpec(label="Tabel", separator=":"),
    )

    report = renumber_captions(package, spec=specs)

    text = _renumbered_caption_text(package)
    assert report.table_captions == 1
    assert text == "Tabel:1.1 Data"
    assert text.count("Tabel") == 1
    assert text.count("1.1") == 1


def test_label_change_removes_old_label_and_number_from_prefix(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel 1.1 Data")
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik"),
        table=CaptionSpec(label="Grafik"),
    )

    report = renumber_captions(package, spec=specs)

    text = _renumbered_caption_text(package)
    assert report.table_captions == 1
    assert text == "Grafik 1.1 Data"
    assert text.count("Grafik 1.1") == 1
    assert "Tabel" not in text


def test_label_and_separator_change_writes_new_prefix_once(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel  1.1 Data")
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik", separator=":"),
        table=CaptionSpec(label="Grafik", separator=":"),
    )

    report = renumber_captions(package, spec=specs)

    text = _renumbered_caption_text(package)
    assert report.table_captions == 1
    assert text == "Grafik:1.1 Data"
    assert text.count("Grafik:1.1") == 1
    assert "Tabel" not in text


# ---------------------------------------------------------------------------
# 11. Front matter tidak diberi caption dan tidak divalidasi caption
# ---------------------------------------------------------------------------


def _front_matter_table_document(tmp_path: Path, *, body_caption: str | None) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")

    document.add_paragraph("LEMBAR PENGESAHAN", style="Heading 1")
    layout = document.add_table(rows=2, cols=2)
    _builder._fill_table(layout, [["Nama", "Tanda Tangan"], ["", ""]])

    document.add_paragraph("Pendahuluan", style="Heading 1")
    data = document.add_table(rows=2, cols=2)
    _builder._fill_table(data, [["Nama", "Nilai"], ["Ahmad", "90"]])
    if body_caption is not None:
        _builder._set_table_caption(data, body_caption)

    source = tmp_path / "front_matter_table.docx"
    document.save(source)
    return source


def test_front_matter_table_without_caption_is_not_validated(tmp_path):
    package = DocumentPackage.load(
        _front_matter_table_document(tmp_path, body_caption="Data responden")
    )

    report = apply_captions(package, body_titles=("Pendahuluan",))
    output = tmp_path / "front_matter_table_out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_table_captions == 1
    assert caption_texts(output, "TableCaption") == ["Tabel 1.1 Data responden"]

    document = Document(output)
    table_caption = next(
        paragraph for paragraph in document.paragraphs if paragraph.style.style_id == "TableCaption"
    )
    assert body_index(document, table_caption._p) > body_index(document, document.tables[0]._tbl)
    assert body_index(document, table_caption._p) + 1 == body_index(
        document, document.tables[1]._tbl
    )


def test_body_table_without_caption_still_fails_with_front_matter_table(tmp_path):
    package = DocumentPackage.load(_front_matter_table_document(tmp_path, body_caption=None))

    with pytest.raises(CaptionError) as caught:
        apply_captions(package, body_titles=("Pendahuluan",))

    error = caught.value
    assert error.code == "CAPTION-MISSING"
    assert len(error.missing) == 1
    assert error.missing[0].startswith("Tabel #1")


# ---------------------------------------------------------------------------
# 12. Gambar di dalam sel tabel tidak diberi caption
# ---------------------------------------------------------------------------


def _image_in_table_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Image Caption")

    document.add_paragraph("Pendahuluan", style="Heading 1")

    table = document.add_table(rows=1, cols=1)
    _builder._set_table_caption(table, "Logo instansi")
    cell_paragraph = table.cell(0, 0).paragraphs[0]
    cell_paragraph.add_run().add_picture(BytesIO(_builder._png_bytes()), width=Cm(2))

    _builder._add_image(document, Cm(4), Cm(2), alt="Diagram alur")
    source = tmp_path / "image_in_table.docx"
    document.save(source)
    return source


def test_image_inside_table_is_not_captioned(tmp_path):
    package = DocumentPackage.load(_image_in_table_document(tmp_path))

    report = apply_captions(package)
    output = tmp_path / "image_in_table_out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_image_captions == 1
    assert report.image_captions == 1
    assert caption_texts(output, "ImageCaption") == ["Gambar 1.1 Diagram alur"]

    document = Document(output)
    cell = document.tables[0].cell(0, 0)
    assert not [
        paragraph for paragraph in cell.paragraphs if paragraph.style.style_id == "ImageCaption"
    ]


# ---------------------------------------------------------------------------
# 13. Fallback prefix historis hanya untuk label yang dikenal
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Data 2024 Hasil", "Tabel 1.1 Data 2024 Hasil"),
        ("Tahun 2024", "Tabel 1.1 Tahun 2024"),
        ("Data 1.1 Responden", "Tabel 1.1 Data 1.1 Responden"),
    ],
)
def test_unknown_leading_word_and_number_stays_in_title(tmp_path, title, expected):
    package = _simple_caption_document(tmp_path, title)

    report = renumber_captions(package)

    text = _renumbered_caption_text(package)
    assert report.table_captions == 1
    assert text == expected


def _image_only_document(tmp_path: Path, alt: str) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Image Caption")
    document.add_paragraph("Pendahuluan", style="Heading 1")
    _builder._add_image(document, Cm(4), Cm(2), alt=alt)

    source = tmp_path / "image_only.docx"
    document.save(source)
    return source


def test_image_alt_with_year_stays_in_caption(tmp_path):
    package = DocumentPackage.load(_image_only_document(tmp_path, "Foto 2024 Kegiatan"))

    report = apply_captions(package)
    output = tmp_path / "image_only_out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert caption_texts(output, "ImageCaption") == ["Gambar 1.1 Foto 2024 Kegiatan"]


def _caption_above_table_document(tmp_path: Path, caption: str) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("Pendahuluan", style="Heading 1")
    document.add_paragraph(caption, style="Table Caption")

    table = document.add_table(rows=2, cols=2)
    _builder._fill_table(table, [["A", "B"], ["1", "2"]])

    source = tmp_path / "caption_above_table.docx"
    document.save(source)
    return source


def test_caption_parts_uses_known_historical_label(tmp_path):
    package = DocumentPackage.load(_caption_above_table_document(tmp_path, "Tabel 2.3 Data"))
    table = next(package.xml(DOCUMENT_PART).iter(qn("w:tbl")))
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik", separator=":"),
        table=CaptionSpec(label="Grafik", separator=":"),
    )

    caption = find_caption(package, kind=CaptionKind.TABLE, anchor=table, specs=specs)

    assert caption is not None
    assert caption.number == "2.3"
    assert caption.text == "Data"


# ---------------------------------------------------------------------------
# 14. Tanpa body heading, seluruh dokumen diperlakukan sebagai body
# ---------------------------------------------------------------------------


def _headingless_table_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Table Caption")
    table = document.add_table(rows=2, cols=2)
    _builder._fill_table(table, [["A", "B"], ["1", "2"]])

    source = tmp_path / "headingless_table.docx"
    document.save(source)
    return source


def test_without_body_heading_all_tables_remain_validated(tmp_path):
    package = DocumentPackage.load(_headingless_table_document(tmp_path))

    assert front_matter_elements(package, body_titles=()) == frozenset()

    with pytest.raises(CaptionError) as caught:
        apply_captions(package, body_titles=())

    assert caught.value.code == "CAPTION-MISSING"


# ---------------------------------------------------------------------------
# 15. CoverImage tetap dilewati meski berada setelah heading body
# ---------------------------------------------------------------------------


def _cover_image_after_body_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Cover Image")
    document.add_paragraph("Pendahuluan", style="Heading 1")

    cover = document.add_paragraph(style="Cover Image")
    cover.add_run().add_picture(BytesIO(_builder._png_bytes()), width=Cm(2))

    _builder._add_image(document, Cm(4), Cm(2), alt="Diagram alur")
    source = tmp_path / "cover_after_body.docx"
    document.save(source)
    return source


def test_cover_style_after_body_heading_is_skipped_by_iter_image_paragraphs(tmp_path):
    package = DocumentPackage.load(_cover_image_after_body_document(tmp_path))

    images = iter_image_paragraphs(package)

    assert len(images) == 1
    assert image_alt_text(images[0]) == "Diagram alur"


# ---------------------------------------------------------------------------
# 16. Indeks marker dan caption memakai basis tabel absolut yang sama
# ---------------------------------------------------------------------------


def _front_matter_marker_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")

    document.add_paragraph("LEMBAR PENGESAHAN", style="Heading 1")
    front_matter = document.add_table(rows=2, cols=2)
    _builder._fill_table(front_matter, [["Nama", "Tanda Tangan"], ["", ""]])

    document.add_paragraph("Pendahuluan", style="Heading 1")
    layout = document.add_table(rows=2, cols=2)
    _builder._fill_table(layout, [["A", "B"], ["1", "2"]])

    data = document.add_table(rows=2, cols=2)
    _builder._fill_table(data, [["C", "D"], ["3", "4"]])
    _builder._set_table_caption(data, "Data kedua")

    source = tmp_path / "front_matter_marker.docx"
    document.save(source)
    return source


def test_marker_index_and_caption_index_share_absolute_table_basis(tmp_path):
    """Marker Markdown dan caption memakai urutan tabel DOCX absolut.

    Tabel front matter F menempati posisi 1 dan dilewati validasi caption;
    marker transparan pada posisi 2 harus menunjuk B1, bukan bergeser ke B2.
    """

    markdown_table = "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
    markdown = (
        f"{markdown_table}\n\n"
        f"{TRANSPARENT_TABLE_MARKER}\n\n"
        f"{markdown_table}\n\n"
        f"{markdown_table}\n\n"
        ": Data kedua\n"
    )
    package = DocumentPackage.load(_front_matter_marker_document(tmp_path))

    report = apply_captions(
        package,
        body_titles=("Pendahuluan",),
        markdown=markdown,
        table_style="grid",
    )
    output = tmp_path / "front_matter_marker_out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_table_captions == 1
    assert caption_texts(output, "TableCaption") == ["Tabel 1.1 Data kedua"]

    document = Document(output)
    layout_borders = document.tables[1]._tbl.tblPr.find(qn("w:tblBorders"))
    assert layout_borders is not None
    assert layout_borders.find(qn("w:top")).get(qn("w:val")) == "nil"

    data_borders = document.tables[2]._tbl.tblPr.find(qn("w:tblBorders"))
    assert data_borders is not None
    assert data_borders.find(qn("w:top")).get(qn("w:val")) == "single"


# ---------------------------------------------------------------------------
# 17. Batas token nomor dan prefix yang tidak didukung
# ---------------------------------------------------------------------------


def test_caption_parts_keeps_unknown_word_and_year_in_title(tmp_path):
    package = DocumentPackage.load(_caption_above_table_document(tmp_path, "Data 2024 Hasil"))
    table = next(package.xml(DOCUMENT_PART).iter(qn("w:tbl")))

    caption = find_caption(package, kind=CaptionKind.TABLE, anchor=table)

    assert caption is not None
    assert caption.number == ""
    assert caption.text == "Data 2024 Hasil"


@pytest.mark.parametrize(
    ("style", "caption", "label"),
    [
        ("Table Caption", "Table 1.1 Data", "Table"),
        ("Table Caption", "Table 1.1: Data", "Table"),
        ("Image Caption", "Figure 2.1 Diagram", "Figure"),
    ],
)
def test_unsupported_english_prefix_fails_loud(tmp_path, style, caption, label):
    package = _simple_caption_document(tmp_path, caption, style=style)

    with pytest.raises(CaptionError) as caught:
        renumber_captions(package)

    error = caught.value
    assert error.code == "CAPTION-PREFIX-UNKNOWN"
    assert label in error.message
    assert "Tabel" in error.message
    assert "Gambar" in error.message


def test_active_spec_label_prefix_is_still_rewritten(tmp_path):
    package = _simple_caption_document(tmp_path, "Grafik 1.1 Data")
    specs = CaptionSpecs(table=CaptionSpec(label="Grafik", separator=":"))

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Grafik:1.1 Data"


def test_rejected_label_is_allowed_when_configured(tmp_path):
    package = _simple_caption_document(tmp_path, "Table 1.1 Data")
    specs = CaptionSpecs(table=CaptionSpec(label="Table", separator=":"))

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Table:1.1 Data"


def test_number_without_token_boundary_is_not_a_prefix(tmp_path):
    package = _simple_caption_document(tmp_path, "Gambar 3D", style="Image Caption")

    report = renumber_captions(package)

    assert report.image_captions == 1
    assert _renumbered_caption_text(package) == "Gambar 1.1 3D"


def test_year_after_known_label_keeps_documented_limitation(tmp_path):
    """Angka tahun setelah label dikenal tetap dibaca sebagai nomor caption."""

    package = _simple_caption_document(tmp_path, "Tabel 2024")

    renumber_captions(package)

    assert _renumbered_caption_text(package) == "Tabel 1.1"


# ---------------------------------------------------------------------------
# 18. Gambar front matter non-cover tidak diberi caption
# ---------------------------------------------------------------------------


def _front_matter_image_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Image Caption")

    _builder._add_image(document, Cm(4), Cm(2), alt="Foto sampul")
    document.add_paragraph("Pendahuluan", style="Heading 1")
    _builder._add_image(document, Cm(4), Cm(2), alt="Diagram alur")

    source = tmp_path / "front_matter_image.docx"
    document.save(source)
    return source


def test_front_matter_image_without_cover_style_is_not_captioned(tmp_path):
    package = DocumentPackage.load(_front_matter_image_document(tmp_path))

    report = apply_captions(package)
    output = tmp_path / "front_matter_image_out.docx"
    package.save(output)

    assert report.missing_captions == []
    assert report.created_image_captions == 1
    assert caption_texts(output, "ImageCaption") == ["Gambar 1.1 Diagram alur"]


# ---------------------------------------------------------------------------
# 19. Label spec panjang, tanda baca nomor, dan front matter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("style", "label", "caption", "expected"),
    [
        ("Table Caption", "Table2", "Table2 1.1 Data", "Table2:1.1 Data"),
        ("Image Caption", "Figure2", "Figure2 2.1 Diagram", "Figure2:1.1 Diagram"),
    ],
)
def test_longer_spec_label_is_not_rejected_and_is_idempotent(
    tmp_path, style, label, caption, expected
):
    package = _simple_caption_document(tmp_path, caption, style=style)
    specs = CaptionSpecs(
        figure=CaptionSpec(label=label, separator=":"),
        table=CaptionSpec(label=label, separator=":"),
    )

    first = apply_captions(package, caption_specs=specs)
    assert first.changed is True
    assert _renumbered_caption_text(package) == expected

    second = apply_captions(package, caption_specs=specs)
    assert second.changed is False
    assert _renumbered_caption_text(package) == expected


@pytest.mark.parametrize(
    ("style", "caption", "expected"),
    [
        ("Table Caption", "Tabel 1.1: Data", "Tabel 1.1 Data"),
        ("Table Caption", "Tabel 1.1, Data", "Tabel 1.1 Data"),
        ("Image Caption", "Gambar 1.1) Data", "Gambar 1.1 Data"),
    ],
)
def test_punctuation_after_number_is_consumed(tmp_path, style, caption, expected):
    package = _simple_caption_document(tmp_path, caption, style=style)

    renumber_captions(package)

    assert _renumbered_caption_text(package) == expected


def _front_matter_caption_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Table Caption")

    document.add_paragraph("LEMBAR PENGESAHAN", style="Heading 1")
    document.add_paragraph("Table 1.1 Data", style="Table Caption")
    document.add_paragraph("Pendahuluan", style="Heading 1")

    source = tmp_path / "front_matter_caption.docx"
    document.save(source)
    return source


def test_front_matter_caption_with_unsupported_prefix_is_skipped(tmp_path):
    package = DocumentPackage.load(_front_matter_caption_document(tmp_path))

    report = renumber_captions(package, body_titles=("Pendahuluan",))

    assert report.skipped_no_chapter == 1
    assert _renumbered_caption_text(package) == "Table 1.1 Data"


def _normal_paragraph_with_unsupported_prefix_document(tmp_path: Path) -> Path:
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    document.add_paragraph("Pendahuluan", style="Heading 1")
    document.add_paragraph("Table 1.1 Data")

    source = tmp_path / "normal_paragraph_prefix.docx"
    document.save(source)
    return source


def test_normal_paragraph_with_unsupported_prefix_is_ignored(tmp_path):
    package = DocumentPackage.load(_normal_paragraph_with_unsupported_prefix_document(tmp_path))

    report = renumber_captions(package)

    assert report.table_captions == 0
    assert report.image_captions == 0


def test_heading_with_unsupported_prefix_is_ignored(tmp_path):
    document = Document()
    _builder._ensure_style(document, "Heading 1")
    _builder._ensure_style(document, "Heading 2")
    document.add_paragraph("Pendahuluan", style="Heading 1")
    document.add_paragraph("Table 1.1 Data", style="Heading 2")
    source = tmp_path / "heading_prefix.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = renumber_captions(package)

    assert report.table_captions == 0
    assert report.image_captions == 0


def test_configured_figure_label_is_recognized(tmp_path):
    package = _simple_caption_document(
        tmp_path,
        "Figure 1.1 Diagram",
        style="Image Caption",
    )
    specs = CaptionSpecs(figure=CaptionSpec(label="Figure", separator=":"))

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Figure:1.1 Diagram"


def test_old_colon_separator_with_new_label_is_replaced(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel:1.1 Data")
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik"),
        table=CaptionSpec(label="Grafik"),
    )

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Grafik 1.1 Data"


def test_year_with_title_after_known_label_keeps_documented_limitation(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel 2024 Data")

    renumber_captions(package)

    assert _renumbered_caption_text(package) == "Tabel 1.1 Data"


# ---------------------------------------------------------------------------
# 20. Tanda baca setelah nomor dan batas token prefix
# ---------------------------------------------------------------------------


CAPTION_PREFIX_TRUTH_TABLE = (
    ("Tabel 1.1:Data", "Table Caption", "Tabel 1.1 Data"),
    ("Tabel 1.1.Data", "Table Caption", "Tabel 1.1 Data"),
    ("Tabel 1.1]Data", "Table Caption", "Tabel 1.1 Data"),
    ("Tabel 1.1: Data", "Table Caption", "Tabel 1.1 Data"),
    ("Tabel 1.1. Data", "Table Caption", "Tabel 1.1 Data"),
    ("Gambar 3D", "Image Caption", "Gambar 1.1 3D"),
    ("Tabel 2024", "Table Caption", "Tabel 1.1"),
    ("Tabel 2024 Data", "Table Caption", "Tabel 1.1 Data"),
    ("Table 1.1:Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("Table 1.1.Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("Table 1.1: Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
)


@pytest.mark.parametrize(("caption", "style", "expected"), CAPTION_PREFIX_TRUTH_TABLE)
def test_caption_prefix_truth_table(tmp_path, caption, style, expected):
    package = _simple_caption_document(tmp_path, caption, style=style)

    if expected == "CAPTION-PREFIX-UNKNOWN":
        with pytest.raises(CaptionError) as caught:
            renumber_captions(package)
        assert caught.value.code == expected
        return

    renumber_captions(package)

    assert _renumbered_caption_text(package) == expected


def _captions_stage_context(package, source: Path):
    return SimpleNamespace(
        package=package,
        document=SimpleNamespace(path=source, body=""),
        format=load_format("undip-msi"),
        structure=SimpleNamespace(body=(), back_matter=()),
        artifacts=ArtifactStore(),
    )


def test_captions_stage_normalizes_punctuation_separator(tmp_path):
    source = _simple_caption_source(tmp_path, "Tabel 1.1:Data")
    package = DocumentPackage.load(source)

    CaptionsStage().run(_captions_stage_context(package, source))

    assert [_caption_text(item) for item in _caption_paragraphs(package)] == ["Tabel 1.1 Data"]


def test_captions_stage_rejects_english_prefix_without_space(tmp_path):
    source = _simple_caption_source(tmp_path, "Table 1.1:Data")
    package = DocumentPackage.load(source)

    with pytest.raises(CaptionError) as caught:
        CaptionsStage().run(_captions_stage_context(package, source))

    assert caught.value.code == "CAPTION-PREFIX-UNKNOWN"


def test_rejected_prefix_fails_without_body_heading(tmp_path):
    document = Document()
    _builder._ensure_style(document, "Table Caption")
    document.add_paragraph("Table 1.1 Data", style="Table Caption")
    source = tmp_path / "headingless_prefix.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    with pytest.raises(CaptionError) as caught:
        renumber_captions(package)

    assert caught.value.code == "CAPTION-PREFIX-UNKNOWN"


@pytest.mark.parametrize(
    ("caption", "specs", "expected"),
    [
        ("Tabel 1.1:Data", CaptionSpecs(), "Tabel 1.1 Data"),
        (
            "Table2 1.1:Data",
            CaptionSpecs(table=CaptionSpec(label="Table2", separator=":")),
            "Table2:1.1 Data",
        ),
    ],
)
def test_punctuation_prefix_is_idempotent(tmp_path, caption, specs, expected):
    package = _simple_caption_document(tmp_path, caption)

    first = apply_captions(package, caption_specs=specs)
    assert first.changed is True
    assert _renumbered_caption_text(package) == expected

    second = apply_captions(package, caption_specs=specs)
    assert second.changed is False
    assert _renumbered_caption_text(package) == expected


def test_dot_after_number_is_separator_not_title(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel 1.1. Data")

    renumber_captions(package)

    assert _renumbered_caption_text(package) == "Tabel 1.1 Data"


STRUCTURAL_SOURCE_SPECS = {
    "default": CaptionSpecs(),
    "spec": CaptionSpecs(
        figure=CaptionSpec(label="Diagram", separator=":"),
        table=CaptionSpec(label="Grafik", separator=":"),
    ),
    "historical": CaptionSpecs(
        figure=CaptionSpec(label="Diagram", separator=":"),
        table=CaptionSpec(label="Grafik", separator=":"),
    ),
}

STRUCTURAL_CASES = (
    ("default", "Tabel 1.1:Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Tabel 1.1.Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Tabel 1.1]Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Tabel 1.1: Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Tabel 1.1. Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Gambar 3D", "Image Caption", "Gambar 1.1 3D"),
    ("default", "Tabel 2024", "Table Caption", "Tabel 1.1"),
    ("default", "Tabel 2024 Data", "Table Caption", "Tabel 1.1 Data"),
    ("default", "Table 1.1:Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("default", "Table 1.1.Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("default", "Table 1.1: Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("spec", "Grafik 1.1:Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Grafik 1.1.Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Grafik 1.1]Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Grafik 1.1: Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Grafik 1.1. Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Diagram 3D", "Image Caption", "Diagram:1.1 3D"),
    ("spec", "Grafik 2024", "Table Caption", "Grafik:1.1"),
    ("spec", "Grafik 2024 Data", "Table Caption", "Grafik:1.1 Data"),
    ("spec", "Table 1.1:Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("spec", "Table 1.1.Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("spec", "Table 1.1: Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("historical", "Tabel 1.1:Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Tabel 1.1.Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Tabel 1.1]Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Tabel 1.1: Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Tabel 1.1. Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Gambar 3D", "Image Caption", "Diagram:1.1 3D"),
    ("historical", "Tabel 2024", "Table Caption", "Grafik:1.1"),
    ("historical", "Tabel 2024 Data", "Table Caption", "Grafik:1.1 Data"),
    ("historical", "Table 1.1:Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("historical", "Table 1.1.Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
    ("historical", "Table 1.1: Data", "Table Caption", "CAPTION-PREFIX-UNKNOWN"),
)


@pytest.mark.parametrize(("source", "caption", "style", "expected"), STRUCTURAL_CASES)
def test_caption_prefix_sources_are_literal(tmp_path, source, caption, style, expected):
    specs = STRUCTURAL_SOURCE_SPECS[source]
    package = _simple_caption_document(tmp_path, caption, style=style)

    if expected == "CAPTION-PREFIX-UNKNOWN":
        with pytest.raises(CaptionError) as caught:
            renumber_captions(package, spec=specs)
        assert caught.value.code == expected
        return

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == expected


def test_historical_default_label_removed_without_number(tmp_path):
    package = _simple_caption_document(tmp_path, "Gambar 3D", style="Image Caption")
    specs = CaptionSpecs(figure=CaptionSpec(label="Grafik", separator=":"))

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Grafik:1.1 3D"


def test_historical_default_table_label_removed_without_number(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel 3D Data")
    specs = CaptionSpecs(
        figure=CaptionSpec(label="Grafik", separator=":"),
        table=CaptionSpec(label="Grafik", separator=":"),
    )

    renumber_captions(package, spec=specs)

    assert _renumbered_caption_text(package) == "Grafik:1.1 3D Data"


@pytest.mark.parametrize(
    ("caption", "style"),
    [
        ("Table2 1.1:Data", "Table Caption"),
        ("Table1.1:Data", "Table Caption"),
        ("Figure2 2.1 Data", "Image Caption"),
    ],
)
def test_rejected_label_with_suffix_fails_loud(tmp_path, caption, style):
    package = _simple_caption_document(tmp_path, caption, style=style)

    with pytest.raises(CaptionError) as caught:
        renumber_captions(package)

    assert caught.value.code == "CAPTION-PREFIX-UNKNOWN"


@pytest.mark.parametrize(
    ("caption", "style", "specs", "expected"),
    [
        (
            "Table2 1.1:Data",
            "Table Caption",
            CaptionSpecs(table=CaptionSpec(label="Table2", separator=":")),
            "Table2:1.1 Data",
        ),
        (
            "Figure2 2.1 Data",
            "Image Caption",
            CaptionSpecs(figure=CaptionSpec(label="Figure2", separator=":")),
            "Figure2:1.1 Data",
        ),
    ],
)
def test_configured_suffixed_label_wins_and_is_idempotent(
    tmp_path, caption, style, specs, expected
):
    package = _simple_caption_document(tmp_path, caption, style=style)

    first = apply_captions(package, caption_specs=specs)
    assert first.changed is True
    assert _renumbered_caption_text(package) == expected

    second = apply_captions(package, caption_specs=specs)
    assert second.changed is False
    assert _renumbered_caption_text(package) == expected


def test_old_prefix_without_separator_is_rewritten(tmp_path):
    package = _simple_caption_document(tmp_path, "Tabel1.1 Data")

    renumber_captions(package)

    assert _renumbered_caption_text(package) == "Tabel 1.1 Data"


@pytest.mark.parametrize(
    ("caption", "number", "end"),
    [
        ("Tabel 1.1:Data", "1.1", 10),
        ("Tabel 1.1.Data", "1.1", 10),
        ("Tabel 1.1]Data", "1.1", 10),
        ("Tabel 1.1: Data", "1.1", 11),
        ("Tabel 1.1. Data", "1.1", 11),
        ("Tabel 2024", "2024", 10),
        ("Tabel 2024 Data", "2024", 11),
    ],
)
def test_prefix_regex_helpers_share_parser_boundary(caption, number, end):
    specs = CaptionSpecs()

    for pattern in (caption_prefix_re(specs), historical_caption_prefix_re(specs)):
        match = pattern.match(caption)
        assert match is not None
        assert match.group("number") == number
        assert match.end() == end
