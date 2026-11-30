"""Tes layout cards-3: schema, binder, verifier, dan kontrak template."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Pt

from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FIT, DECK_OUTPUT, DECK_SCHEMA, DECK_UNKNOWN_KEY, DeckError
from autooffice.deck.render.build import build_deck
from autooffice.deck.template.contract import LAYOUT_NAMES
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import resolve_theme

TEMPLATE_DIR = (
    Path(__file__).resolve().parents[2] / "src" / "autooffice" / "deck" / "data" / "templates"
)

FULL_CARDS = [
    {
        "kicker": "PAPER UTAMA",
        "title": "Manugu dan Gupta (2025)",
        "body": (
            "Studi kasus gudang pemasok komponen ke lini di perusahaan otomotif multinasional ABC."
        ),
        "metric": "114(1)",
        "metric_label": "Engineering Proceedings",
        "source": "DOI: 10.3390/engproc2025114010",
    },
    {
        "kicker": "METODE",
        "title": "Campuran",
        "body": "Observasi, diskusi, dan data sebelum-sesudah.",
        "source": "Manugu dan Gupta (2025)",
    },
    {
        "kicker": "PENDAMPING",
        "title": "Empat paper",
        "body": (
            "Kerangka tiga lapis, hambatan adopsi, keamanan rantai dingin, dan pengawasan suhu."
        ),
        "source": "Tavana dkk.; Akinbamini dkk.; Müller dkk.; Yu dkk.",
    },
]


def _deck(
    cards: list[dict[str, str]],
    *,
    layout: str = "cards-3",
    kicker: str | None = "PAPER ACUAN",
) -> str:
    """Susun deck satu slide dari daftar kartu."""
    slide = {
        "id": "s01",
        "layout": layout,
        "title": "Dasar Studi",
        "cards": cards,
        "note": "Status: paper konferensi Scopus Q3.",
    }
    if kicker is not None:
        slide["kicker"] = kicker
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Cards Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        f"  - {json.dumps(slide, ensure_ascii=False)}\n"
    )


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "deck.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _shape(slide: object, name: str) -> object:
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _text(slide: object, name: str) -> str:
    return _shape(slide, name).text_frame.text  # type: ignore[attr-defined]


def _expect_deck_error(path: Path, code: str, field_path: str) -> DeckError:
    with pytest.raises(DeckError) as caught:
        load_deck(path)
    assert caught.value.code == code
    assert caught.value.path == field_path
    return caught.value


def test_full_cards_build_and_verify(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(FULL_CARDS))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    names = {shape.name for shape in slide.shapes}
    for index in range(1, 4):
        assert f"surface_card{index}" in names
        assert f"decor_card{index}_rule" in names
        assert f"card{index}_title" in names
        assert f"card{index}_body" in names
    for index, card in enumerate(FULL_CARDS, start=1):
        for field, value in card.items():
            assert _text(slide, f"card{index}_{field}") == value
    assert not any(name.startswith("ph_") for name in names)


def test_minimal_cards_hide_optional_shapes(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": "Isi kartu satu."},
        {"title": "Kartu dua", "body": "Isi kartu dua."},
        {"title": "Kartu tiga", "body": "Isi kartu tiga."},
    ]
    source = _write(tmp_path, _deck(cards, kicker=None))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    names = {shape.name for shape in slide.shapes}
    assert "kicker" not in names
    for index in range(1, 4):
        assert f"card{index}_title" in names
        assert f"card{index}_body" in names
        for optional in ("kicker", "metric", "metric_label", "source"):
            assert f"card{index}_{optional}" not in names


def test_card_fields_are_literal_text_without_math(tmp_path: Path) -> None:
    cards = [dict(card) for card in FULL_CARDS]
    cards[0]["title"] = "Harga $5 dan $x$"
    cards[0]["body"] = "Rumus $x+1$ dan harga $5 tetap literal."
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    slide = Presentation(str(output)).slides[0]
    assert _text(slide, "card1_title") == "Harga $5 dan $x$"
    assert _text(slide, "card1_body") == "Rumus $x+1$ dan harga $5 tetap literal."


@pytest.mark.parametrize("lines", [6, 7])
def test_card_body_fits_absolute_line_spacing(tmp_path: Path, lines: int) -> None:
    body = "\n".join(["Baris"] * lines)
    cards = [dict(card) for card in FULL_CARDS]
    cards[0]["body"] = body
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    assert _text(Presentation(str(output)).slides[0], "card1_body") == body


def test_card_body_rejects_eight_lines(tmp_path: Path) -> None:
    body = "\n".join(["Baris"] * 8)
    cards = [dict(card) for card in FULL_CARDS]
    cards[0]["body"] = body
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].body"


@pytest.mark.parametrize("count", [2, 4])
def test_cards_require_exactly_three_items(tmp_path: Path, count: int) -> None:
    cards = [{"title": f"Kartu {index}", "body": "Isi."} for index in range(count)]
    source = _write(tmp_path, _deck(cards))

    error = _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards")

    assert "tepat 3 kartu" in str(error)


def test_cards_reject_unknown_item_key(tmp_path: Path) -> None:
    cards = [dict(card) for card in FULL_CARDS]
    cards[0]["badge"] = "Q3"
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].cards[0].badge")


def test_cards_are_rejected_on_other_layout(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(FULL_CARDS, layout="content"))

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].cards")


def test_card_item_requires_title_and_body(tmp_path: Path) -> None:
    cards = [dict(card) for card in FULL_CARDS]
    del cards[0]["body"]
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].body")


def test_card_body_overflow_is_deck_fit(tmp_path: Path) -> None:
    cards = [dict(card) for card in FULL_CARDS]
    cards[0]["body"] = " ".join(["Kata"] * 200)
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].body"
    assert "meluap setelah wrap" in str(caught.value)
    assert not output.exists()


def test_template_cards_have_shapes_styles_and_z_order() -> None:
    theme = resolve_theme("indigo")
    presentation = Presentation(str(TEMPLATE_DIR / "template-indigo.pptx"))
    slide = presentation.slides[LAYOUT_NAMES.index("cards-3")]
    names = [shape.name for shape in slide.shapes]

    assert len(presentation.slides) == len(LAYOUT_NAMES)
    assert names[:2] == ["ph_kicker", "ph_title"]
    for index in range(1, 4):
        surface = names.index(f"surface_card{index}")
        rule = names.index(f"decor_card{index}_rule")
        first_text = names.index(f"ph_card{index}_kicker")
        assert surface < rule < first_text
        rule_shape = slide.shapes[rule]
        assert (rule_shape.width, rule_shape.height) == (
            theme.cards.rule_width_emu,
            theme.cards.rule_height_emu,
        )
        assert str(rule_shape.fill.fore_color.rgb) == theme.colors.accent.lstrip("#")

    styles = {
        "kicker": (theme.cards.typography.kicker_pt, theme.colors.accent),
        "title": (theme.cards.typography.title_pt, theme.colors.ink),
        "body": (theme.cards.typography.body_pt, theme.colors.ink),
        "metric": (theme.cards.typography.metric_pt, theme.colors.ink),
        "metric_label": (theme.cards.typography.metric_label_pt, theme.colors.muted),
        "source": (theme.cards.typography.source_pt, theme.colors.muted),
    }
    for index in range(1, 4):
        for role, (size_pt, color) in styles.items():
            shape = _shape(slide, f"ph_card{index}_{role}")
            run = shape.text_frame.paragraphs[0].runs[0]  # type: ignore[attr-defined]
            assert run.font.size.pt == size_pt
            assert str(run.font.color.rgb) == color.lstrip("#")
            assert shape.text_frame.paragraphs[0].alignment == PP_ALIGN.LEFT  # type: ignore[attr-defined]

    body = _shape(slide, "ph_card1_body")
    expected_pt = theme.cards.typography.body_pt * theme.typography.line_height
    assert body.text_frame.paragraphs[0].line_spacing == Pt(expected_pt)  # type: ignore[attr-defined]


def test_template_card_geometry_uses_inches_and_tokens() -> None:
    theme = resolve_theme("indigo")
    presentation = Presentation(str(TEMPLATE_DIR / "template-indigo.pptx"))
    slide = presentation.slides[LAYOUT_NAMES.index("cards-3")]
    inch = 914400
    lefts = (0.9, 4.81, 8.72)

    for index, left_in in enumerate(lefts, start=1):
        surface = _shape(slide, f"surface_card{index}")
        assert surface.left == round(left_in * inch)  # type: ignore[attr-defined]
        assert surface.top == round(1.95 * inch)  # type: ignore[attr-defined]
        assert surface.width == round(3.71 * inch)  # type: ignore[attr-defined]
        assert surface.height == round(4.03 * inch)  # type: ignore[attr-defined]
        if index < len(lefts):
            next_left = round(lefts[index] * inch)
            assert next_left - (surface.left + surface.width) == round(0.20 * inch)  # type: ignore[attr-defined]

        rule = _shape(slide, f"decor_card{index}_rule")
        assert rule.left == surface.left + theme.card.padding_x_emu  # type: ignore[attr-defined]
        assert rule.top == surface.top + theme.cards.rule_top_emu  # type: ignore[attr-defined]
        assert rule.width == theme.cards.rule_width_emu  # type: ignore[attr-defined]
        assert rule.height == theme.cards.rule_height_emu  # type: ignore[attr-defined]

        title = _shape(slide, f"ph_card{index}_title")
        body = _shape(slide, f"ph_card{index}_body")
        for shape, top, height in (
            (title, theme.cards.title_top_emu, theme.cards.title_height_emu),
            (body, theme.cards.body_top_emu, theme.cards.body_height_emu),
        ):
            assert shape.left == surface.left + theme.card.padding_x_emu  # type: ignore[attr-defined]
            assert shape.top == surface.top + top  # type: ignore[attr-defined]
            assert shape.width == surface.width - 2 * theme.card.padding_x_emu  # type: ignore[attr-defined]
            assert shape.height == height  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("shape_name", "message"),
    [
        ("surface_card2", "surface kartu"),
        ("card2_title", "judul kartu"),
    ],
)
def test_verifier_rejects_missing_card_shape(
    tmp_path: Path,
    shape_name: str,
    message: str,
) -> None:
    source = _write(tmp_path, _deck(FULL_CARDS))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], shape_name)
    shape._element.getparent().remove(shape._element)  # type: ignore[attr-defined]
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(source))

    assert caught.value.code == DECK_OUTPUT
    assert message in str(caught.value)


def test_verifier_rejects_two_card_ir(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(FULL_CARDS))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    deck = load_deck(source)
    two_cards = replace(
        deck,
        slides=(replace(deck.slides[0], cards=deck.slides[0].cards[:2]),),
    )

    with pytest.raises(DeckError) as caught:
        verify_output(output, two_cards)

    assert caught.value.code == DECK_OUTPUT
    assert "memuat 2 kartu" in str(caught.value)


@pytest.mark.parametrize("field", ["metric", "source"])
def test_verifier_rejects_card_text_mismatch(tmp_path: Path, field: str) -> None:
    source = _write(tmp_path, _deck(FULL_CARDS))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    presentation = Presentation(str(output))
    _shape(presentation.slides[0], f"card1_{field}").text_frame.text = "nilai salah"  # type: ignore[attr-defined]
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(source))

    assert caught.value.code == DECK_OUTPUT
    assert f"card1_{field}" in str(caught.value)
    assert "tidak sama dengan payload" in str(caught.value)
