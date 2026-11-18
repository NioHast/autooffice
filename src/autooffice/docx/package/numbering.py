"""Pemilihan numbering heading pada ``reference.docx`` per dokumen.

Reference memaketkan dua definisi numbering: bab Romawi (``BAB %1``) dan
heading Arab bertitik (``%1.``). Nomor ``numId`` yang dipakai dokumen dipilih
dengan menulis ``w:numPr`` pada style ``Heading1`` sampai ``Heading3`` sebelum
paket disimpan. Definisi numbering sendiri tidak diubah; hanya referensi style
yang dipindahkan antar-``numId``.
"""

from lxml import etree

from ..numbering import HEADING_NUM_IDS
from .docx import STYLES_PART, DocumentPackage, W
from .errors import NumberingError

__all__ = [
    "NUMBERING_PART",
    "apply_heading_numbering",
    "style_heading_num_ids",
    "verify_heading_numbering",
]

NUMBERING_PART = "word/numbering.xml"
HEADING_STYLE_IDS: tuple[str, ...] = ("Heading1", "Heading2", "Heading3")
VALID_HEADING_NUM_IDS = frozenset(HEADING_NUM_IDS.values())

PPR_ORDER = (
    "pStyle",
    "keepNext",
    "keepLines",
    "pageBreakBefore",
    "framePr",
    "widowControl",
    "numPr",
    "suppressLineNumbers",
    "pBdr",
    "shd",
    "tabs",
    "suppressAutoHyphens",
    "kinsoku",
    "wordWrap",
    "overflowPunct",
    "topLinePunct",
    "autoSpaceDE",
    "autoSpaceDN",
    "bidi",
    "adjustRightInd",
    "snapToGrid",
    "spacing",
    "ind",
    "contextualSpacing",
    "mirrorIndents",
    "suppressOverlap",
    "jc",
    "textDirection",
    "textAlignment",
    "textboxTightWrap",
    "outlineLvl",
    "divId",
    "cnfStyle",
    "rPr",
    "sectPr",
    "pPrChange",
)


def _insert_ppr_child(ppr: etree._Element, child: etree._Element) -> None:
    """Sisipkan anak ``w:pPr`` menurut urutan schema ECMA-376."""

    name = etree.QName(child).localname
    if name not in PPR_ORDER:
        ppr.append(child)
        return
    target = PPR_ORDER.index(name)
    position = len(ppr)
    for index, existing in enumerate(ppr):
        existing_name = etree.QName(existing).localname
        if existing_name in PPR_ORDER and PPR_ORDER.index(existing_name) > target:
            position = index
            break
    ppr.insert(position, child)


def _numbering_num(package: DocumentPackage, num_id: int) -> etree._Element:
    """Kembalikan ``w:num`` untuk ``num_id`` atau lempar ``NumberingError``."""

    if not package.has_part(NUMBERING_PART):
        raise NumberingError(f"part {NUMBERING_PART} tidak ditemukan")
    root = package.xml(NUMBERING_PART)
    for element in root.findall(W + "num"):
        if element.get(W + "numId") == str(num_id):
            return element
    raise NumberingError(f"numId {num_id} tidak ada di {NUMBERING_PART}")


def _abstract_num(package: DocumentPackage, num_id: int) -> etree._Element:
    """Kembalikan ``w:abstractNum`` yang dirujuk ``num_id``."""

    num = _numbering_num(package, num_id)
    abstract_ref = num.find(W + "abstractNumId")
    abstract_id = abstract_ref.get(W + "val") if abstract_ref is not None else None
    if abstract_id is None:
        raise NumberingError(f"numId {num_id} tidak memiliki abstractNumId")
    root = package.xml(NUMBERING_PART)
    for element in root.findall(W + "abstractNum"):
        if element.get(W + "abstractNumId") == abstract_id:
            return element
    raise NumberingError(f"abstractNumId {abstract_id} tidak ada di {NUMBERING_PART}")


def _style(package: DocumentPackage, style_id: str) -> etree._Element:
    """Kembalikan elemen ``w:style`` untuk ``style_id``."""

    if not package.has_part(STYLES_PART):
        raise NumberingError(f"part {STYLES_PART} tidak ditemukan")
    root = package.xml(STYLES_PART)
    for element in root.findall(W + "style"):
        if element.get(W + "styleId") == style_id:
            return element
    raise NumberingError(f"style {style_id} tidak ada di {STYLES_PART}")


def _validate_reference_numbering(package: DocumentPackage, num_id: int) -> None:
    """Pastikan ``num_id`` menunjuk definisi multilevel Heading1 sampai Heading3."""

    abstract = _abstract_num(package, num_id)
    levels = {
        level.get(W + "ilvl"): level
        for level in abstract.findall(W + "lvl")
        if level.get(W + "ilvl") is not None
    }
    for index, style_id in enumerate(HEADING_STYLE_IDS):
        level = levels.get(str(index))
        if level is None:
            raise NumberingError(f"abstractNum {num_id} tidak memiliki level {index}")
        style = level.find(W + "pStyle")
        if style is None or style.get(W + "val") != style_id:
            raise NumberingError(f"level {index} pada numId {num_id} bukan untuk {style_id}")


def _set_style_num_id(style: etree._Element, level: int, num_id: int) -> None:
    """Tulis ulang ``w:numPr`` satu style heading."""

    ppr = style.find(W + "pPr")
    if ppr is None:
        raise NumberingError("style heading tidak memiliki pPr")
    num_pr = ppr.find(W + "numPr")
    if num_pr is None:
        num_pr = etree.Element(W + "numPr")
        _insert_ppr_child(ppr, num_pr)
    for child in list(num_pr):
        if isinstance(child.tag, str):
            num_pr.remove(child)
    ilvl = etree.SubElement(num_pr, W + "ilvl")
    ilvl.set(W + "val", str(level))
    num = etree.SubElement(num_pr, W + "numId")
    num.set(W + "val", str(num_id))


def apply_heading_numbering(package: DocumentPackage, num_id: int) -> None:
    """Pasang ``numId`` pilihan pada style Heading1 sampai Heading3.

    ``numId`` wajib menunjuk definisi numbering multilevel yang tersedia di
    ``reference.docx``. Setelah ditulis, nilai dibaca ulang; ketidakcocokan
    melempar :class:`NumberingError` sehingga build tidak menyimpan dokumen
    dengan numbering yang salah.
    """

    if num_id not in VALID_HEADING_NUM_IDS:
        choices = ", ".join(str(value) for value in sorted(VALID_HEADING_NUM_IDS))
        raise NumberingError(f"numId {num_id} bukan pilihan numbering heading: {choices}")
    _validate_reference_numbering(package, num_id)
    for level, style_id in enumerate(HEADING_STYLE_IDS):
        _set_style_num_id(_style(package, style_id), level, num_id)
    package.touch(STYLES_PART)
    verify_heading_numbering(package, num_id)


def style_heading_num_ids(package: DocumentPackage) -> tuple[int, ...]:
    """Baca ``numId`` pada style Heading1 sampai Heading3 berurutan."""

    values: list[int] = []
    for style_id in HEADING_STYLE_IDS:
        style = _style(package, style_id)
        ppr = style.find(W + "pPr")
        num_pr = ppr.find(W + "numPr") if ppr is not None else None
        num = num_pr.find(W + "numId") if num_pr is not None else None
        raw = num.get(W + "val") if num is not None else None
        if raw is None:
            raise NumberingError(f"style {style_id} tidak memiliki numId")
        values.append(int(raw))
    return tuple(values)


def verify_heading_numbering(package: DocumentPackage, num_id: int) -> None:
    """Pastikan seluruh style heading memakai ``numId`` yang diminta."""

    actual = style_heading_num_ids(package)
    expected = (num_id,) * len(HEADING_STYLE_IDS)
    if actual != expected:
        raise NumberingError(f"numId style Heading1-3 {actual} bukan {expected}")
