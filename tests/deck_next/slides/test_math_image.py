"""Tes render math PNG deterministik dan fallback."""

from autooffice.deck_next.math.image import PNG_SIGNATURE, render_math_image, render_paragraph


def _validate(result: object) -> None:
    assert result.png.startswith(PNG_SIGNATURE)  # type: ignore[attr-defined]
    assert result.width > 0  # type: ignore[attr-defined]
    assert result.height > 0  # type: ignore[attr-defined]


def test_render_inline_and_display_math() -> None:
    inline = render_math_image(r"Luas $x^2 + y^2 = z^2$ selesai")
    display = render_math_image(r"$$\frac{a}{b}$$")

    _validate(inline)
    _validate(display)
    assert inline.warning is None
    assert display.warning is None
    assert render_paragraph is render_math_image


def test_render_is_deterministic() -> None:
    first = render_math_image(r"Rumus $x^2 + 1$")
    second = render_math_image(r"Rumus $x^2 + 1$")

    assert first.png == second.png
    assert first.width == second.width
    assert first.height == second.height


def test_render_plain_text_without_math() -> None:
    result = render_math_image("Teks biasa tanpa math")

    _validate(result)
    assert result.warning is None
    assert result.text == "Teks biasa tanpa math"


def test_render_unsupported_math_returns_warning_and_plain_image() -> None:
    result = render_math_image(r"Nilai $\unknowncommand{x}$")

    _validate(result)
    assert result.warning is not None
    assert "$" not in result.text
    assert "unknowncommand" in result.text
