"""Tes pemilihan numbering heading per dokumen pada package pass."""

from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.numbering import heading_num_id
from autooffice.docx.package import (
    NUMBERING_PART,
    STYLES_PART,
    DocumentPackage,
    NumberingError,
    apply_heading_numbering,
    style_heading_num_ids,
    verify_heading_numbering,
)
from autooffice.docx.package.docx import W

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"
HEADING_STYLES = ("Heading1", "Heading2", "Heading3")


def _load() -> DocumentPackage:
    """Buka reference.docx read-only sebagai bahan tes."""

    return DocumentPackage.load(REFERENCE)


def _style(package: DocumentPackage, style_id: str) -> etree._Element:
    """Ambil elemen ``w:style`` untuk satu style id."""

    root = package.xml(STYLES_PART)
    style = next(
        (item for item in root.findall(W + "style") if item.get(W + "styleId") == style_id),
        None,
    )
    assert style is not None
    return style


def _num_id(style: etree._Element) -> str | None:
    """Nilai ``w:numPr/w:numId`` satu style."""

    number = style.find(f"{W}pPr/{W}numPr/{W}numId")
    return None if number is None else number.get(W + "val")


def _ilvl(style: etree._Element) -> str | None:
    """Nilai ``w:numPr/w:ilvl`` satu style."""

    level = style.find(f"{W}pPr/{W}numPr/{W}ilvl")
    return None if level is None else level.get(W + "val")


def _numbering(package: DocumentPackage) -> etree._Element:
    """Pohon ``word/numbering.xml``."""

    return package.xml(NUMBERING_PART)


def _num(package: DocumentPackage, num_id: int) -> etree._Element:
    """Cari ``w:num`` berdasarkan id."""

    number = next(
        (
            item
            for item in _numbering(package).findall(W + "num")
            if item.get(W + "numId") == str(num_id)
        ),
        None,
    )
    assert number is not None
    return number


def _abstract(package: DocumentPackage, num_id: int) -> etree._Element:
    """Cari ``w:abstractNum`` yang dirujuk satu ``w:num``."""

    reference = _num(package, num_id).find(W + "abstractNumId")
    assert reference is not None
    abstract_id = reference.get(W + "val")
    abstract = next(
        (
            item
            for item in _numbering(package).findall(W + "abstractNum")
            if item.get(W + "abstractNumId") == abstract_id
        ),
        None,
    )
    assert abstract is not None
    return abstract


def _level_texts(package: DocumentPackage, num_id: int) -> list[str]:
    """Teks level 1 sampai 3 dari definisi numbering."""

    return [
        level.find(W + "lvlText").get(W + "val")
        for level in _abstract(package, num_id).findall(W + "lvl")
    ]


def test_reference_has_roman_and_arabic_definitions() -> None:
    package = _load()

    assert _level_texts(package, heading_num_id("bab_roman")) == [
        "BAB %1",
        "%1.%2.",
        "%1.%2.%3.",
    ]
    assert _level_texts(package, heading_num_id("arabic_dotted")) == [
        "%1.",
        "%1.%2.",
        "%1.%2.%3.",
    ]


def test_apply_heading_numbering_selects_arabic_definition() -> None:
    package = _load()

    apply_heading_numbering(package, heading_num_id("arabic_dotted"))

    assert style_heading_num_ids(package) == (2, 2, 2)
    assert [_ilvl(_style(package, style_id)) for style_id in HEADING_STYLES] == [
        "0",
        "1",
        "2",
    ]
    verify_heading_numbering(package, 2)

    reloaded = DocumentPackage.from_bytes(package.to_bytes())
    assert style_heading_num_ids(reloaded) == (2, 2, 2)


def test_apply_heading_numbering_is_idempotent_and_switchable() -> None:
    package = _load()

    apply_heading_numbering(package, 2)
    first = package.to_bytes()
    apply_heading_numbering(package, 2)
    assert package.to_bytes() == first

    apply_heading_numbering(package, 1)
    assert style_heading_num_ids(package) == (1, 1, 1)
    assert _num_id(_style(package, "Heading1")) == "1"


def test_apply_heading_numbering_rejects_unknown_id() -> None:
    package = _load()

    with pytest.raises(NumberingError, match="PACKAGE-NUMBERING") as error:
        apply_heading_numbering(package, 3)

    assert "1, 2" in str(error.value)


def test_apply_heading_numbering_rejects_missing_num() -> None:
    package = _load()
    root = _numbering(package)
    root.remove(_num(package, 2))
    package.touch(NUMBERING_PART)

    with pytest.raises(NumberingError, match="numId 2 tidak ada") as error:
        apply_heading_numbering(package, 2)

    assert error.value.code == "PACKAGE-NUMBERING"


def test_apply_heading_numbering_rejects_missing_abstract() -> None:
    package = _load()
    abstract = _abstract(package, 2)
    root = _numbering(package)
    root.remove(abstract)
    package.touch(NUMBERING_PART)

    with pytest.raises(NumberingError, match="abstractNumId 2 tidak ada"):
        apply_heading_numbering(package, 2)


def test_apply_heading_numbering_rejects_num_without_abstract_reference() -> None:
    package = _load()
    number = _num(package, 2)
    reference = number.find(W + "abstractNumId")
    assert reference is not None
    number.remove(reference)
    package.touch(NUMBERING_PART)

    with pytest.raises(NumberingError, match="tidak memiliki abstractNumId"):
        apply_heading_numbering(package, 2)


def test_apply_heading_numbering_requires_level_style_binding() -> None:
    package = _load()
    abstract = _abstract(package, 2)
    level = next(item for item in abstract.findall(W + "lvl") if item.get(W + "ilvl") == "1")
    style = level.find(W + "pStyle")
    assert style is not None
    style.set(W + "val", "Heading4")
    package.touch(NUMBERING_PART)

    with pytest.raises(NumberingError, match="bukan untuk Heading2"):
        apply_heading_numbering(package, 2)


def test_apply_heading_numbering_requires_all_levels() -> None:
    package = _load()
    abstract = _abstract(package, 2)
    level = next(item for item in abstract.findall(W + "lvl") if item.get(W + "ilvl") == "2")
    abstract.remove(level)
    package.touch(NUMBERING_PART)

    with pytest.raises(NumberingError, match="tidak memiliki level 2"):
        apply_heading_numbering(package, 2)


def test_apply_heading_numbering_inserts_numpr_in_schema_order() -> None:
    package = _load()
    ppr = _style(package, "Heading1").find(W + "pPr")
    assert ppr is not None
    num_pr = ppr.find(W + "numPr")
    assert num_pr is not None
    ppr.remove(num_pr)

    apply_heading_numbering(package, 2)

    ppr = _style(package, "Heading1").find(W + "pPr")
    assert ppr is not None
    children = [etree.QName(child).localname for child in ppr]
    assert children.index("numPr") < children.index("spacing")
    num_pr = ppr.find(W + "numPr")
    assert num_pr is not None
    assert [etree.QName(child).localname for child in num_pr] == ["ilvl", "numId"]


def test_apply_heading_numbering_rejects_style_without_ppr() -> None:
    package = _load()
    style = _style(package, "Heading3")
    ppr = style.find(W + "pPr")
    assert ppr is not None
    style.remove(ppr)
    package.touch(STYLES_PART)

    with pytest.raises(NumberingError, match="tidak memiliki pPr"):
        apply_heading_numbering(package, 1)


def test_style_heading_num_ids_requires_numpr() -> None:
    package = _load()
    ppr = _style(package, "Heading2").find(W + "pPr")
    assert ppr is not None
    num_pr = ppr.find(W + "numPr")
    assert num_pr is not None
    ppr.remove(num_pr)
    package.touch(STYLES_PART)

    with pytest.raises(NumberingError, match="Heading2 tidak memiliki numId"):
        style_heading_num_ids(package)


def test_verify_heading_numbering_reports_mismatch() -> None:
    package = _load()
    apply_heading_numbering(package, 2)

    with pytest.raises(NumberingError, match=r"\(2, 2, 2\) bukan \(1, 1, 1\)"):
        verify_heading_numbering(package, 1)
