"""Tes logika pemeriksaan alat ukur tabel tanpa Word COM."""

from typing import Any

from tools.quality import measure_table_style as measure

BORDER_SIDES = ("top", "left", "bottom", "right", "insideH", "insideV")


def _borders(line_style: int, width: int, color: int) -> dict[str, dict[str, int]]:
    """Bangun border enam sisi untuk hasil pengukuran sintetis."""
    return {
        side: {"line_style": line_style, "width": width, "color": color} for side in BORDER_SIDES
    }


def _content_table(index: int = 1) -> dict[str, Any]:
    """Bangun hasil ukur tabel isi yang sesuai kontrak."""
    return {
        "index": index,
        "style": "Table",
        "is_layout": False,
        "header": {"style": "TableHeader", "alignment": 1, "bold": -1},
        "body": {"style": "TableCell", "alignment": 0, "bold": 0},
        "body_columns": [
            {"style": "TableCell", "alignment": 0},
            {"style": "TableCellRight", "alignment": 2},
            {"style": "TableCellCenter", "alignment": 1},
        ],
        "borders": _borders(1, 8, 0),
    }


def _layout_table(index: int = 2) -> dict[str, Any]:
    """Bangun hasil ukur tabel layout yang sesuai kontrak."""
    return {
        "index": index,
        "style": "TableLayout",
        "is_layout": True,
        "header": {"style": "Compact", "alignment": 3, "bold": 0},
        "body": {"style": "Compact", "alignment": 3, "bold": 0},
        "body_columns": [],
        "borders": _borders(measure.BORDER_LINE_STYLE_UNDEFINED, -1, 9999999),
    }


def test_check_accepts_content_and_layout_tables() -> None:
    result = {"tables": [_content_table(), _layout_table()]}

    assert measure._check(result) == []


def test_check_rejects_border_on_layout_table() -> None:
    layout = _layout_table()
    layout["borders"] = _borders(1, 8, 0)

    failures = measure._check({"tables": [_content_table(), layout]})

    assert failures
    assert any("tabel 2" in failure and "layout" in failure for failure in failures)


def test_check_reports_every_table() -> None:
    second = _content_table(index=2)
    second["header"] = {"style": "TableHeader", "alignment": 0, "bold": -1}

    failures = measure._check({"tables": [_content_table(), second]})

    assert any("tabel 2" in failure and "header align" in failure for failure in failures)
