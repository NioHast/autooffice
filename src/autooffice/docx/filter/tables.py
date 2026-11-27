"""Transformasi style paragraf sel tabel berdasarkan peran baris dan kolom.

Pandoc memakai satu style paragraf yang sama untuk seluruh sel tabel, sehingga
header tidak dapat dibedakan dari body. Filter ini membungkus paragraf sel
header dengan ``Div`` ``custom-style`` :data:`TABLE_HEADER_STYLE`; paragraf sel
body memakai :data:`TABLE_CELL_STYLE` atau :data:`TABLE_CELL_RIGHT_STYLE`
mengikuti perataan kolom Markdown.

Pandoc hanya memetakan ``custom-style`` menjadi ``w:pStyle`` bila ``Div``
membungkus ``Para``. Sel tabel Markdown umumnya berisi ``Plain``, jadi blok itu
diubah menjadi ``Para`` lebih dulu. Blok non-paragraf dibiarkan agar daftar,
gambar, dan persamaan di dalam sel tidak kehilangan gayanya sendiri.
"""

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from ..reference_styles import (
    TABLE_CELL_RIGHT_STYLE,
    TABLE_CELL_STYLE,
    TABLE_HEADER_STYLE,
    TABLE_ROLE_STYLE_IDS,
)

__all__ = [
    "TABLE_CELL_RIGHT_STYLE",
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
    column_styles = _column_styles(content[2], content[4], content[5])
    _reset_column_alignment(content[2])
    _style_rows(_container_rows(content[3]), TABLE_HEADER_STYLE)
    bodies = content[4]
    if isinstance(bodies, list):
        for body in bodies:
            _style_table_body(body, column_styles)
    _style_rows(_container_rows(content[5]), column_styles)
    return table


def _column_styles(specs: object, bodies: object, foot: object) -> list[str]:
    """Kembalikan style body per kolom dari ``ColSpec`` dan style yang sudah ada.

    Style yang sudah tertulis dipakai sebagai penanda agar filter idempoten:
    perataan ``ColSpec`` sudah dinormalkan pada pemanggilan pertama, tetapi
    kolom yang sebelumnya memakai ``TableCellRight`` tetap kanan.
    """
    if not isinstance(specs, list):
        return []
    styles: list[str] = []
    for spec in specs:
        alignment = spec[0] if isinstance(spec, list) and len(spec) >= 2 else None
        alignment_type = alignment.get("t") if isinstance(alignment, dict) else None
        styles.append(
            TABLE_CELL_RIGHT_STYLE if alignment_type == "AlignRight" else TABLE_CELL_STYLE
        )
    if isinstance(bodies, list):
        for body in bodies:
            if isinstance(body, list) and len(body) >= 4:
                _preserve_right_style(body[2], styles)
                _preserve_right_style(body[3], styles)
    _preserve_right_style(_container_rows(foot), styles)
    return styles


def _preserve_right_style(rows: object, styles: list[str]) -> None:
    """Tandai kolom yang sel body-nya sudah memakai ``TableCellRight``."""
    if not isinstance(rows, list):
        return
    for row in rows:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], list):
            continue
        column = 0
        for cell in row[1]:
            span = _cell_span(cell)
            if _cell_custom_style(cell) == TABLE_CELL_RIGHT_STYLE:
                for index in range(column, min(column + span, len(styles))):
                    styles[index] = TABLE_CELL_RIGHT_STYLE
            column += span


def _cell_custom_style(cell: object) -> str | None:
    """Baca ``custom-style`` dari blok pertama yang membawa style di sel."""
    if not isinstance(cell, list) or len(cell) < 5 or not isinstance(cell[4], list):
        return None
    for block in cell[4]:
        style = _block_custom_style(block)
        if style is not None:
            return style
    return None


def _block_custom_style(block: object) -> str | None:
    """Baca atribut ``custom-style`` dari satu blok ``Div``."""
    if not isinstance(block, dict) or block.get("t") != "Div":
        return None
    content = block.get("c")
    attributes = content[0] if isinstance(content, list) and content else None
    if not isinstance(attributes, list) or len(attributes) < 3:
        return None
    pairs = attributes[2]
    if not isinstance(pairs, list):
        return None
    match = next((pair for pair in pairs if _is_custom_style_pair(pair)), None)
    return None if match is None else str(match[1])


def _is_custom_style_pair(pair: object) -> bool:
    """True bila pasangan atribut Pandoc adalah ``custom-style``."""
    return isinstance(pair, list) and len(pair) == 2 and pair[0] == "custom-style"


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


def _style_table_body(body: object, column_styles: list[str]) -> None:
    """Terapkan style pada baris header antara dan baris body tabel."""
    if not isinstance(body, list) or len(body) < 4:
        return
    _style_rows(body[2], TABLE_HEADER_STYLE)
    _style_rows(body[3], column_styles)


def _style_rows(rows: object, style: str | list[str]) -> None:
    """Terapkan style pada seluruh sel di daftar baris.

    ``style`` berupa satu nama untuk header atau daftar nama per kolom untuk
    body. Sel yang membentang beberapa kolom memakai style kanan hanya bila
    seluruh kolom yang dibentang rata kanan.
    """
    if not isinstance(rows, list):
        return
    for row in rows:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], list):
            continue
        column = 0
        for cell in row[1]:
            span = _cell_span(cell)
            _style_cell(cell, _style_for_column(style, column, span))
            column += span


def _cell_span(cell: object) -> int:
    """Kembalikan jumlah kolom yang dibentang satu sel."""
    if isinstance(cell, list) and len(cell) > 3 and isinstance(cell[3], int) and cell[3] > 0:
        return cell[3]
    return 1


def _style_for_column(style: str | list[str], column: int, span: int) -> str:
    """Pilih style satu sel berdasarkan posisi dan bentang kolomnya."""
    if isinstance(style, str):
        return style
    covered = style[column : column + span]
    if span > 1:
        if covered and all(item == TABLE_CELL_RIGHT_STYLE for item in covered):
            return TABLE_CELL_RIGHT_STYLE
        return TABLE_CELL_STYLE
    return covered[0] if covered else TABLE_CELL_STYLE


def _style_cell(cell: object, style: str) -> None:
    """Bungkus paragraf di dalam satu sel dengan ``custom-style``.

    Perataan sel dari Markdown dinormalkan ke ``AlignDefault`` agar Pandoc tidak
    menulis ``w:jc`` langsung yang mengalahkan perataan style peran. Header
    selalu memakai ``TableHeader`` (center); body memakai ``TableCell`` (left)
    atau ``TableCellRight`` (right) sesuai perataan kolom.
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
