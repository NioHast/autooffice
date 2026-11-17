"""Tes marker tabel transparan dan tanpa caption pada sumber Markdown."""

from autooffice.docx.stages.captions import (
    TRANSPARENT_TABLE_MARKER,
    layout_table_indexes,
    no_caption_table_indexes,
)

TABLE = "| A | B |\n|---|---|\n| 1 | 2 |\n"


def test_marker_marks_immediately_preceding_table() -> None:
    markdown = f"# BAB I\n\n{TRANSPARENT_TABLE_MARKER}\n\n{TABLE}"

    assert layout_table_indexes(markdown) == (1,)


def test_old_layout_marker_is_ignored() -> None:
    markdown = f"# BAB I\n\n<!-- layout-table -->\n\n{TABLE}"

    assert layout_table_indexes(markdown) == ()


def test_marker_without_blank_line_after_comment_still_marks_table() -> None:
    markdown = f"{TRANSPARENT_TABLE_MARKER}\n{TABLE}"

    assert layout_table_indexes(markdown) == (1,)


def test_marker_must_be_the_nearest_non_blank_line() -> None:
    markdown = f"{TRANSPARENT_TABLE_MARKER}\n\nParagraf penjelas.\n\n{TABLE}"

    assert layout_table_indexes(markdown) == ()


def test_marker_inside_fenced_code_does_not_mark_table() -> None:
    markdown = f"```\n{TRANSPARENT_TABLE_MARKER}\n\n{TABLE}```\n\n{TABLE}"

    assert layout_table_indexes(markdown) == ()


def test_marker_before_fenced_code_does_not_mark_later_table() -> None:
    markdown = f"{TRANSPARENT_TABLE_MARKER}\n\n```\nteks\n```\n\n{TABLE}"

    assert layout_table_indexes(markdown) == ()


def test_marker_does_not_cross_inline_code_paragraph() -> None:
    markdown = f"{TRANSPARENT_TABLE_MARKER}\n\n`kode`\n\n{TABLE}"

    assert layout_table_indexes(markdown) == ()


def test_marker_selects_second_table_by_ordinal() -> None:
    markdown = f"{TABLE}\n{TRANSPARENT_TABLE_MARKER}\n\n{TABLE}"

    assert layout_table_indexes(markdown) == (2,)


def test_no_marker_returns_no_layout_tables() -> None:
    assert layout_table_indexes(f"# BAB I\n\n{TABLE}") == ()


def test_no_caption_marker_selects_following_table() -> None:
    markdown = f"{TABLE}\n<!-- tabel-tanpa-caption -->\n\n{TABLE}"

    assert no_caption_table_indexes(markdown) == (2,)
    assert layout_table_indexes(markdown) == ()


def test_old_no_caption_marker_is_ignored() -> None:
    markdown = f"# BAB I\n\n<!-- table-no-caption -->\n\n{TABLE}"

    assert no_caption_table_indexes(markdown) == ()
    assert layout_table_indexes(markdown) == ()
