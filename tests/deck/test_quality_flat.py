"""Tes batas aturan kualitas struktural deck DECK-FLAT."""

from pathlib import Path

import pytest

from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FLAT, DeckError
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR
from autooffice.deck.quality import (
    NO_VISUAL_RECOMMENDATION,
    PROSE_RECOMMENDATION,
    RULE_LAYOUT_RATIO,
    RULE_NO_VISUAL,
    RULE_PROSE_RATIO,
    RULE_PROSE_RUN,
    VISUAL_LAYOUTS,
    check_flat,
)
from autooffice.deck.render.build import build_deck

REPO_ROOT = Path(__file__).resolve().parents[2]


def _slide(index: int, layout: str, *, blocks: tuple[BlockIR, ...] = ()) -> SlideIR:
    return SlideIR(
        slide_id=f"s{index + 1:02d}",
        layout=layout,
        order=index,
        blocks=blocks,
    )


def _deck(layouts: list[str] | tuple[str, ...]) -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji Kualitas", "author": "Penulis"},
        theme_name="indigo",
        slides=tuple(_slide(index, layout) for index, layout in enumerate(layouts)),
    )


def _rules(deck: DeckIR) -> list[str]:
    return [issue.rule for issue in check_flat(deck)]


def _body_prose(kind: str) -> tuple[BlockIR, ...]:
    return (BlockIR(slot="body", kind=kind, payload={"text": "Teks uji."}),)


def test_visual_set_includes_diagram_and_card_layout_names() -> None:
    assert "diagram" in VISUAL_LAYOUTS
    assert {"cards-2", "cards-3", "image-split-cards"} <= VISUAL_LAYOUTS
    assert {"list", "prose", "content", "background", "toc", "closing"}.isdisjoint(VISUAL_LAYOUTS)


def test_diagram_only_deck_passes_no_visual() -> None:
    deck = _deck(["diagram"])

    assert check_flat(deck) == ()


def test_recommendations_name_available_card_layouts() -> None:
    prose_issues = check_flat(_deck(["prose", "prose", "prose", "prose"]))
    no_visual_issues = check_flat(_deck(["cover", "closing"]))
    messages = [issue.message for issue in (*prose_issues, *no_visual_issues)]

    assert any(PROSE_RECOMMENDATION in message for message in messages)
    assert any(NO_VISUAL_RECOMMENDATION in message for message in messages)
    assert all("cards-2" in message for message in messages)
    assert all("image-split-cards" in message for message in messages)


def test_prose_ratio_thirty_percent_passes() -> None:
    deck = _deck(
        [
            "prose",
            "table",
            "prose",
            "chart",
            "prose",
            "image-full",
            "image-split",
            "matrix",
            "comparison",
            "flow",
        ]
    )

    assert check_flat(deck) == ()


def test_prose_ratio_thirty_one_percent_fails() -> None:
    layouts = [
        "prose" if index < 27 and index % 3 == 0 else ("table" if index % 2 == 0 else "chart")
        for index in range(29)
    ]

    issues = check_flat(_deck(layouts))

    assert [issue.rule for issue in issues] == [RULE_PROSE_RATIO]
    assert issues[0].path == "slides[0,3,6,9,12,15,18,21,24]"
    assert "9 dari 29 slide isi (31.0%)" in issues[0].message
    assert PROSE_RECOMMENDATION in issues[0].message


def test_layout_ratio_fifty_percent_passes() -> None:
    deck = _deck(["content", "table", "content", "chart", "content", "matrix"])

    assert check_flat(deck) == ()


def test_layout_ratio_above_fifty_percent_fails() -> None:
    issues = check_flat(_deck(["content", "table", "content", "chart", "content", "content"]))

    assert [issue.rule for issue in issues] == [RULE_LAYOUT_RATIO]
    assert issues[0].path == "slides[0,2,4,5]"
    assert "4 dari 6 slide isi (66.7%)" in issues[0].message
    assert PROSE_RECOMMENDATION in issues[0].message


def test_layout_ratio_ignored_below_six_slides() -> None:
    deck = _deck(["content", "content", "content", "content", "table"])

    assert check_flat(deck) == ()


def test_deck_without_visual_layout_fails() -> None:
    issues = check_flat(_deck(["cover", "content", "toc", "closing"]))

    assert [issue.rule for issue in issues] == [RULE_NO_VISUAL]
    assert issues[0].path == "slides"
    assert "tidak ada layout visual" in issues[0].message
    assert NO_VISUAL_RECOMMENDATION in issues[0].message
    assert "diagram" in issues[0].message


def test_three_consecutive_prose_slides_fail() -> None:
    issues = check_flat(
        _deck(
            [
                "table",
                "prose",
                "prose",
                "prose",
                "chart",
                "image-full",
                "image-split",
                "matrix",
                "comparison",
                "flow",
            ]
        )
    )

    assert [issue.rule for issue in issues] == [RULE_PROSE_RUN]
    assert issues[0].path == "slides[1,2,3]"
    assert "3 slide prose berurutan" in issues[0].message
    assert "s02, s03, s04" in issues[0].message
    assert PROSE_RECOMMENDATION in issues[0].message


def test_two_consecutive_prose_slides_pass() -> None:
    deck = _deck(
        [
            "prose",
            "prose",
            "table",
            "chart",
            "image-full",
            "image-split",
            "matrix",
            "comparison",
            "flow",
            "chart-split",
        ]
    )

    assert check_flat(deck) == ()


def test_prose_ratio_ignored_below_four_slides() -> None:
    deck = _deck(["prose", "prose", "table"])

    assert check_flat(deck) == ()


def test_cover_and_closing_are_excluded_from_prose_ratio() -> None:
    issues = check_flat(_deck(["cover", "prose", "table", "chart", "closing"]))

    assert [issue.rule for issue in issues] == [RULE_PROSE_RATIO]
    assert "1 dari 3 slide isi (33.3%)" in issues[0].message


def test_cover_and_closing_are_excluded_from_layout_ratio() -> None:
    issues = check_flat(_deck(["cover", "content", "content", "content", "closing", "table"]))

    assert [issue.rule for issue in issues] == [RULE_LAYOUT_RATIO]
    assert "3 dari 4 slide isi (75.0%)" in issues[0].message


def test_total_slides_include_cover_and_closing_for_ratio_minimum() -> None:
    issues = check_flat(_deck(["cover", "prose", "table", "closing"]))

    assert [issue.rule for issue in issues] == [RULE_PROSE_RATIO]
    assert "1 dari 2 slide isi (50.0%)" in issues[0].message


def test_prose_code_and_quote_bodies_break_the_run() -> None:
    deck = _deck(["prose", "prose", "table", "chart"])
    deck = DeckIR(
        schema=deck.schema,
        meta=deck.meta,
        theme_name=deck.theme_name,
        slides=(
            _slide(0, "prose", blocks=_body_prose("code")),
            _slide(1, "prose", blocks=_body_prose("quote")),
            _slide(2, "table"),
            _slide(3, "chart"),
        ),
    )

    assert check_flat(deck) == ()


def test_demo_deck_passes_flat_quality() -> None:
    deck = load_deck(REPO_ROOT / "examples" / "demo-deck" / "deck.yaml")

    assert check_flat(deck) == ()


def test_build_fails_before_output_for_flat_deck(tmp_path: Path) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(
        """\
schema: autooffice.deck/v2
meta:
  title: Monoton
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: prose
    kicker: PROSA
    title: Satu
    body: Paragraf satu.
  - id: s02
    layout: prose
    kicker: PROSA
    title: Dua
    body: Paragraf dua.
  - id: s03
    layout: prose
    kicker: PROSA
    title: Tiga
    body: Paragraf tiga.
  - id: s04
    layout: prose
    kicker: PROSA
    title: Empat
    body: Paragraf empat.
""",
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FLAT
    assert caught.value.path == "slides[0,1,2,3]"
    assert PROSE_RECOMMENDATION in caught.value.message
    assert not output.exists()
    assert not output.parent.exists()
