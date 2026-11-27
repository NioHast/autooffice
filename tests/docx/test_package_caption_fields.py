"""Tes verifikasi package untuk field caption dan daftar native."""

from pathlib import Path

from lxml import etree

from autooffice.docx.package import (
    DOCUMENT_PART,
    DocumentPackage,
    read_instructions,
    verify_package,
    write_field,
)
from autooffice.docx.package.docx import W
from autooffice.docx.package.verify import FIELD_CODE

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _package() -> DocumentPackage:
    """Buka reference bersih sebagai wadah paragraf uji."""
    return DocumentPackage.load(REFERENCE)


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


def _caption(style: str, label: str, instruction: str) -> etree._Element:
    """Bangun caption dengan label literal dan field SEQ."""
    paragraph = _paragraph(style)
    _text_run(paragraph, f"{label} 2.")
    write_field(paragraph, instruction)
    _text_run(paragraph, " Data")
    return paragraph


def _violations(package: DocumentPackage) -> list[str]:
    """Pesan pelanggaran field pada package."""
    return [
        violation.message for violation in verify_package(package) if violation.code == FIELD_CODE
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
    for style, text in (("TableCaption", "Table caption."), ("ImageCaption", "Image Caption")):
        paragraph = _paragraph(style)
        _text_run(paragraph, text)
        _insert(package, paragraph)

    assert _violations(package) == []


def test_literal_caption_number_without_field_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("TableCaption")
    _text_run(paragraph, "Tabel 2.1 Data")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "nomor literal tanpa field SEQ" in violations[0]


def test_literal_equation_number_without_field_is_rejected() -> None:
    package = _package()
    paragraph = _paragraph("Equation")
    _text_run(paragraph, "(3.1)")
    _insert(package, paragraph)

    violations = _violations(package)
    assert len(violations) == 1
    assert "nomor literal tanpa field SEQ" in violations[0]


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
