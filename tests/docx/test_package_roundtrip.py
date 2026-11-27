"""Tes round-trip, simpan atomik, footnote, dan verifikasi package DOCX."""

import io
import os
import zipfile
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.package import (
    CONTENT_TYPES_PART,
    DOCUMENT_PART,
    FOOTER_CONTENT_TYPE,
    FOOTNOTES_PART,
    DocumentPackage,
    PackageOpenError,
    PackageSaveError,
    PackageVerifyError,
    add_footnote,
    add_footnote_reference,
    add_footnote_with_reference,
    footnote_ids,
    read_footnotes,
    referenced_footnote_ids,
    verify_or_raise,
    verify_package,
    verify_references,
)
from autooffice.docx.package.docx import (
    CT_NS,
    DOCUMENT_CONTENT_TYPE,
    R_NS,
    REL_NS,
    STYLES_CONTENT_TYPE,
    W_NS,
    W,
)
from autooffice.docx.package.errors import FootnoteError
from autooffice.docx.package.verify import (
    FIELD_CODE,
    FOOTER_CODE,
    FORMAT_CODE,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"

RELS_CONTENT_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
OFFICE_DOCUMENT_RELATIONSHIP = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
)
STYLES_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
FOOTER_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"


def _load_reference() -> DocumentPackage:
    """Buka reference.docx read-only sebagai bahan tes."""

    return DocumentPackage.load(REFERENCE)


def _clean_package() -> DocumentPackage:
    """Bangun DOCX kecil yang bersih dari format langsung.

    Dokumen memiliki satu section dengan footer default berisi field ``PAGE``,
    styles yang lengkap untuk style yang dirujuk, dan tanpa direct formatting.
    """

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Types xmlns="{CT_NS}">'
        f'<Default Extension="rels" ContentType="{RELS_CONTENT_TYPE}"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/{DOCUMENT_PART}" ContentType="{DOCUMENT_CONTENT_TYPE}"/>'
        f'<Override PartName="/word/styles.xml" ContentType="{STYLES_CONTENT_TYPE}"/>'
        f'<Override PartName="/word/footer1.xml" ContentType="{FOOTER_CONTENT_TYPE}"/>'
        "</Types>"
    ).encode()
    package_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId1" Type="{OFFICE_DOCUMENT_RELATIONSHIP}" '
        f'Target="{DOCUMENT_PART}"/>'
        "</Relationships>"
    ).encode()
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}"><w:body>'
        '<w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr>'
        "<w:r><w:t>Isi bersih.</w:t></w:r></w:p>"
        '<w:sectPr><w:footerReference w:type="default" r:id="rIdF1"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1417" w:bottom="1701" w:left="1417"/>'
        "</w:sectPr></w:body></w:document>"
    ).encode()
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:styles xmlns:w="{W_NS}">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="BodyText">'
        '<w:name w:val="Body Text"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Caption">'
        '<w:name w:val="Caption"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="SourceCode">'
        '<w:name w:val="Source Code"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="FootnoteText">'
        '<w:name w:val="Footnote Text"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Bibliography">'
        '<w:name w:val="Bibliography"/><w:basedOn w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="ReferenceEntry">'
        '<w:name w:val="Reference Entry"/><w:basedOn w:val="Bibliography"/></w:style>'
        '<w:style w:type="character" w:styleId="FootnoteReference">'
        '<w:name w:val="Footnote Reference"/></w:style>'
        "</w:styles>"
    ).encode()
    footer = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}"><w:p>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        "<w:r><w:t>1</w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        "</w:p></w:ftr>"
    ).encode()
    document_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rIdS" Type="{STYLES_RELATIONSHIP}" Target="styles.xml"/>'
        f'<Relationship Id="rIdF1" Type="{FOOTER_RELATIONSHIP}" Target="footer1.xml"/>'
        "</Relationships>"
    ).encode()
    parts = {
        CONTENT_TYPES_PART: content_types,
        "_rels/.rels": package_rels,
        DOCUMENT_PART: document,
        "word/styles.xml": styles,
        "word/footer1.xml": footer,
        "word/_rels/document.xml.rels": document_rels,
    }
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name in sorted(parts):
            archive.writestr(name, parts[name])
    return DocumentPackage.from_bytes(stream.getvalue(), source="<clean>")


def _body(package: DocumentPackage) -> etree._Element:
    """Body dokumen dari paket."""

    body = package.xml(DOCUMENT_PART).find(W + "body")
    assert body is not None
    return body


def _insert_before_section(body: etree._Element, element: etree._Element) -> None:
    """Sisipkan elemen sebelum ``w:sectPr`` terakhir."""

    final = body.find(W + "sectPr")
    if final is None:
        body.append(element)
        return
    body.insert(body.index(final), element)


def test_roundtrip_preserves_every_part_byte() -> None:
    package = _load_reference()
    saved = package.to_bytes()
    reloaded = DocumentPackage.from_bytes(saved)

    assert reloaded.part_names == package.part_names
    for name in package.part_names:
        assert reloaded.part_bytes(name) == package.part_bytes(name), name
    assert reloaded.to_bytes() == saved


def test_deterministic_zip_has_fixed_timestamp_and_order(tmp_path: Path) -> None:
    package = _load_reference()
    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"
    package.save(first, caption_labels={}, verify=False)
    package.save(second, caption_labels={}, verify=False)

    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        infos = archive.infolist()
        assert infos[0].filename == CONTENT_TYPES_PART
        assert [info.filename for info in infos[1:]] == sorted(info.filename for info in infos[1:])
        assert {info.date_time for info in infos} == {(1980, 1, 1, 0, 0, 0)}


def test_atomic_save_preserves_original_when_replace_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    package = _load_reference()
    target = tmp_path / "output.docx"
    package.save(target, caption_labels={}, verify=False)
    before = target.read_bytes()

    def _fail(source: object, destination: object) -> None:
        raise OSError(f"replace gagal: {source} -> {destination}")

    monkeypatch.setattr(os, "replace", _fail)
    with pytest.raises(PackageSaveError, match="PACKAGE-SAVE"):
        package.save(target, caption_labels={}, verify=False)

    assert target.read_bytes() == before
    assert not tuple(tmp_path.glob("*.tmp"))
    assert not tuple(tmp_path.glob(".*.tmp"))


def test_mutating_one_part_keeps_other_parts_identical() -> None:
    package = _load_reference()
    untouched = {
        name: package.part_bytes(name)
        for name in (
            "word/styles.xml",
            "word/footnotes.xml",
            "word/footer-right.xml",
            "docProps/custom.xml",
        )
    }
    before_document = package.part_bytes(DOCUMENT_PART)
    document = package.xml(DOCUMENT_PART)
    body = document.find(W + "body")
    assert body is not None
    paragraph = etree.Element(W + "p")
    _insert_before_section(body, paragraph)
    package.touch(DOCUMENT_PART)
    mutated_document = package.part_bytes(DOCUMENT_PART)

    reloaded = DocumentPackage.from_bytes(package.to_bytes())

    assert mutated_document != before_document
    assert reloaded.part_bytes(DOCUMENT_PART) == mutated_document
    for name, data in untouched.items():
        assert reloaded.part_bytes(name) == data


def test_invalid_zip_is_rejected_with_open_code() -> None:
    with pytest.raises(PackageOpenError) as error:
        DocumentPackage.from_bytes(b"bukan zip")

    assert error.value.code == "PACKAGE-OPEN"


def test_missing_required_part_is_rejected() -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(CONTENT_TYPES_PART, "<Types/>")
    with pytest.raises(PackageOpenError, match="PACKAGE-OPEN"):
        DocumentPackage.from_bytes(stream.getvalue())


def test_save_requires_content_type_for_new_part(tmp_path: Path) -> None:
    package = _clean_package()
    package.set_xml("word/orphan.bin", etree.Element(W + "orphan"))
    with pytest.raises(PackageSaveError, match="content type"):
        package.save(tmp_path / "orphan.docx", caption_labels={}, verify=False)


def test_save_verifies_by_default(tmp_path: Path) -> None:
    package = _clean_package()
    body = _body(package)
    _insert_before_section(body, _indented_paragraph("BodyText"))
    package.touch(DOCUMENT_PART)

    with pytest.raises(PackageVerifyError, match="PACKAGE-VERIFY"):
        package.save(tmp_path / "reference.docx", caption_labels={})


def test_verify_clean_document_has_no_violations() -> None:
    assert verify_package(_clean_package(), caption_labels={}) == ()
    verify_or_raise(_clean_package(), caption_labels={})


def test_verify_flags_forbidden_direct_formatting() -> None:
    package = _clean_package()
    body = _body(package)
    paragraph = body.find(W + "p")
    assert paragraph is not None
    properties = paragraph.find(W + "pPr")
    assert properties is not None
    etree.SubElement(properties, W + "jc").set(W + "val", "both")
    etree.SubElement(properties, W + "ind").set(W + "left", "567")
    run = paragraph.find(W + "r")
    assert run is not None
    run_properties = etree.SubElement(run, W + "rPr")
    etree.SubElement(run_properties, W + "rFonts").set(W + "ascii", "Arial")
    etree.SubElement(run_properties, W + "sz").set(W + "val", "20")
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})
    messages = " ".join(violation.message for violation in violations)

    assert violations
    assert all(violation.code == FORMAT_CODE for violation in violations)
    for tag in ("jc", "ind", "rFonts", "sz"):
        assert tag in messages


def test_verify_exempts_caption_table_and_code() -> None:
    package = _clean_package()
    body = _body(package)
    caption = etree.Element(W + "p")
    caption_properties = etree.SubElement(caption, W + "pPr")
    etree.SubElement(caption_properties, W + "pStyle").set(W + "val", "Caption")
    etree.SubElement(caption_properties, W + "jc").set(W + "val", "center")
    table = etree.Element(W + "tbl")
    row = etree.SubElement(table, W + "tr")
    cell = etree.SubElement(row, W + "tc")
    table_paragraph = etree.SubElement(cell, W + "p")
    table_properties = etree.SubElement(table_paragraph, W + "pPr")
    etree.SubElement(table_properties, W + "jc").set(W + "val", "center")
    code = etree.Element(W + "p")
    code_properties = etree.SubElement(code, W + "pPr")
    etree.SubElement(code_properties, W + "pStyle").set(W + "val", "SourceCode")
    etree.SubElement(code_properties, W + "ind").set(W + "left", "0")
    code_run = etree.SubElement(code, W + "r")
    code_run_properties = etree.SubElement(code_run, W + "rPr")
    etree.SubElement(code_run_properties, W + "rFonts").set(W + "ascii", "Consolas")
    for element in (caption, table, code):
        _insert_before_section(body, element)
    package.touch(DOCUMENT_PART)

    assert verify_package(package, caption_labels={}) == ()


def _indented_paragraph(style_id: str) -> etree._Element:
    """Paragraf dengan indentasi dan perataan langsung."""

    paragraph = etree.Element(W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    etree.SubElement(properties, W + "pStyle").set(W + "val", style_id)
    etree.SubElement(properties, W + "ind").set(W + "left", "709")
    etree.SubElement(properties, W + "jc").set(W + "val", "both")
    return paragraph


def test_verify_exempts_bibliography_indent_and_alignment() -> None:
    package = _clean_package()
    body = _body(package)
    for style_id in ("Bibliography", "ReferenceEntry"):
        _insert_before_section(body, _indented_paragraph(style_id))
    package.touch(DOCUMENT_PART)

    assert verify_package(package, caption_labels={}) == ()


def test_verify_flags_body_paragraph_indent_and_alignment() -> None:
    package = _clean_package()
    body = _body(package)
    _insert_before_section(body, _indented_paragraph("BodyText"))
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})

    assert [violation.message for violation in violations] == [
        "paragraf body 2: jc",
        "paragraf body 2: ind",
    ]


def test_verify_flags_bibliography_run_fonts_and_size() -> None:
    package = _clean_package()
    body = _body(package)
    paragraph = _indented_paragraph("Bibliography")
    properties = paragraph.find(W + "pPr")
    assert properties is not None
    paragraph_properties = etree.SubElement(properties, W + "rPr")
    etree.SubElement(paragraph_properties, W + "rFonts").set(W + "ascii", "Arial")
    run = etree.SubElement(paragraph, W + "r")
    run_properties = etree.SubElement(run, W + "rPr")
    etree.SubElement(run_properties, W + "sz").set(W + "val", "20")
    _insert_before_section(body, paragraph)
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})

    assert [violation.message for violation in violations] == [
        "paragraf body 2 (rPr paragraf): rFonts",
        "paragraf body 2 (rPr run): sz",
    ]


def test_verify_flags_missing_style_reference() -> None:
    package = _clean_package()
    body = _body(package)
    paragraph = etree.Element(W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    etree.SubElement(properties, W + "pStyle").set(W + "val", "MissingStyle")
    _insert_before_section(body, paragraph)
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})

    assert any("MissingStyle" in violation.message for violation in violations)


def test_verify_flags_section_without_default_footer() -> None:
    package = _clean_package()
    body = _body(package)
    sect_pr = body.find(W + "sectPr")
    assert sect_pr is not None
    for reference in sect_pr.findall(W + "footerReference"):
        sect_pr.remove(reference)
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})

    assert any(violation.code == FOOTER_CODE for violation in violations)


def test_verify_flags_unbalanced_field() -> None:
    package = _clean_package()
    body = _body(package)
    paragraph = etree.Element(W + "p")
    begin = etree.SubElement(paragraph, W + "r")
    etree.SubElement(begin, W + "fldChar").set(W + "fldCharType", "begin")
    _insert_before_section(body, paragraph)
    package.touch(DOCUMENT_PART)

    violations = verify_package(package, caption_labels={})

    assert any(violation.code == FIELD_CODE for violation in violations)


def test_verify_or_raise_uses_verify_code() -> None:
    package = _clean_package()
    body = _body(package)
    sect_pr = body.find(W + "sectPr")
    assert sect_pr is not None
    for reference in sect_pr.findall(W + "footerReference"):
        sect_pr.remove(reference)
    package.touch(DOCUMENT_PART)

    with pytest.raises(PackageVerifyError, match="PACKAGE-VERIFY"):
        verify_or_raise(package, caption_labels={})


def test_reference_footnotes_are_readable() -> None:
    package = _load_reference()
    notes = read_footnotes(package)

    assert {note.id for note in notes} >= {-1, 0, 31}
    assert referenced_footnote_ids(package) == (31,)


def test_add_footnote_keeps_references_consistent() -> None:
    package = _load_reference()
    body = _body(package)
    paragraph = etree.Element(W + "p")
    _insert_before_section(body, paragraph)
    note_id = add_footnote_with_reference(package, paragraph, "Catatan baru.")

    assert note_id in footnote_ids(package)
    assert note_id in referenced_footnote_ids(package)
    assert verify_references(package) == ()


def test_add_footnote_creates_missing_part_and_relationship() -> None:
    package = _clean_package()
    body = _body(package)
    paragraph = etree.Element(W + "p")
    _insert_before_section(body, paragraph)
    note_id = add_footnote(package, "Catatan pertama.")
    add_footnote_reference(package, paragraph, note_id)

    assert package.has_part(FOOTNOTES_PART)
    assert package.content_type(FOOTNOTES_PART) == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
    )
    assert any(
        relationship.type.endswith("/footnotes")
        and package.resolve_relationship(DOCUMENT_PART, relationship.id) == FOOTNOTES_PART
        for relationship in package.relationships(DOCUMENT_PART)
    )
    assert verify_package(package, caption_labels={}) == ()


def test_add_footnote_reference_rejects_unknown_id() -> None:
    package = _load_reference()
    body = _body(package)
    paragraph = etree.Element(W + "p")
    _insert_before_section(body, paragraph)

    with pytest.raises(FootnoteError, match="PACKAGE-FOOTNOTE"):
        add_footnote_reference(package, paragraph, 999)


def test_save_with_verification_writes_package(tmp_path: Path) -> None:
    package = _clean_package()
    target = tmp_path / "clean.docx"
    package.save(target, caption_labels={}, verify=True)

    reloaded = DocumentPackage.load(target)

    assert reloaded.part_names == package.part_names
    assert reloaded.to_bytes() == package.to_bytes()
