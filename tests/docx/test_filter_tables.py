"""Tes style paragraf per peran sel tabel.

Tes unit memeriksa AST filter: sel header memakai ``TableHeader``, sel body
memakai ``TableCell``, dan kolom rata kanan memakai ``TableCellRight``. Tes
integrasi memakai Pandoc untuk membuktikan filter
menghasilkan ``w:pStyle`` yang diminta, bukan format langsung, dan menjaga
style daftar tetap di luar tabel. Tes negatif memastikan reference tanpa style
peran sel gagal sebagai ``PACKAGE-VERIFY`` sebelum render.
"""

import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from autooffice.docx.engine import pipeline
from autooffice.docx.errors import PipelineError
from autooffice.docx.filter import tables

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "tools" / "reference" / "reference.docx"
PANDOC = shutil.which("pandoc")

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ALIGN_DEFAULT = {"t": "AlignDefault"}
ALIGN_LEFT = {"t": "AlignLeft"}
ALIGN_RIGHT = {"t": "AlignRight"}
ALIGN_CENTER = {"t": "AlignCenter"}


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""
    return f"{{{W}}}{local_name}"


def _inlines(text: str) -> list[dict[str, Any]]:
    """Bangun inline sederhana dari kata yang dipisah spasi."""
    result: list[dict[str, Any]] = []
    for index, word in enumerate(text.split()):
        if index:
            result.append({"t": "Space"})
        result.append({"t": "Str", "c": word})
    return result


def _cell(text: str, alignment: dict[str, Any] | None = None) -> list[Any]:
    """Bangun satu sel Pandoc berisi ``Plain``."""
    return [
        ["", [], []],
        alignment or ALIGN_DEFAULT,
        1,
        1,
        [{"t": "Plain", "c": _inlines(text)}],
    ]


def _row(*texts: str, alignments: list[dict[str, Any]] | None = None) -> list[Any]:
    """Bangun satu baris tabel dari teks sel."""
    cells = [
        _cell(text, None if alignments is None else alignments[index])
        for index, text in enumerate(texts)
    ]
    return [["", [], []], cells]


def _table(
    *rows: list[Any],
    alignments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Bangun node ``Table`` minimal dengan satu baris header."""
    columns = len(rows[0][1])
    specs = [
        [alignment, {"t": "ColWidthDefault"}]
        for alignment in (alignments or [ALIGN_DEFAULT] * columns)
    ]
    return {
        "t": "Table",
        "c": [
            ["", [], []],
            [None, []],
            specs,
            [["", [], []], [rows[0]]],
            [[["", [], []], 0, [], list(rows[1:])]],
            [["", [], []], []],
        ],
    }


def _document(*blocks: object) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal."""
    return {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)}


def _block_styles(document: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Kembalikan style paragraf header dan body dari tabel pertama."""
    table = next(
        block
        for block in document["blocks"]
        if isinstance(block, dict) and block.get("t") == "Table"
    )
    content = table["c"]
    header_rows = content[3][1]
    body_rows = content[4][0][3]
    header = [
        paragraph["c"][0][2][0][1]
        for row in header_rows
        for cell in row[1]
        for paragraph in cell[4]
    ]
    body = [
        paragraph["c"][0][2][0][1] for row in body_rows for cell in row[1] for paragraph in cell[4]
    ]
    return header, body


def test_header_and_body_cells_get_role_styles() -> None:
    document = _document(_table(_row("Kolom A", "Kolom B"), _row("satu", "dua")))

    result = tables.apply(document, {})

    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]
    styled = result["blocks"][0]["c"][3][1][0][1][0][4][0]
    assert styled["t"] == "Div"
    assert styled["c"][1][0]["t"] == "Para"


def test_body_style_follows_column_alignment() -> None:
    alignments = [ALIGN_LEFT, ALIGN_RIGHT, ALIGN_CENTER]
    document = _document(
        _table(
            _row("Kiri", "Angka", "Tengah", alignments=alignments),
            _row("satu", "12", "tiga", alignments=alignments),
            alignments=alignments,
        )
    )

    result = tables.apply(document, {})

    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCellRight", "TableCellCenter"]

    twice = tables.apply(result, {})
    assert _block_styles(twice) == (header, body)


def test_empty_cell_gets_role_style() -> None:
    alignments = [ALIGN_LEFT, ALIGN_RIGHT, ALIGN_CENTER]
    document = _document(
        _table(
            _row("Kiri", "Angka", "Tengah", alignments=alignments),
            _row("satu", "", "", alignments=alignments),
            _row("dua", "", "", alignments=alignments),
            alignments=alignments,
        )
    )

    result = tables.apply(document, {})

    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader", "TableHeader"]
    assert body == [
        "TableCell",
        "TableCellRight",
        "TableCellCenter",
        "TableCell",
        "TableCellRight",
        "TableCellCenter",
    ]
    empty_right = result["blocks"][0]["c"][4][0][3][0][1][1][4][0]
    assert empty_right["t"] == "Div"
    assert empty_right["c"][1][0]["t"] == "Para"
    assert empty_right["c"][1][0]["c"][0]["t"] == "Span"


def test_cell_alignment_is_reset_to_default() -> None:
    document = _document(
        _table(
            _row("Kolom A", alignments=[ALIGN_RIGHT]),
            _row("satu", alignments=[ALIGN_RIGHT]),
            alignments=[ALIGN_RIGHT],
        )
    )

    result = tables.apply(document, {})

    table = result["blocks"][0]["c"]
    assert table[2][0][0] == ALIGN_DEFAULT
    header_cell = table[3][1][0][1][0]
    body_cell = table[4][0][3][0][1][0]
    assert header_cell[1] == ALIGN_DEFAULT
    assert body_cell[1] == ALIGN_DEFAULT


@pytest.mark.parametrize(
    "marker_text",
    [
        "<!-- tabel-transparan -->",
        "<!-- TABEL-TRANSPARAN -->",
        "<!-- Tabel-Transparan -->",
        "  <!-- tabel-transparan -->  ",
    ],
)
def test_layout_marker_sets_table_layout_without_cell_styles(marker_text: str) -> None:
    marker = {"t": "RawBlock", "c": ["html", marker_text]}
    document = _document(marker, _table(_row("Kiri", "Kanan"), _row("satu", "dua")))

    result = tables.apply(document, {})

    table = result["blocks"][1]
    assert ["custom-style", "TableLayout"] in table["c"][0][2]
    header_cell = table["c"][3][1][0][1][0]
    assert header_cell[4][0]["t"] == "Plain"
    assert header_cell[1] == ALIGN_DEFAULT


@pytest.mark.parametrize(
    "marker_text",
    [
        "<!-- jangan pakai tabel-transparan -->",
        "<div>tabel-transparan</div>",
        "<!-- tabel-transparan tambahan -->",
    ],
)
def test_non_marker_html_keeps_content_style(marker_text: str) -> None:
    marker = {"t": "RawBlock", "c": ["html", marker_text]}
    document = _document(marker, _table(_row("Kiri", "Kanan"), _row("satu", "dua")))

    result = tables.apply(document, {})

    table = result["blocks"][1]
    assert not any(pair[0] == "custom-style" for pair in table["c"][0][2])
    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]


def test_paragraph_between_marker_and_table_breaks_marker() -> None:
    marker = {"t": "RawBlock", "c": ["html", "<!-- tabel-transparan -->"]}
    paragraph = {"t": "Para", "c": _inlines("pemisah")}
    document = _document(
        marker,
        paragraph,
        _table(_row("Kiri", "Kanan"), _row("satu", "dua")),
    )

    result = tables.apply(document, {})

    table = result["blocks"][2]
    assert not any(pair[0] == "custom-style" for pair in table["c"][0][2])
    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]


@pytest.mark.parametrize(
    "between",
    [
        pytest.param({"t": "CodeBlock", "c": [["", [], []], "kode"]}, id="fence"),
        pytest.param(
            {"t": "Para", "c": [{"t": "Code", "c": [["", [], []], "kode"]}]},
            id="inline",
        ),
        pytest.param(
            {"t": "RawBlock", "c": ["html", "<pre>\nkode\n</pre>"]},
            id="pre",
        ),
    ],
)
def test_non_marker_block_between_marker_and_table_breaks_marker(
    between: dict[str, Any],
) -> None:
    marker = {"t": "RawBlock", "c": ["html", "<!-- tabel-transparan -->"]}
    document = _document(
        marker,
        between,
        _table(_row("Kiri", "Kanan"), _row("satu", "dua")),
    )

    result = tables.apply(document, {})

    table = result["blocks"][2]
    assert not any(pair[0] == "custom-style" for pair in table["c"][0][2])
    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]


def test_inline_code_with_marker_in_paragraph_keeps_content_style() -> None:
    between = {
        "t": "Para",
        "c": [
            {"t": "Code", "c": [["", [], []], "layout"]},
            {"t": "Space", "c": []},
            {"t": "RawInline", "c": ["html", "<!-- tabel-transparan -->"]},
        ],
    }
    document = _document(between, _table(_row("Kiri", "Kanan"), _row("satu", "dua")))

    result = tables.apply(document, {})

    table = result["blocks"][1]
    assert not any(pair[0] == "custom-style" for pair in table["c"][0][2])
    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]


def test_table_without_caption_marker_keeps_content_style() -> None:
    marker = {"t": "RawBlock", "c": ["html", "<!-- tabel-tanpa-caption -->"]}
    document = _document(marker, _table(_row("Kiri", "Kanan"), _row("satu", "dua")))

    result = tables.apply(document, {})

    table = result["blocks"][1]
    assert not any(pair[0] == "custom-style" for pair in table["c"][0][2])
    header, body = _block_styles(result)
    assert header == ["TableHeader", "TableHeader"]
    assert body == ["TableCell", "TableCell"]


@pytest.mark.parametrize(
    "block",
    [
        pytest.param(
            {"t": "BulletList", "c": [[{"t": "Plain", "c": _inlines("butir")}]]},
            id="list",
        ),
        pytest.param({"t": "CodeBlock", "c": [["", [], []], "kode"]}, id="code"),
        pytest.param(
            {
                "t": "Figure",
                "c": [["", [], []], [None, []], [[{"t": "Plain", "c": _inlines("gambar")}]]],
            },
            id="figure",
        ),
    ],
)
def test_non_paragraph_cell_blocks_are_left_unstyled(block: dict[str, Any]) -> None:
    header = _row("Kanan", alignments=[ALIGN_RIGHT])
    body_cell = [["", [], []], ALIGN_RIGHT, 1, 1, [block]]
    body = [["", [], []], [body_cell]]
    document = _document(_table(header, body, alignments=[ALIGN_RIGHT]))

    result = tables.apply(document, {})

    cell = result["blocks"][0]["c"][4][0][3][0][1][0]
    assert cell[4][0]["t"] == block["t"]
    assert cell[1] == ALIGN_DEFAULT
    assert "custom-style" not in str(cell)


def test_display_math_paragraph_gets_role_style() -> None:
    math = {"t": "Math", "c": [{"t": "DisplayMath"}, "x"]}
    body_cell = [["", [], []], ALIGN_DEFAULT, 1, 1, [{"t": "Para", "c": [math]}]]
    body = [["", [], []], [body_cell]]
    document = _document(_table(_row("Rumus"), body))

    result = tables.apply(document, {})

    cell = result["blocks"][0]["c"][4][0][3][0][1][0]
    assert cell[4][0]["t"] == "Div"
    assert cell[4][0]["c"][0][2] == [["custom-style", "TableCell"]]


def test_transform_is_idempotent() -> None:
    document = _document(_table(_row("Kolom A"), _row("satu")))

    once = tables.apply(document, {})
    twice = tables.apply(once, {})

    assert _block_styles(twice) == _block_styles(once)
    styled = twice["blocks"][0]["c"][3][1][0][1][0][4][0]
    assert styled["t"] == "Div"
    assert styled["c"][1][0]["t"] == "Para"


def test_non_table_blocks_are_not_styled() -> None:
    paragraph = {"t": "Para", "c": _inlines("Teks biasa")}
    document = _document(paragraph)

    result = tables.apply(document, {})

    assert result["blocks"] == [paragraph]


def _pandoc_json(markdown: Path) -> dict[str, Any]:
    """Render Markdown menjadi AST JSON Pandoc."""
    completed = subprocess.run(
        [PANDOC or "pandoc", "-f", "markdown", "-t", "json", str(markdown)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(completed.stdout)


def _pandoc_docx(document: dict[str, Any], output: Path) -> None:
    """Render AST JSON terfilter menjadi DOCX dengan reference final."""
    subprocess.run(
        [
            PANDOC or "pandoc",
            "-f",
            "json",
            "-t",
            "docx",
            "--reference-doc",
            str(REFERENCE),
            "-o",
            str(output),
        ],
        input=json.dumps(document),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )


def _paragraph_styles(path: Path) -> list[tuple[str, str | None]]:
    """Kembalikan teks dan ``pStyle`` setiap paragraf dokumen."""
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    result: list[tuple[str, str | None]] = []
    for paragraph in document.iter(_tag("p")):
        style = paragraph.find(f"{_tag('pPr')}/{_tag('pStyle')}")
        result.append(
            (
                "".join(paragraph.itertext()).strip(),
                None if style is None else style.get(_tag("val")),
            )
        )
    return result


@pytest.mark.integration
@pytest.mark.requires_pandoc
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_pandoc_writes_role_pstyle_for_each_cell(tmp_path: Path) -> None:
    markdown = tmp_path / "tabel.md"
    markdown.write_text(
        "# Bab\n\n| Kiri | Angka | Tengah |\n| :--- | ---: | :---: |\n"
        "| satu | 12 | tiga |\n| empat |  | enam |\n| lima | 7 |  |\n",
        encoding="utf-8",
    )
    filtered = tables.apply(_pandoc_json(markdown), {})
    output = tmp_path / "tabel.docx"
    _pandoc_docx(filtered, output)

    with zipfile.ZipFile(output) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        styles = etree.fromstring(archive.read("word/styles.xml"))

    table = next(document.iter(_tag("tbl")))
    table_style = table.find(f"{_tag('tblPr')}/{_tag('tblStyle')}")
    assert table_style is not None
    assert table_style.get(_tag("val")) == "Table"
    rows = table.findall(_tag("tr"))
    assert len(rows) == 4
    assert sum(len(row.findall(_tag("tc"))) for row in rows) == 12
    for row in rows:
        cells = row.findall(_tag("tc"))
        assert len(cells) == 3
        for cell in cells:
            assert cell.findall(_tag("p")), "sel tanpa paragraf"
    expected_body = [
        ["TableCell", "TableCellRight", "TableCellCenter"],
        ["TableCell", "TableCellRight", "TableCellCenter"],
        ["TableCell", "TableCellRight", "TableCellCenter"],
    ]
    for index, row in enumerate(rows):
        for column, cell in enumerate(row.findall(_tag("tc"))):
            expected = "TableHeader" if index == 0 else expected_body[index - 1][column]
            for paragraph in cell.iter(_tag("p")):
                style = paragraph.find(f"{_tag('pPr')}/{_tag('pStyle')}")
                assert style is not None
                assert style.get(_tag("val")) == expected
                assert paragraph.find(f"{_tag('pPr')}/{_tag('jc')}") is None

    style_ids = {style.get(_tag("styleId")) for style in styles.findall(_tag("style"))}
    assert {"TableHeader", "TableCell", "TableCellRight", "TableCellCenter"} <= style_ids


@pytest.mark.integration
@pytest.mark.requires_pandoc
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_pandoc_writes_table_layout_without_borders_or_role_styles(tmp_path: Path) -> None:
    markdown = tmp_path / "layout.md"
    markdown.write_text(
        "# Bab\n\n<!-- TABEL-TRANSPARAN -->\n\n| Kiri | Kanan |\n| --- | --- |\n| satu | dua |\n",
        encoding="utf-8",
    )
    filtered = tables.apply(_pandoc_json(markdown), {})
    output = tmp_path / "layout.docx"
    _pandoc_docx(filtered, output)

    with zipfile.ZipFile(output) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        styles = etree.fromstring(archive.read("word/styles.xml"))
        document_xml = archive.read("word/document.xml").decode("utf-8")

    table = next(document.iter(_tag("tbl")))
    table_style = table.find(f"{_tag('tblPr')}/{_tag('tblStyle')}")
    assert table_style is not None
    assert table_style.get(_tag("val")) == "TableLayout"
    for cell in table.iter(_tag("tc")):
        for paragraph in cell.iter(_tag("p")):
            style = paragraph.find(f"{_tag('pPr')}/{_tag('pStyle')}")
            assert style is None or style.get(_tag("val")) not in tables.TABLE_ROLE_STYLE_IDS

    layout = next(
        style
        for style in styles.findall(_tag("style"))
        if style.get(_tag("styleId")) == "TableLayout"
    )
    borders = layout.find(f"{_tag('tblPr')}/{_tag('tblBorders')}")
    assert borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        assert borders.find(_tag(side)).get(_tag("val")) == "nil"
    assert layout.find(_tag("tblStylePr")) is None
    assert "tabel-transparan" not in document_xml


@pytest.mark.integration
@pytest.mark.requires_pandoc
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_lists_keep_their_paragraph_styles(tmp_path: Path) -> None:
    markdown = tmp_path / "daftar.md"
    markdown.write_text(
        "# Bab\n\n- butir rapat satu\n- butir rapat dua\n\n"
        "1. butir longgar satu\n\n2. butir longgar dua\n",
        encoding="utf-8",
    )
    filtered = tables.apply(_pandoc_json(markdown), {})
    output = tmp_path / "daftar.docx"
    _pandoc_docx(filtered, output)

    paragraph_styles = dict(_paragraph_styles(output))
    assert paragraph_styles["butir rapat satu"] == "Compact"
    assert paragraph_styles["butir longgar satu"] == "FirstParagraph"

    with zipfile.ZipFile(output) as archive:
        styles = etree.fromstring(archive.read("word/styles.xml"))
    compact = next(
        style for style in styles.findall(_tag("style")) if style.get(_tag("styleId")) == "Compact"
    )
    ppr = compact.find(_tag("pPr"))
    assert ppr is not None
    assert [etree.QName(child).localname for child in ppr] == ["spacing"]


def _reference_without_table_styles(source: Path, target: Path) -> None:
    """Salin reference sambil menghapus style peran sel tabel."""
    with zipfile.ZipFile(source) as archive:
        parts = {
            info.filename: archive.read(info.filename)
            for info in archive.infolist()
            if not info.is_dir()
        }
    styles = etree.fromstring(parts["word/styles.xml"])
    for style in list(styles.findall(_tag("style"))):
        if style.get(_tag("styleId")) in tables.TABLE_ROLE_STYLE_IDS:
            styles.remove(style)
    parts["word/styles.xml"] = etree.tostring(
        styles,
        encoding="UTF-8",
        xml_declaration=True,
    )
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)


class _UnusedPackage:
    """Package port yang tidak boleh dipakai bila preflight reference bekerja."""

    def open(self, path: str | Path) -> None:
        raise AssertionError(f"package dibuka: {path}")

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        raise AssertionError(f"package disimpan: {path}")

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        raise AssertionError(f"section diterapkan: {roles}")

    def apply_heading_numbering(self, num_id: int) -> None:
        raise AssertionError(f"numbering diterapkan: {num_id}")

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        raise AssertionError("package diverifikasi")


def _unexpected_runner(command: tuple[str, ...], *, env: dict[str, str] | None = None) -> object:
    """Gagalkan tes bila Pandoc sempat dijalankan."""
    raise AssertionError(f"Pandoc dijalankan: {command} {env}")


def test_reference_without_table_role_styles_fails_package_verify(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    _reference_without_table_styles(REFERENCE, reference)
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n# Bab\n\nTeks.\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineError) as error:
        pipeline.build_document(
            source,
            tmp_path / "out.docx",
            _UnusedPackage(),
            pipeline.PipelineOptions(
                reference=reference,
                runner=_unexpected_runner,
                pandoc_version="3.13",
            ),
        )

    assert error.value.code == "PACKAGE-VERIFY"
    for style_id in tables.TABLE_ROLE_STYLE_IDS:
        assert style_id in error.value.message
