"""Tes estimasi kapasitas code dan quote, termasuk karakter lebar CJK."""

from autooffice.deck.render.capacity import (
    code_columns,
    code_overlong_lines,
    display_width,
    quote_line_count,
)


def test_display_width_counts_cjk_wide_and_fullwidth_as_two() -> None:
    assert display_width("abc") == 3
    assert display_width("漢字") == 4
    assert display_width("a漢") == 3
    assert display_width("\uff21") == 2


def test_code_columns_is_unchanged_for_ascii() -> None:
    assert code_columns(816.0, 12.0) == 113


def test_code_overlong_lines_uses_display_width_for_cjk() -> None:
    limit = code_columns(816.0, 12.0)

    assert code_overlong_lines(["漢" * (limit // 2)], 816.0, 12.0) == ()
    assert code_overlong_lines(["漢" * (limit // 2 + 1)], 816.0, 12.0) == ((0, limit + 1),)


def test_quote_line_count_wraps_by_display_width() -> None:
    assert quote_line_count(["a" * 40], 400.0, 20.0) == 1
    assert quote_line_count(["漢" * 20], 400.0, 20.0) == 1
    assert quote_line_count(["漢" * 21], 400.0, 20.0) == 2
    assert quote_line_count(["漢" * 80], 400.0, 20.0) == 4
