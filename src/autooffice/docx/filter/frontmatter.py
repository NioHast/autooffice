"""Finalisasi heading berdasarkan peran section dari metadata Pandoc.

Filter membaca rencana peran ``autooffice-roles`` yang disiapkan pipeline.
Setiap H1 mewakili satu section; marker ``section-break`` dan raw OpenXML
``w:sectPr`` hasil materialisasinya juga menutup section tanpa heading. Hanya
H1 pada section ``body`` yang di-uppercase. Bila penomoran body memakai
``BAB_ROMAN``, satu ``RawInline`` OpenXML ``<w:br/>`` disisipkan sebelum judul
agar label ``BAB`` dan judul berada pada baris berbeda. Inline code, math, dan
literal mentah tidak diubah. Transformasi bersifat idempoten.
"""

import re
from collections.abc import Mapping
from typing import Any

from . import meta

__all__ = [
    "NUMBERING_METADATA_KEY",
    "ROLES_METADATA_KEY",
    "apply",
]

ROLES_METADATA_KEY = "autooffice-roles"
NUMBERING_METADATA_KEY = "autooffice-numbering-body"
BODY_ROLE = "body"
ROMAN_CHAPTER = "BAB_ROMAN"
ARABIC_DOTTED = "ARABIC_DOTTED"
DEFAULT_NUMBERING_BODY = ROMAN_CHAPTER
NUMBERING_KEY = "numbering"
NUMBERING_BODY_KEY = "body"

_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)
_UNNUMBERED_CLASSES = frozenset({"unnumbered", "-"})
_WRAPPERS = frozenset(
    {
        "Emph",
        "SmallCaps",
        "Strikeout",
        "Strong",
        "Subscript",
        "Superscript",
        "Underline",
    }
)
_SECOND_INLINE = frozenset({"Cite", "Image", "Link", "Quoted", "Span"})


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Uppercase H1 body dan sisipkan ``w:br`` untuk penomoran ``BAB_ROMAN``."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list):
        return document
    roles = _roles(context)
    numbering = _numbering(context)
    section = 0
    for block in blocks:
        if _is_section_break(block):
            section += 1
            continue
        if not _is_level_one(block):
            continue
        role = roles[section] if section < len(roles) else BODY_ROLE
        section += 1
        if role == BODY_ROLE:
            _finalize(block, numbering)
    return document


def _roles(context: Mapping[str, object]) -> tuple[str, ...]:
    """Baca daftar peran section dari metadata; nilai kosong berarti body."""
    metadata = context.get("metadata")
    value = meta.as_text(meta.get(metadata, ROLES_METADATA_KEY)).strip()
    if not value:
        return ()
    return tuple(part.strip().casefold() for part in value.split(",") if part.strip())


def _numbering(context: Mapping[str, object]) -> str:
    """Baca format penomoran body; metadata eksplisit menang atas ``numbering``."""
    metadata = context.get("metadata")
    explicit = meta.as_text(meta.get(metadata, NUMBERING_METADATA_KEY)).strip().upper()
    if explicit in {ROMAN_CHAPTER, ARABIC_DOTTED}:
        return explicit
    nested = meta.as_map(meta.get(metadata, NUMBERING_KEY))
    value = meta.as_text(nested.get(NUMBERING_BODY_KEY)).strip().upper()
    if value in {ROMAN_CHAPTER, ARABIC_DOTTED}:
        return value
    return DEFAULT_NUMBERING_BODY


def _is_section_break(block: object) -> bool:
    """True bila blok menutup section lewat marker HTML atau raw ``w:sectPr``."""
    if not isinstance(block, Mapping) or block.get("t") != "RawBlock":
        return False
    content = block.get("c")
    if not isinstance(content, list) or len(content) < 2:
        return False
    if not isinstance(content[1], str):
        return False
    if content[0] == "html":
        return _SECTION_BREAK.fullmatch(content[1].strip()) is not None
    if content[0] == "openxml":
        return "<w:sectPr" in content[1]
    return False


def _is_level_one(block: object) -> bool:
    """True bila blok adalah ``Header`` Pandoc level satu."""
    if not isinstance(block, Mapping) or block.get("t") != "Header":
        return False
    content = block.get("c")
    return isinstance(content, list) and bool(content) and content[0] == 1


def _finalize(block: dict[str, Any], numbering: str) -> None:
    """Uppercase inline judul dan tambahkan line break bila belum ada."""
    content = block.get("c")
    if not isinstance(content, list) or len(content) < 3:
        return
    attributes = content[1]
    inlines = content[2]
    if _is_unnumbered(attributes) or not isinstance(inlines, list):
        return
    _uppercase_inlines(inlines)
    if numbering == ROMAN_CHAPTER and not _has_line_break(inlines):
        inlines.insert(0, {"t": "RawInline", "c": ["openxml", "<w:br/>"]})


def _is_unnumbered(attributes: object) -> bool:
    """True bila atribut Header memuat class ``unnumbered`` atau ``-``."""
    if not isinstance(attributes, list) or len(attributes) < 2:
        return False
    classes = attributes[1]
    if not isinstance(classes, list):
        return False
    return any(str(name).casefold() in _UNNUMBERED_CLASSES for name in classes)


def _uppercase_inlines(inlines: list[Any]) -> None:
    """Uppercase node ``Str`` tanpa menyentuh code, math, dan raw inline."""
    for node in inlines:
        if not isinstance(node, dict):
            continue
        tag = node.get("t")
        content = node.get("c")
        if tag == "Str" and isinstance(content, str):
            node["c"] = content.upper()
        elif tag in _WRAPPERS:
            _uppercase_inlines(content if isinstance(content, list) else [])
        elif tag in _SECOND_INLINE:
            _uppercase_second(node)


def _uppercase_second(node: dict[str, Any]) -> None:
    """Uppercase inline pada elemen kedua ``Link``, ``Span``, dan ``Cite``."""
    content = node.get("c")
    if isinstance(content, list) and len(content) > 1 and isinstance(content[1], list):
        _uppercase_inlines(content[1])


def _has_line_break(inlines: list[Any]) -> bool:
    """True bila inline pertama sudah berupa line break atau raw ``w:br``."""
    first = inlines[0] if inlines else None
    if not isinstance(first, dict):
        return False
    tag = first.get("t")
    if tag == "LineBreak":
        return True
    if tag != "RawInline":
        return False
    content = first.get("c")
    if not isinstance(content, list) or len(content) < 2 or content[0] != "openxml":
        return False
    text = content[1]
    return isinstance(text, str) and "<w:br" in text.replace(" ", "")
