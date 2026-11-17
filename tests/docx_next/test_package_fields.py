"""Tes penulisan dan pembacaan field PAGE, TOC, dan SEQ."""

from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx_next.package import (
    DOCUMENT_PART,
    DocumentPackage,
    FieldError,
    field_balance_problems,
    read_fields,
    read_instructions,
    write_field,
    write_field_chunks,
    write_simple_field,
)
from autooffice.docx_next.package.docx import W

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"


def _load_reference() -> DocumentPackage:
    """Buka reference.docx read-only."""

    return DocumentPackage.load(REFERENCE)


def _new_paragraph(package: DocumentPackage) -> etree._Element:
    """Sisipkan paragraf kosong sebelum ``w:sectPr`` terakhir."""

    body = package.xml(DOCUMENT_PART).find(W + "body")
    assert body is not None
    paragraph = etree.Element(W + "p")
    final = body.find(W + "sectPr")
    if final is None:
        body.append(paragraph)
    else:
        body.insert(body.index(final), paragraph)
    package.touch(DOCUMENT_PART)
    return paragraph


def _reload(package: DocumentPackage) -> DocumentPackage:
    """Simpan ke byte lalu buka ulang tanpa menulis berkas."""

    return DocumentPackage.from_bytes(package.to_bytes())


def test_complex_fields_roundtrip_after_serialization() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)
    write_field(paragraph, "PAGE", cached="7")
    write_field_chunks(
        paragraph,
        ("TOC ", '\\o "1-3" \\h \\z \\u'),
        cached="Daftar Isi",
    )
    write_field(paragraph, "SEQ Gambar \\* ARABIC", cached="3")

    reloaded = _reload(package)
    fields = read_fields(reloaded.xml(DOCUMENT_PART))

    assert [field.instruction for field in fields] == [
        "PAGE",
        'TOC \\o "1-3" \\h \\z \\u',
        "SEQ Gambar \\* ARABIC",
    ]
    assert [field.result for field in fields] == ["7", "Daftar Isi", "3"]
    assert all(not field.simple for field in fields)


def test_simple_field_roundtrip_preserves_instruction_and_cache() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)
    write_simple_field(paragraph, "PAGE", cached="9")

    reloaded = _reload(package)
    fields = read_fields(reloaded.xml(DOCUMENT_PART))

    assert len(fields) == 1
    assert fields[0].instruction == "PAGE"
    assert fields[0].result == "9"
    assert fields[0].simple is True


def test_footer_page_field_is_readable() -> None:
    package = _load_reference()

    assert read_instructions(package.xml("word/footer1.xml")) == ("PAGE",)


def test_empty_instruction_is_rejected() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)

    with pytest.raises(FieldError, match="PACKAGE-FIELD"):
        write_field(paragraph, "   ")


def test_empty_chunks_are_rejected() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)

    with pytest.raises(FieldError, match="PACKAGE-FIELD"):
        write_field_chunks(paragraph, ("", " "))


def test_dirty_attribute_marks_field_for_update() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)
    write_field(paragraph, "PAGE", cached="1", dirty=True)

    begins = [
        element
        for element in paragraph.iter(W + "fldChar")
        if element.get(W + "fldCharType") == "begin"
    ]

    assert begins[0].get(W + "dirty") == "true"


def test_field_balance_reports_missing_end() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)
    write_field(paragraph, "PAGE", cached="1")

    assert field_balance_problems(package.xml(DOCUMENT_PART)) == ()
    ends = [
        element
        for element in paragraph.iter(W + "fldChar")
        if element.get(W + "fldCharType") == "end"
    ]
    ends[0].getparent().remove(ends[0])

    problems = field_balance_problems(package.xml(DOCUMENT_PART))

    assert any("tanpa fldChar end" in problem for problem in problems)


def test_field_balance_reports_separate_without_instruction() -> None:
    package = _load_reference()
    paragraph = _new_paragraph(package)
    begin_run = etree.SubElement(paragraph, W + "r")
    etree.SubElement(begin_run, W + "fldChar").set(W + "fldCharType", "begin")
    separate_run = etree.SubElement(paragraph, W + "r")
    etree.SubElement(separate_run, W + "fldChar").set(W + "fldCharType", "separate")
    end_run = etree.SubElement(paragraph, W + "r")
    etree.SubElement(end_run, W + "fldChar").set(W + "fldCharType", "end")

    problems = field_balance_problems(package.xml(DOCUMENT_PART))

    assert any("tanpa instruksi" in problem for problem in problems)
