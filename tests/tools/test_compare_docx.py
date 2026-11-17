"""Tes alat pembanding dua DOCX."""

import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from tools.parity import compare_docx

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
FOOTER_TYPE = f"{REL_NS}/footer"
PACKAGE_RELS_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
DOCX_MAIN_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
DOCX_FOOTER_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    f'<Default Extension="rels" ContentType="{PACKAGE_RELS_TYPE}"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    f'<Override PartName="/word/document.xml" ContentType="{DOCX_MAIN_TYPE}"/>'
    f'<Override PartName="/word/footer1.xml" ContentType="{DOCX_FOOTER_TYPE}"/>'
    "</Types>"
)

ROOT_RELATIONSHIPS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{PACKAGE_REL_NS}">
  <Relationship Id="rId1" Type="{REL_NS}/officeDocument" Target="word/document.xml"/>
</Relationships>"""

EMPTY_RELATIONSHIPS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{PACKAGE_REL_NS}"/>"""

PARAGRAPH = '<w:p><w:pPr><w:pStyle w:val="Normal"/></w:pPr><w:r><w:t>Halo</w:t></w:r></w:p>'

CAPTION = (
    '<w:p><w:pPr><w:pStyle w:val="TableCaption"/><w:jc w:val="center"/></w:pPr>'
    "<w:r><w:t>Tabel 1 Contoh</w:t></w:r></w:p>"
)

TABLE = (
    "<w:tbl><w:tblPr><w:tblBorders>"
    '<w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
    '<w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
    '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
    '<w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
    "</w:tblBorders><w:tblCellMar>"
    '<w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
    '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
    "</w:tblCellMar></w:tblPr><w:tr><w:tc><w:tcPr><w:tcMar>"
    '<w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
    "</w:tcMar></w:tcPr><w:p><w:r><w:t>Sel</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
)


def _document(body: str, section: str) -> str:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{WORD_NS}" xmlns:r="{REL_NS}">'
        f"<w:body>{body}{section}</w:body></w:document>"
    )


def _section(
    *,
    footer_reference: str = "",
    page_size_attributes: str = 'w:w="11906" w:h="16838"',
    margin_attributes: str = (
        'w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
        'w:header="720" w:footer="720" w:gutter="0"'
    ),
) -> str:
    return (
        "<w:sectPr>"
        f"{footer_reference}"
        f"<w:pgSz {page_size_attributes}/>"
        f"<w:pgMar {margin_attributes}/>"
        '<w:pgNumType w:start="1"/><w:titlePg/>'
        "</w:sectPr>"
    )


DEFAULT_SECTION = _section()


def _footer_relationships(rel_id: str, target: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="{PACKAGE_REL_NS}">
  <Relationship Id="{rel_id}" Type="{FOOTER_TYPE}" Target="{target}"/>
</Relationships>"""


def _footer(text: str, rsid: str) -> str:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{WORD_NS}" xmlns:r="{REL_NS}">'
        f'<w:p w:rsidR="{rsid}"><w:r><w:t>{text}</w:t></w:r></w:p></w:ftr>'
    )


def _spacing_paragraph(attributes: str) -> str:
    return (
        f'<w:p><w:pPr><w:pStyle w:val="Normal"/><w:spacing {attributes}/></w:pPr>'
        "<w:r><w:t>Halo</w:t></w:r></w:p>"
    )


def _complex_field(cache: str, instruction: str = " PAGE ") -> str:
    return (
        '<w:p><w:pPr><w:pStyle w:val="Normal"/></w:pPr>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve">{instruction}</w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"<w:r><w:t>{cache}</w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
    )


def _simple_field(cache: str) -> str:
    return f'<w:p><w:fldSimple w:instr=" PAGE "><w:r><w:t>{cache}</w:t></w:r></w:fldSimple></w:p>'


def _write_parts(path: Path, parts: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            archive.writestr(name, content)
    return path


def _write_docx(
    path: Path,
    body: str,
    *,
    section: str = DEFAULT_SECTION,
    relationships: str = EMPTY_RELATIONSHIPS,
    footer: str | None = None,
    footer_part: str = "word/footer1.xml",
) -> Path:
    parts = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": ROOT_RELATIONSHIPS,
        "word/document.xml": _document(body, section),
        "word/_rels/document.xml.rels": relationships,
    }
    if footer is not None:
        parts[footer_part] = footer
    return _write_parts(path, parts)


def _read_report(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_identical_documents_exit_zero(tmp_path: Path) -> None:
    body = PARAGRAPH + CAPTION + TABLE
    old = _write_docx(tmp_path / "old.docx", body)
    new = _write_docx(tmp_path / "new.docx", body)
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 0
    report = _read_report(report_path)
    assert report["identical"] is True
    assert report["summary"]["total"] == 0
    assert report["summary"]["counts"]["old"] == {
        "paragraphs": 3,
        "sections": 1,
        "tables": 1,
        "captions": 1,
    }


def test_changed_spacing_is_detected(tmp_path: Path) -> None:
    old = _write_docx(
        tmp_path / "old.docx",
        _spacing_paragraph('w:after="120" w:before="0"'),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        _spacing_paragraph('w:after="240" w:before="0"'),
    )
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    report = _read_report(report_path)
    assert report["identical"] is False
    assert report["summary"]["differences"] == {
        "paragraphs": 1,
        "sections": 0,
        "tables": 0,
        "counts": 0,
    }
    difference = report["differences"]["paragraphs"][0]
    assert difference["field"] == "spacing"
    assert difference["old"] == {"after": "120", "before": "0"}
    assert difference["new"] == {"after": "240", "before": "0"}


def test_field_cache_difference_is_ignored(tmp_path: Path) -> None:
    old = _write_docx(
        tmp_path / "old.docx",
        _complex_field("1") + _simple_field("1"),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        _complex_field("99") + _simple_field("99"),
    )

    assert compare_docx.main([str(old), str(new)]) == 0


def test_field_instruction_difference_is_detected(tmp_path: Path) -> None:
    old = _write_docx(tmp_path / "old.docx", _complex_field("1", " PAGE "))
    new = _write_docx(tmp_path / "new.docx", _complex_field("1", " NUMPAGES "))
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    difference = _read_report(report_path)["differences"]["paragraphs"][0]
    assert difference["field"] == "fields"
    assert difference["old"] == ["PAGE"]
    assert difference["new"] == ["NUMPAGES"]


def test_rId_and_footer_part_name_difference_is_ignored(tmp_path: Path) -> None:
    old_section = _section(footer_reference='<w:footerReference w:type="default" r:id="rId2"/>')
    new_section = _section(footer_reference='<w:footerReference w:type="default" r:id="rId7"/>')
    old = _write_docx(
        tmp_path / "old.docx",
        PARAGRAPH,
        section=old_section,
        relationships=_footer_relationships("rId2", "footer1.xml"),
        footer=_footer("Halaman", "00112233"),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        PARAGRAPH,
        section=new_section,
        relationships=_footer_relationships("rId7", "footer7.xml"),
        footer=_footer("Halaman", "AABBCCDD"),
        footer_part="word/footer7.xml",
    )

    assert compare_docx.main([str(old), str(new)]) == 0


def test_attribute_order_difference_is_ignored(tmp_path: Path) -> None:
    old = _write_docx(
        tmp_path / "old.docx",
        _spacing_paragraph('w:after="120" w:before="0"'),
        section=_section(
            page_size_attributes='w:w="11906" w:h="16838"',
            margin_attributes='w:top="1440" w:left="1440"',
        ),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        _spacing_paragraph('w:before="0" w:after="120"'),
        section=_section(
            page_size_attributes='w:h="16838" w:w="11906"',
            margin_attributes='w:left="1440" w:top="1440"',
        ),
    )

    assert compare_docx.main([str(old), str(new)]) == 0


def test_table_border_change_is_detected(tmp_path: Path) -> None:
    old = _write_docx(tmp_path / "old.docx", TABLE)
    new = _write_docx(
        tmp_path / "new.docx",
        TABLE.replace('w:val="single" w:sz="4"', 'w:val="double" w:sz="4"', 1),
    )
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    difference = _read_report(report_path)["differences"]["tables"][0]
    assert difference["field"] == "borders"
    assert difference["old"]["top"]["val"] == "single"
    assert difference["new"]["top"]["val"] == "double"


def test_table_cell_margin_change_is_detected(tmp_path: Path) -> None:
    old = _write_docx(tmp_path / "old.docx", TABLE)
    new = _write_docx(
        tmp_path / "new.docx",
        TABLE.replace('w:top w:w="0" w:type="dxa"', 'w:top w:w="40" w:type="dxa"', 1),
    )
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    difference = _read_report(report_path)["differences"]["tables"][0]
    assert difference["field"] == "cellMargins"
    assert difference["old"]["top"]["w"] == "0"
    assert difference["new"]["top"]["w"] == "40"


def test_footer_content_change_is_detected(tmp_path: Path) -> None:
    section = _section(footer_reference='<w:footerReference w:type="default" r:id="rId2"/>')
    relationships = _footer_relationships("rId2", "footer1.xml")
    old = _write_docx(
        tmp_path / "old.docx",
        PARAGRAPH,
        section=section,
        relationships=relationships,
        footer=_footer("Halaman 1", "00112233"),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        PARAGRAPH,
        section=section,
        relationships=relationships,
        footer=_footer("Halaman 2", "00112233"),
    )
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    difference = _read_report(report_path)["differences"]["sections"][0]
    assert difference["field"] == "footerReference"
    assert difference["old"][0]["digest"] != difference["new"][0]["digest"]


def test_section_margin_change_is_detected(tmp_path: Path) -> None:
    old = _write_docx(
        tmp_path / "old.docx",
        PARAGRAPH,
        section=_section(margin_attributes='w:top="1440" w:left="1440"'),
    )
    new = _write_docx(
        tmp_path / "new.docx",
        PARAGRAPH,
        section=_section(margin_attributes='w:top="1200" w:left="1440"'),
    )
    report_path = tmp_path / "report.json"

    code = compare_docx.main([str(old), str(new), "--json", str(report_path)])

    assert code == 1
    difference = _read_report(report_path)["differences"]["sections"][0]
    assert difference["field"] == "pgMar"
    assert difference["old"]["top"] == "1440"
    assert difference["new"]["top"] == "1200"


def test_corrupt_docx_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "corrupt.docx"
    bad.write_bytes(b"bukan paket DOCX")

    code = compare_docx.main([str(bad), str(bad)])

    assert code == 2
    assert "error:" in capsys.readouterr().err


def test_invalid_document_xml_exits_two(tmp_path: Path) -> None:
    broken = _write_parts(
        tmp_path / "broken.docx",
        {
            "[Content_Types].xml": CONTENT_TYPES,
            "_rels/.rels": ROOT_RELATIONSHIPS,
            "word/document.xml": "<w:document",
            "word/_rels/document.xml.rels": EMPTY_RELATIONSHIPS,
        },
    )

    assert compare_docx.main([str(broken), str(broken)]) == 2
