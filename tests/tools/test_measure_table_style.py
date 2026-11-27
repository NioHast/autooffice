"""Tes logika pemeriksaan alat ukur tabel tanpa Word COM."""

from typing import Any

import pytest

from tools.quality import measure_table_style as measure

BORDER_SIDES = ("top", "left", "bottom", "right", "insideH", "insideV")
CELL_SIDES = ("top", "left", "bottom", "right")


def _borders(line_style: int, width: int, color: int) -> dict[str, dict[str, int]]:
    """Bangun border enam sisi untuk hasil pengukuran sintetis."""
    return {
        side: {"line_style": line_style, "width": width, "color": color} for side in BORDER_SIDES
    }


def _cell_borders(line_style: int, width: int, color: int) -> dict[str, dict[str, int]]:
    """Bangun border empat sisi sel untuk hasil pengukuran sintetis."""
    return {side: {"line_style": line_style, "width": width, "color": color} for side in CELL_SIDES}


def _content_table(index: int = 1) -> dict[str, Any]:
    """Bangun hasil ukur tabel isi yang sesuai kontrak."""
    return {
        "index": index,
        "style": "Table",
        "is_layout": False,
        "rows": 2,
        "header": {"style": "TableHeader", "alignment": 1, "bold": -1},
        "header_columns": [
            {"style": "TableHeader", "alignment": 1, "bold": -1},
            {"style": "TableHeader", "alignment": 1, "bold": -1},
            {"style": "TableHeader", "alignment": 1, "bold": -1},
        ],
        "body": {"style": "TableCell", "alignment": 0, "bold": 0},
        "body_columns": [
            {"style": "TableCell", "alignment": 0},
            {"style": "TableCellRight", "alignment": 2},
            {"style": "TableCellCenter", "alignment": 1},
        ],
        "borders": _borders(1, 8, 0),
        "cell_borders": [
            _cell_borders(1, 8, 0),
            _cell_borders(1, 8, 0),
        ],
    }


def _layout_table(index: int = 2, style: str = "TableLayout") -> dict[str, Any]:
    """Bangun hasil ukur tabel layout yang sesuai kontrak."""
    return {
        "index": index,
        "style": style,
        "is_layout": style in measure.TABLE_LAYOUT_STYLES,
        "rows": 2,
        "header": {"style": "Compact", "alignment": 3, "bold": 0},
        "header_columns": [
            {"style": "Compact", "alignment": 3, "bold": 0},
            {"style": "Compact", "alignment": 3, "bold": 0},
        ],
        "body": {"style": "Compact", "alignment": 3, "bold": 0},
        "body_columns": [],
        "borders": _borders(measure.BORDER_LINE_STYLE_UNDEFINED, -1, 9999999),
        "cell_borders": [
            _cell_borders(measure.BORDER_LINE_STYLE_UNDEFINED, -1, 9999999),
            _cell_borders(measure.BORDER_LINE_STYLE_UNDEFINED, -1, 9999999),
        ],
    }


@pytest.mark.parametrize("style", ["TableLayout", "FigureTable"])
def test_check_accepts_content_and_layout_tables(style: str) -> None:
    result = {"tables": [_content_table(), _layout_table(style=style)]}

    assert measure._check(result) == []


def test_check_rejects_border_on_layout_table() -> None:
    layout = _layout_table()
    layout["borders"] = _borders(1, 8, 0)

    failures = measure._check({"tables": [_content_table(), layout]})

    assert failures
    assert any("tabel 2" in failure and "layout" in failure for failure in failures)


def test_check_rejects_undefined_table_border_with_mixed_cell_border() -> None:
    layout = _layout_table()
    layout["cell_borders"][0]["top"] = {"line_style": 1, "width": 8, "color": 0}

    failures = measure._check({"tables": [_content_table(), layout]})

    assert any("border sel 1 top" in failure for failure in failures)


@pytest.mark.parametrize(
    ("style", "alignment"),
    [("TableCellRight", 2), ("TableCellCenter", 1)],
)
def test_check_accepts_first_body_column_alignment_from_style(
    style: str,
    alignment: int,
) -> None:
    table = _content_table()
    table["body"] = {"style": style, "alignment": alignment, "bold": 0}

    assert measure._check({"tables": [table]}) == []


def test_check_skips_body_cell_without_role_style() -> None:
    table = _content_table()
    table["body"] = {"style": "Compact", "alignment": 3, "bold": 0}

    assert measure._check({"tables": [table]}) == []


def test_check_accepts_header_only_table() -> None:
    table = _content_table()
    table.update(
        rows=1,
        body=None,
        body_columns=[],
        header_columns=[
            {"style": "TableHeader", "alignment": 1, "bold": -1},
            {"style": "TableHeader", "alignment": 1, "bold": -1},
        ],
    )

    assert measure._check({"tables": [table]}) == []


def test_check_rejects_header_only_cell_without_role_style() -> None:
    table = _content_table()
    table.update(
        rows=1,
        body=None,
        body_columns=[],
        header_columns=[
            {"style": "TableHeader", "alignment": 1, "bold": -1},
            {"style": "TableCell", "alignment": 1, "bold": 0},
        ],
    )

    failures = measure._check({"tables": [table]})

    assert any("header kolom 2 style TableCell" in failure for failure in failures)


def test_check_reports_every_table() -> None:
    second = _content_table(index=2)
    second["header"] = {"style": "TableHeader", "alignment": 0, "bold": -1}
    second["header_columns"][0] = {"style": "TableHeader", "alignment": 0, "bold": -1}

    failures = measure._check({"tables": [_content_table(), second]})

    assert any("tabel 2" in failure and "header kolom 1 align" in failure for failure in failures)
