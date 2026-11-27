"""Tes pembangun reference DOCX dan pemeriksa C14N per part."""

import base64
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = ROOT / "tools" / "reference" / "build.py"
CHECK_SCRIPT = ROOT / "tools" / "reference" / "check_ref.py"
BASE_DOCX = ROOT / "tools" / "reference" / "base.docx"
REFERENCE_DOCX = ROOT / "tools" / "reference" / "reference.docx"
DATA_REFERENCE_DOCX = (
    ROOT / "src" / "autooffice" / "docx" / "data" / "formats" / "undip-msi" / "reference.docx"
)

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

REQUIRED_STYLE_IDS = frozenset(
    {
        "Normal",
        "BodyText",
        "Heading1",
        "Heading2",
        "Heading3",
        "TableCaption",
        "ImageCaption",
        "SourceCode",
        "VerbatimChar",
        "TOC1",
        "TOC2",
        "TOC3",
        "TOCHeading",
        "ListHeading",
        "TableofFigures",
        "Table",
        "TableHeader",
        "TableCell",
        "TableCellRight",
        "TableCellCenter",
        "TableLayout",
        "Figure",
        "ListParagraph",
        "Hyperlink",
        "Bibliography",
        "ForeignTerm",
        "AbstractBody",
        "AbstractKeywords",
        "CoverTitle",
        "CoverSubtitle",
        "CoverName",
        "CoverInstitution",
        "CoverCourse",
        "CoverLecturer",
        "CoverImage",
        "CoverLine",
    }
)

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""

    return f"{{{W}}}{local_name}"


def _read_xml(path: Path, part: str) -> etree._Element:
    """Baca satu part XML dari DOCX."""

    with zipfile.ZipFile(path) as archive:
        return etree.fromstring(archive.read(part))


def _styles(path: Path) -> dict[str, etree._Element]:
    """Peta ``styleId`` ke elemen ``w:style``."""

    root = _read_xml(path, "word/styles.xml")
    return {
        style.get(_tag("styleId")): style
        for style in root.findall(_tag("style"))
        if style.get(_tag("styleId")) is not None
    }


def _abstract_for_num(numbering: etree._Element, num_id: str) -> etree._Element:
    """Kembalikan ``w:abstractNum`` yang dirujuk ``w:num`` tertentu."""

    abstract_id = None
    for num in numbering.findall(_tag("num")):
        if num.get(_tag("numId")) != num_id:
            continue
        reference = num.find(_tag("abstractNumId"))
        abstract_id = None if reference is None else reference.get(_tag("val"))
    assert abstract_id is not None
    abstract = next(
        (
            item
            for item in numbering.findall(_tag("abstractNum"))
            if item.get(_tag("abstractNumId")) == abstract_id
        ),
        None,
    )
    assert abstract is not None
    return abstract


def _run(script: Path, *arguments: Path | str) -> subprocess.CompletedProcess[str]:
    """Jalankan skrip dengan interpreter tes yang sama."""

    return subprocess.run(
        [sys.executable, str(script), *(str(item) for item in arguments)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_build_twice_is_identical(tmp_path: Path) -> None:
    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"

    first_run = _run(BUILD_SCRIPT, "--out", first)
    second_run = _run(BUILD_SCRIPT, "--out", second)

    assert first_run.returncode == 0, first_run.stderr
    assert second_run.returncode == 0, second_run.stderr
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_check_ref_accepts_built_reference(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    check = _run(CHECK_SCRIPT, reference)

    assert check.returncode == 0, check.stdout + check.stderr
    assert "OK:" in check.stdout


def test_check_ref_detects_changed_spec(tmp_path: Path) -> None:
    source = BUILD_SCRIPT.read_text(encoding="utf-8")
    changed = source.replace(
        "margin_left_twips: int = 2268",
        "margin_left_twips: int = 2270",
        1,
    )
    assert changed != source
    mutated_builder = tmp_path / "build.py"
    mutated_builder.write_text(changed, encoding="utf-8", newline="\n")

    mutated = tmp_path / "mutated.docx"
    build = _run(
        mutated_builder,
        "--base",
        BASE_DOCX,
        "--out",
        mutated,
    )
    assert build.returncode == 0, build.stderr

    check = _run(CHECK_SCRIPT, mutated)

    assert check.returncode == 1, check.stdout + check.stderr
    assert "word/document.xml" in check.stdout
    assert "pgMar" in check.stdout
    assert "@w:left" in check.stdout
    assert "2268" in check.stdout
    assert "2270" in check.stdout


def test_reference_has_required_styles_and_numbering(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    styles = _styles(reference)
    assert set(styles) >= REQUIRED_STYLE_IDS

    bindings = []
    for level in (1, 2, 3):
        ppr = styles[f"Heading{level}"].find(_tag("pPr"))
        num_pr = ppr.find(_tag("numPr")) if ppr is not None else None
        num_id = num_pr.find(_tag("numId")) if num_pr is not None else None
        ilvl = num_pr.find(_tag("ilvl")) if num_pr is not None else None
        assert num_id is not None, f"Heading{level} tidak memiliki numId"
        assert ilvl is not None, f"Heading{level} tidak memiliki ilvl"
        bindings.append((num_id.get(_tag("val")), ilvl.get(_tag("val"))))

    assert len({binding[0] for binding in bindings}) == 1
    assert [binding[1] for binding in bindings] == ["0", "1", "2"]

    numbering = _read_xml(reference, "word/numbering.xml")
    abstract_id = None
    for num in numbering.findall(_tag("num")):
        if num.get(_tag("numId")) != bindings[0][0]:
            continue
        abstract_id = num.find(_tag("abstractNumId")).get(_tag("val"))
    assert abstract_id is not None
    abstract = next(
        item
        for item in numbering.findall(_tag("abstractNum"))
        if item.get(_tag("abstractNumId")) == abstract_id
    )
    levels = {level.get(_tag("ilvl")): level for level in abstract.findall(_tag("lvl"))}
    assert levels["0"].find(_tag("numFmt")).get(_tag("val")) == "upperRoman"
    assert levels["0"].find(_tag("lvlText")).get(_tag("val")) == "BAB %1"
    assert levels["1"].find(_tag("lvlText")).get(_tag("val")) == "%1.%2."
    assert levels["2"].find(_tag("lvlText")).get(_tag("val")) == "%1.%2.%3."
    for level in ("1", "2"):
        assert levels[level].find(_tag("isLgl")) is not None

    arabic_abstract = _abstract_for_num(numbering, "2")
    arabic_levels = {
        level.get(_tag("ilvl")): level for level in arabic_abstract.findall(_tag("lvl"))
    }
    assert arabic_levels["0"].find(_tag("numFmt")).get(_tag("val")) == "decimal"
    assert arabic_levels["0"].find(_tag("lvlText")).get(_tag("val")) == "%1."
    assert arabic_levels["0"].find(_tag("suff")).get(_tag("val")) == "space"
    assert arabic_levels["1"].find(_tag("lvlText")).get(_tag("val")) == "%1.%2."
    assert arabic_levels["2"].find(_tag("lvlText")).get(_tag("val")) == "%1.%2.%3."
    assert arabic_abstract.find(_tag("tmpl")).get(_tag("val")) != (
        abstract.find(_tag("tmpl")).get(_tag("val"))
    )


def test_reference_has_cover_styles_with_values(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    styles = _styles(reference)
    expected = {
        "CoverTitle": ("Normal", "28", True, "center"),
        "CoverSubtitle": ("Normal", "28", True, "center"),
        "CoverName": ("CoverLine", None, None, "center"),
        "CoverInstitution": ("Normal", "28", True, "center"),
        "CoverCourse": ("CoverLine", None, None, "center"),
        "CoverLecturer": ("CoverLine", None, None, "center"),
        "CoverImage": ("Normal", None, None, "center"),
        "CoverLine": ("Normal", "24", None, "center"),
    }
    for style_id, (based_on, size, bold, alignment) in expected.items():
        style = styles[style_id]
        assert style.get(_tag("customStyle")) == "1"
        assert style.find(_tag("basedOn")).get(_tag("val")) == based_on
        ppr = style.find(_tag("pPr"))
        assert ppr.find(_tag("jc")).get(_tag("val")) == alignment
        rpr = style.find(_tag("rPr"))
        if size is None:
            assert rpr is None
            continue
        assert rpr.find(_tag("sz")).get(_tag("val")) == size
        assert (rpr.find(_tag("b")) is not None) is bool(bold)


def test_reference_has_table_role_styles(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    styles = _styles(reference)
    expected = {
        "TableHeader": ("center", True),
        "TableCell": ("left", False),
        "TableCellRight": ("right", False),
        "TableCellCenter": ("center", False),
    }
    for style_id, (alignment, bold) in expected.items():
        style = styles[style_id]
        assert style.get(_tag("customStyle")) == "1"
        assert style.find(_tag("basedOn")).get(_tag("val")) == "Normal"
        ppr = style.find(_tag("pPr"))
        spacing = ppr.find(_tag("spacing"))
        assert tuple(spacing.get(_tag(name)) for name in ("before", "after", "line")) == (
            "36",
            "36",
            "360",
        )
        ind = ppr.find(_tag("ind"))
        assert tuple(ind.get(_tag(name)) for name in ("left", "right", "firstLine")) == (
            "0",
            "0",
            "0",
        )
        assert ppr.find(_tag("jc")).get(_tag("val")) == alignment
        rpr = style.find(_tag("rPr"))
        if bold:
            assert rpr is not None
            assert rpr.find(_tag("b")) is not None
            assert rpr.find(_tag("bCs")) is not None
        else:
            assert rpr is None


def test_reference_table_style_keeps_role_formatting_out_of_conditional_row(
    tmp_path: Path,
) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    table = _styles(reference)["Table"]
    borders = table.find(f"{_tag('tblPr')}/{_tag('tblBorders')}")
    assert borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = borders.find(_tag(side))
        assert border is not None, side
        assert border.get(_tag("sz")) == "8", side
        assert border.get(_tag("color")) == "000000", side

    first_row = table.find(_tag("tblStylePr"))
    assert first_row is not None
    assert first_row.get(_tag("type")) == "firstRow"
    assert [etree.QName(child).localname for child in first_row] == ["tcPr"]
    v_align = first_row.find(f"{_tag('tcPr')}/{_tag('vAlign')}")
    assert v_align.get(_tag("val")) == "center"


def test_reference_compact_keeps_spacing_only(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    compact = _styles(reference)["Compact"]
    ppr = compact.find(_tag("pPr"))
    assert ppr is not None
    assert [etree.QName(child).localname for child in ppr] == ["spacing"]
    assert ppr.find(_tag("jc")) is None
    assert ppr.find(_tag("ind")) is None


def test_reference_has_list_heading_style(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    styles = _styles(reference)
    assert "TableofFigures" in styles
    style = styles["ListHeading"]
    assert style.find(_tag("basedOn")).get(_tag("val")) == "TOCHeading"
    assert style.find(_tag("next")).get(_tag("val")) == "Normal"
    assert style.find(_tag("qFormat")) is not None

    ppr = style.find(_tag("pPr"))
    assert ppr is not None
    num_id = ppr.find(f"{_tag('numPr')}/{_tag('numId')}")
    assert num_id is not None
    assert num_id.get(_tag("val")) == "0"
    assert ppr.find(_tag("jc")).get(_tag("val")) == "center"
    assert ppr.find(_tag("ind")).get(_tag("firstLine")) == "0"

    rpr = style.find(_tag("rPr"))
    assert rpr is not None
    assert rpr.find(_tag("rFonts")).get(_tag("ascii")) == "Times New Roman"
    assert rpr.find(_tag("b")) is not None
    assert rpr.find(_tag("bCs")) is not None
    assert rpr.find(_tag("color")).get(_tag("val")) == "000000"
    assert rpr.find(_tag("sz")).get(_tag("val")) == "24"
    assert rpr.find(_tag("szCs")).get(_tag("val")) == "24"


def test_reference_figure_table_has_no_borders(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    figure_table = _styles(reference)["FigureTable"]
    borders = figure_table.find(f"{_tag('tblPr')}/{_tag('tblBorders')}")
    assert borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = borders.find(_tag(side))
        assert border is not None, side
        assert border.get(_tag("val")) == "nil", side
    assert figure_table.find(_tag("tblStylePr")) is None


def test_reference_has_table_layout_without_borders(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    styles = _styles(reference)
    layout = styles["TableLayout"]
    assert layout.get(_tag("type")) == "table"
    assert layout.find(_tag("basedOn")).get(_tag("val")) == "TableNormal"
    borders = layout.find(f"{_tag('tblPr')}/{_tag('tblBorders')}")
    assert borders is not None
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        assert borders.find(_tag(side)).get(_tag("val")) == "nil"
    assert layout.find(_tag("tblStylePr")) is None

    table_margins = styles["Table"].find(f"{_tag('tblPr')}/{_tag('tblCellMar')}")
    layout_margins = layout.find(f"{_tag('tblPr')}/{_tag('tblCellMar')}")
    assert etree.tostring(layout_margins) == etree.tostring(table_margins)


def test_reference_has_a4_geometry_and_three_footers(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    document = _read_xml(reference, "word/document.xml")
    sect_pr = document.find(f"{_tag('body')}/{_tag('sectPr')}")
    assert sect_pr is not None
    assert sect_pr.find(_tag("titlePg")) is not None
    page_size = sect_pr.find(_tag("pgSz"))
    assert (page_size.get(_tag("w")), page_size.get(_tag("h"))) == ("11906", "16838")
    page_margin = sect_pr.find(_tag("pgMar"))
    assert tuple(page_margin.get(_tag(side)) for side in ("top", "right", "bottom", "left")) == (
        "2268",
        "1701",
        "1701",
        "2268",
    )

    references = {
        item.get(_tag("type")): item.get(f"{{{R}}}id")
        for item in sect_pr.findall(_tag("footerReference"))
    }
    assert set(references) == {"default", "first", "even"}
    relationships = _read_xml(reference, "word/_rels/document.xml.rels")
    targets = {
        item.get("Id"): item.get("Target")
        for item in relationships
        if (item.get("Type") or "").endswith("/footer")
    }
    with zipfile.ZipFile(reference) as archive:
        for role, footer_id in references.items():
            footer = archive.read(f"word/{targets[footer_id]}").decode("utf-8")
            if role == "even":
                assert " PAGE " not in footer
            else:
                assert " PAGE " in footer


def test_committed_references_match_build(tmp_path: Path) -> None:
    built = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", built)
    assert build.returncode == 0, build.stderr

    assert REFERENCE_DOCX.read_bytes() == built.read_bytes()
    assert DATA_REFERENCE_DOCX.read_bytes() == built.read_bytes()


def test_build_comments_reference_panduan() -> None:
    source = BUILD_SCRIPT.read_text(encoding="utf-8")

    assert "panduan.md" in source
    assert "panduan-teks.md" not in source


def test_pandoc_accepts_built_reference(tmp_path: Path) -> None:
    if shutil.which("pandoc") is None:
        pytest.skip("pandoc tidak tersedia")

    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    (tmp_path / "gambar.png").write_bytes(PNG_BYTES)
    document = tmp_path / "document.md"
    document.write_text(
        "\n".join(
            (
                "# Pendahuluan",
                "",
                "## Latar Belakang",
                "",
                "Paragraf dengan **tebal**, `kode`, dan [tautan](https://example.com).",
                "",
                "| Kolom A | Kolom B |",
                "| --- | --- |",
                "| 1 | 2 |",
                "",
                ": Tabel 1.1 Contoh tabel",
                "",
                "```python",
                'print("halo")',
                "```",
                "",
                "![Gambar 1.1 Contoh gambar](gambar.png)",
                "",
                "# Metode",
                "",
                "## Prosedur",
                "",
                "Teks metode.",
                "",
            )
        ),
        encoding="utf-8",
    )
    output = tmp_path / "output.docx"
    completed = subprocess.run(
        [
            shutil.which("pandoc") or "pandoc",
            str(document),
            "--reference-doc",
            str(reference),
            "--toc",
            "--toc-depth=3",
            "--syntax-highlighting=none",
            "--output",
            str(output),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert output.is_file()
    styles = _styles(output)
    assert {"Heading1", "Heading2", "TableCaption", "ImageCaption", "SourceCode"} <= set(styles)
    document_root = _read_xml(output, "word/document.xml")
    used = {
        element.get(_tag("val"))
        for element in document_root.iter()
        if element.tag in {_tag("pStyle"), _tag("rStyle"), _tag("tblStyle")}
        and element.get(_tag("val")) is not None
    }
    assert {"Heading1", "Heading2", "TableCaption", "ImageCaption", "SourceCode"} <= used
