"""Transformasi style paragraf sel tabel berdasarkan peran baris.

Pandoc memakai satu style paragraf yang sama untuk seluruh sel tabel, sehingga
header tidak dapat dibedakan dari body. Filter ini membungkus paragraf sel
header dengan ``Div`` ``custom-style`` :data:`TABLE_HEADER_STYLE` dan paragraf
sel body dengan :data:`TABLE_CELL_STYLE`.

Pandoc hanya memetakan ``custom-style`` menjadi ``w:pStyle`` bila ``Div``
membungkus ``Para``. Sel tabel Markdown umumnya berisi ``Plain``, jadi blok itu
diubah menjadi ``Para`` lebih dulu. Blok non-paragraf dibiarkan agar daftar,
gambar, dan persamaan di dalam sel tidak kehilangan gayanya sendiri.
"""

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from ..reference_styles import TABLE_CELL_STYLE, TABLE_HEADER_STYLE, TABLE_ROLE_STYLE_IDS

__all__ = [
    "TABLE_CELL_STYLE",
    "TABLE_HEADER_STYLE",
    "TABLE_ROLE_STYLE_IDS",
    "apply",
]


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Bungkus paragraf sel tabel dengan style peran header atau body."""
    del context
    blocks = document.get("blocks")
    if not isinstance(blocks, list):
        return document
    result: dict[str, Any] = deepcopy(document)
    result["blocks"] = _style_blocks(result["blocks"])
    return result


def _style_blocks(value: object) -> Any:
    """Telusuri blok dan terapkan style sel pada setiap node ``Table``."""
    if isinstance(value, list):
        return [_style_blocks(item) for item in value]
    if not isinstance(value, dict):
        return value
    if value.get("t") == "Table":
        return _style_table(value)
    return {key: _style_blocks(item) for key, item in value.items()}


def _style_table(table: dict[str, Any]) -> dict[str, Any]:
    """Terapkan style header dan body pada satu node ``Table``."""
    content = table.get("c")
    if not isinstance(content, list) or len(content) < 6:
        return table
    _reset_column_alignment(content[2])
    _style_rows(_container_rows(content[3]), TABLE_HEADER_STYLE)
    bodies = content[4]
    if isinstance(bodies, list):
        for body in bodies:
            _style_table_body(body)
    _style_rows(_container_rows(content[5]), TABLE_CELL_STYLE)
    return table


def _reset_column_alignment(specs: object) -> None:
    """Normalkan perataan kolom agar Pandoc tidak menulis ``w:jc`` sel."""
    if not isinstance(specs, list):
        return
    for spec in specs:
        if isinstance(spec, list) and len(spec) >= 2:
            spec[0] = {"t": "AlignDefault"}


def _container_rows(container: object) -> list[Any]:
    """Ambil daftar baris dari ``TableHead`` atau ``TableFoot`` berbentuk array."""
    if isinstance(container, list) and len(container) >= 2 and isinstance(container[1], list):
        return container[1]
    return []


def _style_table_body(body: object) -> None:
    """Terapkan style pada baris header antara dan baris body tabel."""
    if not isinstance(body, list) or len(body) < 4:
        return
    _style_rows(body[2], TABLE_HEADER_STYLE)
    _style_rows(body[3], TABLE_CELL_STYLE)


def _style_rows(rows: object, style: str) -> None:
    """Terapkan style pada seluruh sel di daftar baris."""
    if not isinstance(rows, list):
        return
    for row in rows:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], list):
            continue
        for cell in row[1]:
            _style_cell(cell, style)


def _style_cell(cell: object, style: str) -> None:
    """Bungkus paragraf di dalam satu sel dengan ``custom-style``.

    Perataan sel dari Markdown dinormalkan ke ``AlignDefault`` agar Pandoc tidak
    menulis ``w:jc`` langsung yang mengalahkan perataan style peran. Dengan
    begitu header mengikuti ``TableHeader`` (center) dan body mengikuti
    ``TableCell`` (left), termasuk kolom angka yang ditandai rata kanan.
    """
    if not isinstance(cell, list) or len(cell) < 5 or not isinstance(cell[4], list):
        return
    cell[1] = {"t": "AlignDefault"}
    cell[4] = [_style_cell_block(block, style) for block in cell[4]]


def _style_cell_block(block: object, style: str) -> Any:
    """Kembalikan blok sel dengan style paragraf peran bila berbentuk teks."""
    if not isinstance(block, dict):
        return block
    tag = block.get("t")
    if tag == "Para":
        return _styled_div(block, style)
    if tag == "Plain":
        return _styled_div({"t": "Para", "c": block.get("c", [])}, style)
    return _style_blocks(block)


def _styled_div(block: dict[str, Any], style: str) -> dict[str, Any]:
    """Bungkus satu paragraf dengan ``Div`` atribut ``custom-style``."""
    return {
        "t": "Div",
        "c": [["", [], [["custom-style", style]]], [block]],
    }
