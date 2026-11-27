"""Tes verifikasi package untuk field caption dan daftar native."""

import inspect
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.package import (
    DOCUMENT_PART,
    DocumentPackage,
    read_instructions,
    verify_or_raise,
    verify_package,
    write_field,
)
from autooffice.docx.package.docx import W
from autooffice.docx.package.errors import PackageVerifyError
from autooffice.docx.package.verify import FIELD_CODE

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"
CAPTION_LABELS = {"table": "Tabel", "figure": "Gambar", "equation": "Persamaan"}
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _package() -> DocumentPackage:
    """Buka reference tanpa placeholder caption sebagai wadah paragraf uji."""
    package = DocumentPackage.load(REFERENCE)
    body = _body(package)
    for paragraph in list(body):
        if paragraph.tag != W + "p":
            continue
        style = paragraph.find(W + "pPr/" + W + "pStyle")
        if style is not None and style.get(W + "val") in {"TableCaption", "ImageCaption"}:
            body.remove(paragraph)
    package.touch(DOCUMENT_PART)
    return package


def _body(package: DocumentPackage) -> etree._Element:
    """Ambil ``w:body`` dokumen."""
    body = package.xml(DOCUMENT_PART).find(W + "body")
    assert body is not None
    return body


def _insert(package: DocumentPackage, paragraph: etree._Element) -> None:
    """Sisipkan paragraf sebelum ``w:sectPr`` terakhir."""
    body = _body(package)
    final = body.find(W + "sectPr")
    if final is None:
        body.append(paragraph)
    else:
        body.insert(body.index(final), paragraph)
    package.touch(DOCUMENT_PART)


def _text_run(paragraph: etree._Element, text: str) -> None:
    """Tambahkan run teks ke paragraf."""
    run = etree.SubElement(paragraph, W + "r")
    element = etree.SubElement(run, W + "t")
    element.set(XML_SPACE, "preserve")
    element.text = text


def _paragraph(style: str) -> etree._Element:
    """Bangun paragraf dengan style tertentu."""
    paragraph = etree.Element(W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    style_element = etree.SubElement(properties, W + "pStyle")
    style_element.set(W + "val", style)
    return paragraph


def _layout_table() -> etree._Element:
    """Bangun tabel minimal bergaya ``TableLayout``."""
    table = etree.Element(W + "tbl")
    properties = etree.SubElement(table, W + "tblPr")
    style = etree.SubElement(properties, W + "tblStyle")
    style.set(W + "val", "TableLayout")
    row = etree.SubElement(table, W + "tr")
    cell = etree.SubElement(row, W + "tc")
    paragraph = etree.SubElement(cell, W + "p")
    _text_run(paragraph, "Tata letak")
    return table


def _table_with_paragraph(paragraph: etree._Element) -> etree._Element:
    """Bangun tabel minimal yang memuat paragraf tertentu di sel."""
    table = etree.Element(W + "tbl")
    row = etree.SubElement(table, W + "tr")
    cell = etree.SubElement(row, W + "tc")
    cell.append(paragraph)
    return table


def _caption(
    style: str,
    label: str,
    instruction: str,
    *,
    cached: str = "1",
) -> etree._Element:
    """Bangun caption dengan label literal dan field SEQ bercache."""
    paragraph = _paragraph(style)
    _text_run(paragraph, f"{label} 2.")
    write_field(paragraph, instruction, cached=cached)
    _text_run(paragraph, " Data")
    return paragraph


def _violations(
    package: DocumentPackage,
    labels: dict[str, str] | None = None,
) -> list[str]:
    """Pesan pelanggaran field pada package."""
    return [
        violation.message
        for violation in verify_package(
            package,
            caption_labels=CAPTION_LABELS if labels is None else labels,
        )
        if violation.code == FIELD_CODE
    ]


def test_valid_caption_and_equation_fields_pass() -> None:
    package = _package()
    _insert(package, _caption("TableCaption", "Tabel", r"SEQ Tabel \s 1"))
    _insert(package, _caption("ImageCaption", "Gambar", r"SEQ Gambar \s 1"))
    _insert(package, _caption("Equation", "(", r"SEQ Persamaan \s 1"))

    assert _violations(package) == []


def test_cached_field_result_is_not_a_literal_number() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.")
    write_field(paragraph, r"SEQ Tabel \s 1", cached="1")
    _text_run(paragraph, " Data")
    _insert(package, paragraph)

    assert _violations(package) == []


def test_empty_caption_placeholder_is_ignored() -> None:
    package = _package()
    _insert(package, _paragraph("TableCaption"))
    _insert(package, _paragraph("ImageCaption"))

    assert _violations(package) == []


def test_numbered_caption_inside_table_cell_is_ignored() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 1.1 Logo")
    _insert(package, _table_with_paragraph(paragraph))

    assert _violations(package) == []


def test_normal_caption_is_still_checked_next_to_table_cell() -> None:
    package = _package()
    in_table = _paragraph("TableCaption")
    _text_run(in_table, "Tabel 1.1 Logo")
    _insert(package, _table_with_paragraph(in_table))
    normal = _paragraph("TableCaption")
    _text_run(normal, "Tabel 2. Data")
    _insert(package, normal)

    violations = _violations(package)
    assert len(violations) == 1
    assert "Tabel 2. Data" in violations[0]


def test_layout_table_caption_without_seq_is_ignored() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 1.1 Tata letak")
    _insert(package, paragraph)
    _insert(package, _layout_table())

    assert _violations(package) == []


def test_caption_without_seq_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2. Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_ordinary_numbered_title_is_accepted() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Siklus 2.1 Tahapan")
    _insert(package, paragraph)

    assert _violations(package) == []


def test_manual_prefix_with_colon_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("ImageCaption")
    _text_run(paragraph, "Gambar:2.1 Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_manual_prefix_without_ordinal_dot_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2 Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_empty_cached_seq_result_is_rejected() -> None:
    package = _package()
    _insert(package, _caption("TableCaption", "Tabel", r"SEQ Tabel \s 1", cached=""))

    violations = _violations(package)
    assert len(violations) == 1
    assert "tanpa cache numerik" in violations[0]


def test_non_numeric_cached_seq_result_is_rejected() -> None:
    package = _package()
    _insert(package, _caption("TableCaption", "Tabel", r"SEQ Tabel \s 1", cached="x"))

    violations = _violations(package)
    assert len(violations) == 1
    assert "tanpa cache numerik" in violations[0]


def test_two_seq_fields_are_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.")
    write_field(paragraph, r"SEQ Tabel \s 1", cached="1")
    write_field(paragraph, r"SEQ Tabel \s 1", cached="1")
    _text_run(paragraph, " Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "2 field SEQ" in violations[0]


def test_literal_number_outside_field_with_seq_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.1 Data")
    write_field(paragraph, r"SEQ Tabel \s 1", cached="1")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "nomor literal di luar field" in violations[0]


def test_literal_caption_number_without_field_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.1 Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_literal_equation_number_without_field_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("Equation")
    _text_run(paragraph, "(3.1)")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_label_must_match_seq_identifier() -> None:
    package = _package()
    _insert(package, _caption("TableCaption", "Gambar", r"SEQ Tabel \s 1"))

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak sama dengan identifier SEQ" in violations[0]


def test_seq_without_heading_reset_is_rejected() -> None:
    package = _package()
    _insert(package, _caption("TableCaption", "Tabel", r"SEQ Tabel"))

    violations = _violations(package)
    assert len(violations) == 1
    assert "tanpa reset" in violations[0]


def test_tc_inside_caption_is_rejected() -> None:
    package = _package()
    paragraph = _caption("TableCaption", "Tabel", r"SEQ Tabel \s 1")
    write_field(paragraph, 'TC "Tabel 2.1 Data" \\f "Tabel" \\l 1')
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "field TC" in violations[0]


def test_tc_without_seq_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2. Data")
    write_field(paragraph, 'TC "Tabel 2. Data" \\f "Tabel" \\l 1')
    _insert(package, paragraph)

    violations = _violations(package)
    assert any("field TC" in message for message in violations)


def test_save_requires_caption_labels_keyword() -> None:
    parameter = inspect.signature(DocumentPackage.save).parameters["caption_labels"]

    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


def test_verify_requires_caption_labels_keyword() -> None:
    for function in (verify_package, verify_or_raise):
        parameter = inspect.signature(function).parameters["caption_labels"]

        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
        assert parameter.default is inspect.Parameter.empty

    with pytest.raises(TypeError, match="caption_labels"):
        verify_package(_package())


def test_verify_rejects_manual_prefix_with_labels() -> None:
    package = _package()
    paragraph = _paragraph("ImageCaption")
    _text_run(paragraph, "Gambar:2.1 Data")
    _insert(package, paragraph)

    violations = [
        violation
        for violation in verify_package(package, caption_labels=CAPTION_LABELS)
        if violation.code == FIELD_CODE
    ]

    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0].message


def test_save_rejects_manual_prefix_with_labels(tmp_path: Path) -> None:
    package = _package()
    paragraph = _paragraph("ImageCaption")
    _text_run(paragraph, "Gambar:2.1 Data")
    _insert(package, paragraph)

    with pytest.raises(PackageVerifyError, match="tidak memuat field SEQ"):
        package.save(tmp_path / "out.docx", caption_labels=CAPTION_LABELS)


def test_save_accepts_ordinary_numbered_title(tmp_path: Path) -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Siklus 2.1 Tahapan")
    _insert(package, paragraph)
    destination = tmp_path / "out.docx"

    package.save(destination, caption_labels=CAPTION_LABELS)

    assert destination.is_file()


def test_save_custom_labels_ignore_inactive_prefix(tmp_path: Path) -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.1 Data")
    _insert(package, paragraph)
    destination = tmp_path / "out.docx"

    package.save(
        destination,
        caption_labels={"table": "Tab", "figure": "Gbr", "equation": "Pers"},
    )

    assert destination.is_file()


def test_custom_labels_reject_active_prefixes() -> None:
    labels = {"table": "Tab", "figure": "Gbr", "equation": "Pers"}
    for text in ("Tab 2.1 Data", "Tab 2 Data"):
        package = _package()
        paragraph = _paragraph("TableCaption")
        _text_run(paragraph, text)
        _insert(package, paragraph)

        violations = _violations(package, labels)
        assert len(violations) == 1
        assert "tidak memuat field SEQ" in violations[0]


def test_inactive_label_is_not_treated_as_prefix() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.1 Data")
    _insert(package, paragraph)

    violations = _violations(
        package,
        {"table": "Tab", "figure": "Gbr", "equation": "Pers"},
    )
    assert violations == []


def test_english_manual_prefix_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Table 2 Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "tidak memuat field SEQ" in violations[0]


def test_caption_list_toc_c_passes_and_toc_f_fails() -> None:
    package = _package()
    valid = _paragraph("TableofFigures")
    write_field(valid, 'TOC \\c "Tabel" \\h')
    _insert(package, valid)

    assert _violations(package) == []

    invalid = _paragraph("TableofFigures")
    write_field(invalid, 'TOC \\f "Tabel" \\h')
    _insert(package, invalid)

    violations = _violations(package)
    assert len(violations) == 1
    assert "memakai \\f yang bukan lampiran" in violations[0]


def test_appendix_toc_f_passes() -> None:
    package = _package()
    paragraph = _paragraph("TableofFigures")
    write_field(paragraph, 'TOC \\f "Appendix" \\h')
    _insert(package, paragraph)

    assert _violations(package) == []
    instructions = read_instructions(package.xml(DOCUMENT_PART))
    assert 'TOC \\f "Appendix" \\h' in instructions
