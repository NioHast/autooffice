"""Normalisasi urutan anak ``a:rPr`` pada part DrawingML.

Aspose menulis properti run tabel dengan ``a:latin`` sebelum ``a:solidFill``.
Urutan itu melanggar skema DrawingML, sehingga PowerPoint mengabaikan fill dan
teks header tampak hitam. Modul ini mengurutkan ulang anak properti teks sesuai
urutan ``CT_TextCharacterProperties`` tanpa menyentuh isi atau atributnya.
"""

from lxml import etree

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
TEXT_PROPERTY_TAGS = ("rPr", "defRPr", "endParaRPr")
SLIDE_PART_PATTERN = ("ppt/slides/", "ppt/notesSlides/")
TEXT_PROPERTY_ORDER: dict[str, int] = {
    "ln": 0,
    "noFill": 10,
    "solidFill": 11,
    "gradFill": 12,
    "blipFill": 13,
    "pattFill": 14,
    "grpFill": 15,
    "effectLst": 20,
    "effectDag": 21,
    "highlight": 30,
    "uLnTx": 40,
    "uLn": 41,
    "uFillTx": 50,
    "uFill": 51,
    "latin": 60,
    "ea": 61,
    "cs": 62,
    "sym": 63,
    "hlinkClick": 70,
    "hlinkMouseOver": 71,
    "rtl": 72,
    "extLst": 90,
}
UNKNOWN_RANK = 80


def _a(tag: str) -> str:
    """Tag DrawingML dengan namespace utama."""
    return f"{{{A_NS}}}{tag}"


def _rank(element: etree._Element) -> int:
    """Peringkat urutan satu anak properti teks."""
    tag = element.tag
    if not isinstance(tag, str):
        return UNKNOWN_RANK
    if not tag.startswith(f"{{{A_NS}}}"):
        return UNKNOWN_RANK
    return TEXT_PROPERTY_ORDER.get(tag.removeprefix(f"{{{A_NS}}}"), UNKNOWN_RANK)


def normalize_text_properties(root: etree._Element) -> bool:
    """Urutkan anak setiap properti teks; kembalikan True bila berubah."""
    changed = False
    for name in TEXT_PROPERTY_TAGS:
        for element in root.iter(_a(name)):
            children = list(element)
            ordered = sorted(children, key=_rank)
            if ordered == children:
                continue
            for child in children:
                element.remove(child)
            for child in ordered:
                element.append(child)
            changed = True
    return changed


def _parse(data: bytes) -> etree._Element | None:
    """Parse part XML dengan parser aman; None bila bukan XML valid."""
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        return etree.fromstring(data, parser=parser)
    except etree.LxmlError:
        return None


def normalize_part(data: bytes) -> bytes | None:
    """Normalisasi satu part slide/notes; None bila urutan sudah valid."""
    root = _parse(data)
    if root is None or not normalize_text_properties(root):
        return None
    return bytes(
        etree.tostring(
            root,
            xml_declaration=True,
            encoding="UTF-8",
            standalone=True,
        )
    )


def normalize_package_text_order(parts: dict[str, bytes]) -> None:
    """Normalisasi part slide dan notes di dalam mapping part PPTX."""
    for name, data in parts.items():
        if not name.endswith(".xml") or not name.startswith(SLIDE_PART_PATTERN):
            continue
        normalized = normalize_part(data)
        if normalized is not None:
            parts[name] = normalized


__all__ = [
    "TEXT_PROPERTY_ORDER",
    "normalize_package_text_order",
    "normalize_part",
    "normalize_text_properties",
]
