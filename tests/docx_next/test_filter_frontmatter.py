"""Tes finalisasi heading berdasarkan peran section pada filter front matter."""

import copy
from typing import Any

from autooffice.docx_next.filter import frontmatter


def _string(text: str) -> dict[str, str]:
    """Bangun inline ``Str``."""
    return {"t": "Str", "c": text}


def _header(
    text: str,
    *,
    level: int = 1,
    classes: list[str] | None = None,
    inlines: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Bangun blok ``Header`` Pandoc dengan atribut opsional."""
    content = inlines if inlines is not None else [_string(text)]
    return {"t": "Header", "c": [level, ["", classes or [], []], content]}


def _section_break() -> dict[str, Any]:
    """Bangun ``RawBlock`` HTML untuk marker section-break."""
    return {"t": "RawBlock", "c": ["html", "<!-- section-break -->"]}


def _materialized_section_break() -> dict[str, Any]:
    """Bangun ``RawBlock`` OpenXML hasil materialisasi marker section-break."""
    return {
        "t": "RawBlock",
        "c": [
            "openxml",
            '<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/></w:sectPr></w:pPr></w:p>',
        ],
    }


def _document(*blocks: dict[str, Any]) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal."""
    return {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)}


def _context(
    roles: str | None = None,
    numbering: str | None = None,
) -> dict[str, object]:
    """Bangun konteks filter dengan metadata peran dan penomoran."""
    metadata: dict[str, object] = {}
    if roles is not None:
        metadata[frontmatter.ROLES_METADATA_KEY] = {"t": "MetaString", "c": roles}
    if numbering is not None:
        metadata[frontmatter.NUMBERING_METADATA_KEY] = {"t": "MetaString", "c": numbering}
    return {"metadata": metadata}


def _header_texts(document: dict[str, Any]) -> list[str]:
    """Ambil teks terlihat seluruh Header pada dokumen."""
    texts: list[str] = []
    for block in document["blocks"]:
        if block.get("t") != "Header":
            continue
        content = block["c"]
        texts.append("".join(node["c"] for node in content[2] if node.get("t") == "Str"))
    return texts


def test_body_heading_is_uppercased() -> None:
    document = _document(_header("Pendahuluan"))

    result = frontmatter.apply(document, _context("body"))

    assert _header_texts(result) == ["PENDAHULUAN"]


def test_front_heading_is_left_unchanged() -> None:
    document = _document(_header("Lembar Pengesahan"))

    result = frontmatter.apply(document, _context("front"))

    assert _header_texts(result) == ["Lembar Pengesahan"]


def test_only_body_role_is_uppercased_in_mixed_plan() -> None:
    document = _document(
        _header("Lembar Pengesahan"),
        _header("Pendahuluan"),
        _header("Lampiran"),
    )

    result = frontmatter.apply(document, _context("front,body,back"))

    assert _header_texts(result) == ["Lembar Pengesahan", "PENDAHULUAN", "Lampiran"]


def test_roman_chapter_body_heading_gets_openxml_break() -> None:
    document = _document(_header("Pendahuluan"))

    result = frontmatter.apply(document, _context("body", "BAB_ROMAN"))

    inlines = result["blocks"][0]["c"][2]
    assert inlines[0] == {"t": "RawInline", "c": ["openxml", "<w:br/>"]}
    assert inlines[1] == {"t": "Str", "c": "PENDAHULUAN"}


def test_arabic_dotted_body_heading_has_no_break() -> None:
    document = _document(_header("Pendahuluan"))

    result = frontmatter.apply(document, _context("body", "ARABIC_DOTTED"))

    inlines = result["blocks"][0]["c"][2]
    assert inlines == [{"t": "Str", "c": "PENDAHULUAN"}]


def test_section_break_offsets_the_role_plan() -> None:
    document = _document(
        _section_break(),
        _header("Lembar Pengesahan"),
        _header("Pendahuluan"),
    )

    result = frontmatter.apply(document, _context("cover,front,body"))

    assert _header_texts(result) == ["Lembar Pengesahan", "PENDAHULUAN"]


def test_materialized_section_break_offsets_the_role_plan() -> None:
    document = _document(
        _materialized_section_break(),
        _header("Lembar Pengesahan"),
        _header("Pendahuluan"),
    )

    result = frontmatter.apply(document, _context("cover,front,body"))

    assert _header_texts(result) == ["Lembar Pengesahan", "PENDAHULUAN"]


def test_unnumbered_body_heading_is_skipped() -> None:
    document = _document(_header("Pendahuluan", classes=["unnumbered"]))

    result = frontmatter.apply(document, _context("body", "BAB_ROMAN"))

    assert result["blocks"][0]["c"][2] == [{"t": "Str", "c": "Pendahuluan"}]


def test_inline_code_and_link_target_are_preserved() -> None:
    inlines: list[dict[str, Any]] = [
        _string("bab"),
        {"t": "Space"},
        {"t": "Code", "c": [["", [], []], "x = 1"]},
        {"t": "Space"},
        {
            "t": "Link",
            "c": [
                ["", [], []],
                [_string("tautan")],
                ["https://example.test/Path", ""],
            ],
        },
    ]
    document = _document(_header("", inlines=inlines))

    result = frontmatter.apply(document, _context("body", "ARABIC_DOTTED"))

    content = result["blocks"][0]["c"][2]
    assert content[0] == {"t": "Str", "c": "BAB"}
    assert content[2] == {"t": "Code", "c": [["", [], []], "x = 1"]}
    assert content[4]["c"][1] == [{"t": "Str", "c": "TAUTAN"}]
    assert content[4]["c"][2] == ["https://example.test/Path", ""]


def test_filter_is_idempotent() -> None:
    document = _document(_header("Pendahuluan"))
    context = _context("body", "BAB_ROMAN")
    once = frontmatter.apply(document, context)
    snapshot = copy.deepcopy(once)

    twice = frontmatter.apply(once, context)

    assert twice == snapshot
    assert len(twice["blocks"][0]["c"][2]) == 2


def test_missing_roles_defaults_to_body() -> None:
    document = _document(_header("Pendahuluan"))

    result = frontmatter.apply(document, _context())

    assert _header_texts(result) == ["PENDAHULUAN"]
