"""Rencana peran section dan pemetaan H1 pada AST Pandoc.

Setiap section dihitung dari ``Header`` level satu dan section break, sama
seperti finalisasi heading. Metadata ``autooffice-roles`` menyimpan satu peran
per section; H1 di luar rencana dianggap ``body``. Filter caption, persamaan,
dan daftar isi memakai pemetaan ini agar front matter dan back matter tidak
menaikkan nomor bab atau menjadi tempat daftar isi.
"""

import re
from collections.abc import Iterator, Mapping
from typing import Any

from . import meta

__all__ = [
    "BACK_ROLE",
    "BODY_ROLE",
    "ROLES_METADATA_KEY",
    "is_level_one",
    "is_section_break",
    "iter_header_roles",
    "role_plan",
]

ROLES_METADATA_KEY = "autooffice-roles"
BODY_ROLE = "body"
BACK_ROLE = "back"

_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)


def role_plan(context: Mapping[str, object]) -> tuple[str, ...]:
    """Baca daftar peran section dari metadata filter."""
    metadata = context.get("metadata")
    value = meta.as_text(meta.get(metadata, ROLES_METADATA_KEY)).strip()
    if not value:
        return ()
    return tuple(part.strip().casefold() for part in value.split(",") if part.strip())


def is_section_break(block: object) -> bool:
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


def is_level_one(block: object) -> bool:
    """True bila blok adalah ``Header`` Pandoc level satu."""
    if not isinstance(block, Mapping) or block.get("t") != "Header":
        return False
    content = block.get("c")
    return isinstance(content, list) and bool(content) and content[0] == 1


def iter_header_roles(
    blocks: list[Any],
    plan: tuple[str, ...],
) -> Iterator[tuple[int, dict[str, Any], str]]:
    """Hasilkan indeks, blok H1, dan perannya sesuai urutan section."""
    section = 0
    for index, block in enumerate(blocks):
        if is_section_break(block):
            section += 1
            continue
        if not isinstance(block, dict) or not is_level_one(block):
            continue
        role = plan[section] if section < len(plan) else BODY_ROLE
        section += 1
        yield index, block, role
