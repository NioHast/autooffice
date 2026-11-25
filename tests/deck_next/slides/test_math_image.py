"""Tes render math PNG deterministik dan fallback."""

import pytest

from autooffice.deck_next.errors import DECK_SLIDES, DeckError
from autooffice.deck_next.math.image import PNG_SIGNATURE, render_math_image, render_paragraph
from autooffice.design.theme import resolve_theme

INK = resolve_theme("indigo").colors.ink


def _validate(result: object) -> None:
    assert result.png.startswith(PNG_SIGNATURE)  # type: ignore[attr-defined]
    assert result.width > 0  # type: ignore[attr-defined]
    assert result.height > 0  # type: ignore[attr-defined]


def test_render_inline_and_display_math() -> None:
    inline = render_math_image(r"Luas $x^2 + y^2 = z^2$ selesai", color=INK)
    display = render_math_image(r"$$\frac{a}{b}$$", color=INK)

    _validate(inline)
    _validate(display)
    assert inline.warning is None
    assert display.warning is None
    assert render_paragraph is render_math_image


def test_render_is_deterministic() -> None:
    first = render_math_image(r"Rumus $x^2 + 1$", color=INK)
    second = render_math_image(r"Rumus $x^2 + 1$", color=INK)

    assert first.png == second.png
    assert first.width == second.width
    assert first.height == second.height


def test_render_uses_requested_color() -> None:
    theme = resolve_theme("indigo")
    ink = theme.colors.ink
    accent = theme.colors.accent

    first = render_math_image(r"$x$", color=ink)
    second = render_math_image(r"$x$", color=accent)

    assert ink != accent
    assert first.png != second.png


def test_render_rejects_invalid_color() -> None:
    with pytest.raises(DeckError) as caught:
        render_math_image("$x$", color="bukan-warna")

    assert caught.value.code == DECK_SLIDES
    assert caught.value.path == "math.color"


def test_render_plain_text_without_math() -> None:
    result = render_math_image("Teks biasa tanpa math", color=INK)

    _validate(result)
    assert result.warning is None
    assert result.text == "Teks biasa tanpa math"


def test_render_unsupported_math_returns_warning_and_plain_image() -> None:
    result = render_math_image(r"Nilai $\unknowncommand{x}$", color=INK)

    _validate(result)
    assert result.warning is not None
    assert "$" not in result.text
    assert "unknowncommand" in result.text
