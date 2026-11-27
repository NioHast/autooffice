"""Helper marker Pandoc yang dipakai beberapa filter.

Marker layout harus berupa ``RawBlock`` HTML komentar penuh tepat sebelum
``Table``. Parser baris resmi di :mod:`autooffice.docx.validate.markers`
menjaga aturan case-insensitive dan menolak komentar yang hanya memuat
substring nama marker.
"""

from collections.abc import Mapping

from ..validate.markers import TABLE_TRANSPARENT_MARKER_NAMES, marker_name

__all__ = ["is_layout_marker"]


def is_layout_marker(block: object) -> bool:
    """True bila blok adalah ``RawBlock`` html marker ``tabel-transparan``."""
    if not isinstance(block, Mapping) or block.get("t") != "RawBlock":
        return False
    content = block.get("c")
    if not isinstance(content, list) or len(content) < 2 or content[0] != "html":
        return False
    text = content[1]
    if not isinstance(text, str):
        return False
    return marker_name(text) in TABLE_TRANSPARENT_MARKER_NAMES
