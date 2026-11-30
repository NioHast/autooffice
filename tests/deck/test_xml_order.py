"""Tes normalisasi urutan properti teks DrawingML."""

from lxml import etree

from autooffice.deck.render.xml_order import (
    normalize_package_text_order,
    normalize_part,
    normalize_text_properties,
)

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _document(run_children: str) -> bytes:
    """Bentuk part slide minimal dengan isi a:rPr yang diberikan."""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:sld xmlns:p="{P_NS}" xmlns:a="{A_NS}"><p:cSld><p:spTree><p:sp>'
        f"<p:txBody><a:p><a:r><a:rPr>{run_children}</a:rPr><a:t>A</a:t>"
        "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    ).encode()


def _paragraph_document(def_children: str, end_children: str) -> bytes:
    """Bentuk part dengan a:defRPr dan a:endParaRPr yang diberikan."""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:sld xmlns:p="{P_NS}" xmlns:a="{A_NS}"><p:cSld><p:spTree><p:sp>'
        f"<p:txBody><a:p><a:pPr><a:defRPr>{def_children}</a:defRPr></a:pPr>"
        f"<a:endParaRPr>{end_children}</a:endParaRPr></a:p>"
        "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    ).encode()


def _local_names(data: bytes, tag: str = "rPr") -> list[str]:
    """Nama lokal anak properti teks hasil normalisasi."""
    root = etree.fromstring(data)
    properties = next(root.iter(f"{{{A_NS}}}{tag}"))
    return [etree.QName(child).localname for child in properties]


def test_normalize_part_moves_fill_before_latin() -> None:
    data = _document(
        '<a:latin typeface="Arial"/><a:solidFill><a:srgbClr val="4F46E5"/></a:solidFill>'
    )

    normalized = normalize_part(data)

    assert normalized is not None
    assert _local_names(normalized) == ["solidFill", "latin"]


def test_normalize_part_leaves_valid_order_unchanged() -> None:
    data = _document(
        '<a:solidFill><a:srgbClr val="4F46E5"/></a:solidFill><a:latin typeface="Arial"/>'
    )

    assert normalize_part(data) is None


def test_normalize_part_returns_none_for_invalid_xml() -> None:
    assert normalize_part(b"<not-xml") is None


def test_normalize_text_properties_handles_def_rpr_and_end_para_rpr() -> None:
    root = etree.fromstring(f'<a:rPr xmlns:a="{A_NS}"><a:latin/><a:solidFill/></a:rPr>')
    assert normalize_text_properties(root) is True
    root = etree.fromstring(f'<a:rPr xmlns:a="{A_NS}"><a:solidFill/><a:latin/></a:rPr>')
    assert normalize_text_properties(root) is False


def test_normalize_part_reorders_def_rpr_and_end_para_rpr() -> None:
    data = _paragraph_document(
        '<a:latin typeface="Arial"/><a:solidFill><a:srgbClr val="4F46E5"/></a:solidFill>',
        '<a:latin typeface="Arial"/><a:effectLst/>',
    )

    normalized = normalize_part(data)

    assert normalized is not None
    assert _local_names(normalized, "defRPr") == ["solidFill", "latin"]
    assert _local_names(normalized, "endParaRPr") == ["effectLst", "latin"]


def test_normalize_package_rewrites_slide_and_notes_parts() -> None:
    source = _document("<a:latin/><a:solidFill/>")
    notes = _document("<a:latin/><a:solidFill/>")
    layout = b'<p:sld xmlns:p="' + P_NS.encode() + b'"><p:cSld/></p:sld>'
    parts = {
        "ppt/slides/slide1.xml": source,
        "ppt/notesSlides/notesSlide1.xml": notes,
        "ppt/slideLayouts/slideLayout1.xml": layout,
    }

    normalize_package_text_order(parts)

    assert _local_names(parts["ppt/slides/slide1.xml"]) == ["solidFill", "latin"]
    assert _local_names(parts["ppt/notesSlides/notesSlide1.xml"]) == ["solidFill", "latin"]
    assert parts["ppt/slideLayouts/slideLayout1.xml"] == layout
