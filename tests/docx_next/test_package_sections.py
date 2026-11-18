"""Tes peran section, ``w:pgNumType``, ``w:titlePg``, dan part footer."""

import copy
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx_next.package import (
    DOCUMENT_PART,
    FOOTER_CONTENT_TYPE,
    FOOTER_RELATIONSHIP,
    DocumentPackage,
    SectionError,
    apply_sections,
    footer_part,
    iter_sections,
    read_instructions,
)
from autooffice.docx_next.package.docx import R, W

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"


def _load_reference() -> DocumentPackage:
    """Buka reference.docx read-only."""

    return DocumentPackage.load(REFERENCE)


def _body(package: DocumentPackage) -> etree._Element:
    """Body dokumen."""

    body = package.xml(DOCUMENT_PART).find(W + "body")
    assert body is not None
    return body


def _add_sections(package: DocumentPackage, count: int) -> None:
    """Duplikasi ``w:sectPr`` akhir menjadi ``count`` section tambahan."""

    body = _body(package)
    final = body.find(W + "sectPr")
    assert final is not None
    for _ in range(count):
        paragraph = etree.Element(W + "p")
        properties = etree.SubElement(paragraph, W + "pPr")
        properties.append(copy.deepcopy(final))
        body.insert(body.index(final), paragraph)
    package.touch(DOCUMENT_PART)


def _references(sect_pr: etree._Element) -> dict[str, str]:
    """Peta jenis footer ke ``r:id``."""

    return {
        element.get(W + "type") or "default": element.get(R + "id") or ""
        for element in sect_pr.findall(W + "footerReference")
    }


def _footer_target(package: DocumentPackage, sect_pr: etree._Element, kind: str) -> str:
    """Path part footer untuk satu jenis referensi."""

    relationship_id = _references(sect_pr)[kind]
    target = package.resolve_relationship(DOCUMENT_PART, relationship_id)
    assert target is not None
    return target


def _footer_has_page(package: DocumentPackage, sect_pr: etree._Element, kind: str) -> bool:
    """True bila footer yang dirujuk memuat field PAGE."""

    target = _footer_target(package, sect_pr, kind)
    return any(
        instruction.strip().upper() == "PAGE"
        for instruction in read_instructions(package.xml(target))
    )


def _numbering(sect_pr: etree._Element) -> tuple[str | None, int | None, bool]:
    """Nilai efektif ``pgNumType`` dan ``titlePg``."""

    pg_num = sect_pr.find(W + "pgNumType")
    number_format = pg_num.get(W + "fmt") if pg_num is not None else None
    raw_start = pg_num.get(W + "start") if pg_num is not None else None
    return (
        number_format,
        int(raw_start) if raw_start is not None else None,
        sect_pr.find(W + "titlePg") is not None,
    )


def test_apply_sections_per_role_writes_numbering_and_footers() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    result = apply_sections(package, ("cover", "front", "body"))
    sections = iter_sections(package)

    assert [state.role for state in result.sections] == ["cover", "front", "body"]
    assert _numbering(sections[0].sect_pr) == (None, None, False)
    assert _numbering(sections[1].sect_pr) == ("lowerRoman", 1, False)
    assert _numbering(sections[2].sect_pr) == ("decimal", 1, True)
    assert set(_references(sections[0].sect_pr)) == {"default"}
    assert set(_references(sections[1].sect_pr)) == {"default"}
    assert set(_references(sections[2].sect_pr)) == {"default", "first"}
    assert not _footer_has_page(package, sections[0].sect_pr, "default")
    assert _footer_has_page(package, sections[1].sect_pr, "default")
    assert _footer_has_page(package, sections[2].sect_pr, "default")
    assert _footer_has_page(package, sections[2].sect_pr, "first")


def test_repeated_body_role_restarts_only_first_section() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    result = apply_sections(package, ("body", "body", "body"))
    sections = iter_sections(package)

    assert [state.number_start for state in result.sections] == [1, None, None]
    assert _numbering(sections[0].sect_pr) == ("decimal", 1, True)
    for section in sections[1:]:
        number_format, start, title_page = _numbering(section.sect_pr)
        assert number_format == "decimal"
        assert start is None
        assert title_page is True


def test_repeated_front_role_restarts_only_first_section() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    result = apply_sections(package, ("cover", "front", "front"))

    assert [state.number_start for state in result.sections] == [None, 1, None]
    assert _numbering(iter_sections(package)[1].sect_pr)[:2] == ("lowerRoman", 1)
    assert _numbering(iter_sections(package)[2].sect_pr)[:2] == ("lowerRoman", None)


def test_apply_sections_back_matter_continues_decimal_numbering() -> None:
    package = _load_reference()
    result = apply_sections(package, ("back",))
    section = iter_sections(package)[0]

    assert result.created_parts == ()
    assert _numbering(section.sect_pr) == ("decimal", None, False)
    assert _footer_has_page(package, section.sect_pr, "default")


def test_created_footer_parts_have_relationship_and_content_type() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    result = apply_sections(package, ("cover", "front", "body"))

    assert result.created_parts
    for name in result.created_parts:
        assert package.has_part(name)
        assert package.content_type(name) == FOOTER_CONTENT_TYPE
        assert package.part_bytes(name)
    relationships = [
        relationship
        for relationship in package.relationships(DOCUMENT_PART)
        if relationship.type == FOOTER_RELATIONSHIP
    ]
    assert any(
        package.resolve_relationship(DOCUMENT_PART, relationship.id) == name
        for relationship in relationships
        for name in result.created_parts
    )


def test_created_footer_parts_write_no_direct_formatting() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    result = apply_sections(package, ("cover", "front", "body"))

    for name in result.created_parts:
        root = package.xml(name)
        for tag in ("rFonts", "sz", "jc", "ind"):
            assert not list(root.iter(W + tag)), f"{name} memuat {tag}"


def test_apply_sections_is_idempotent() -> None:
    package = _load_reference()
    _add_sections(package, 2)
    first = apply_sections(package, ("cover", "front", "body"))
    first_bytes = package.to_bytes()
    second = apply_sections(package, ("cover", "front", "body"))

    assert first.created_parts
    assert second.created_parts == ()
    assert package.to_bytes() == first_bytes


def test_footer_part_helper_returns_created_part() -> None:
    package = _load_reference()
    result = apply_sections(package, ("cover",))
    section = iter_sections(package)[0]

    assert footer_part(package, _references(section.sect_pr)["default"]) in result.created_parts


def test_role_count_must_match_section_count() -> None:
    package = _load_reference()

    with pytest.raises(SectionError, match="PACKAGE-SECTPR"):
        apply_sections(package, ("cover", "front"))


def test_unknown_role_is_rejected() -> None:
    package = _load_reference()

    with pytest.raises(SectionError, match="PACKAGE-SECTPR"):
        apply_sections(package, ("appendix",))
