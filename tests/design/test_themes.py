"""Tes resolusi theme, palet deck-studio, dan invariant data token."""

import re
from dataclasses import FrozenInstanceError, fields
from pathlib import Path

import pytest

from autooffice.design import DesignTokenError, resolve_theme
from autooffice.design.theme import (
    CardRoleTokens,
    CardStackTokens,
    CardsTokens,
    CardTokens,
    CardTypographyTokens,
    ChartPalette,
    CodeTokens,
    CoverTokens,
    GridTokens,
    ListTokens,
    QuoteTokens,
    RadiusTokens,
    ShadowTokens,
    SlideNumberTokens,
    SpacingTokens,
    TableTokens,
    TableVariant,
    Theme,
    TocTokens,
    Typography,
)
from autooffice.design.tokens import load_themes, load_tokens, theme_names

REPO_ROOT = Path(__file__).resolve().parents[2]
AUTOOFFICE_SRC = REPO_ROOT / "src" / "autooffice"
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")

THEME_CASES = (
    (
        "indigo",
        "#4F46E5",
        "#3730A3",
        "#EEF2FF",
        "#C7D2FE",
        ("#4F46E5", "#0F766E", "#B45309", "#BE123C"),
        {"from": "#4F46E5", "mid": "#4338CA", "to": "#312E81"},
    ),
    (
        "hitam",
        "#111827",
        "#000000",
        "#F3F4F6",
        "#D1D5DB",
        ("#111827", "#374151", "#4B5563", "#6B7280"),
        {"from": "#111827", "mid": "#0B1220", "to": "#000000"},
    ),
)


@pytest.mark.parametrize(
    ("name", "accent", "accent_deep", "accent_soft", "accent_line", "series", "cover"),
    THEME_CASES,
    ids=[case[0] for case in THEME_CASES],
)
def test_theme_uses_deck_studio_palette(
    name: str,
    accent: str,
    accent_deep: str,
    accent_soft: str,
    accent_line: str,
    series: tuple[str, str, str, str],
    cover: dict[str, str],
) -> None:
    theme = resolve_theme(name)
    entry = load_themes()["themes"][name]

    assert theme.name == name
    assert theme.mode == "light"
    assert theme.colors.accent == accent
    assert theme.colors.accent_deep == accent_deep
    assert theme.colors.accent_soft == accent_soft
    assert theme.colors.accent_line == accent_line
    assert theme.colors.accent_ink == "#FFFFFF"
    assert theme.chart.series == series
    assert entry["cover"] == cover
    assert tuple(entry["cover"].values()) == (cover["from"], cover["mid"], cover["to"])


def test_default_theme_is_indigo_light_canvas() -> None:
    theme = resolve_theme()

    assert theme.name == "indigo"
    assert theme.mode == "light"
    assert theme.colors.background == "#F7F8FA"
    assert theme.colors.surface == "#FFFFFF"
    assert theme.colors.surface_alt == "#FAFAFB"
    assert theme.colors.ink == "#111827"
    assert theme.colors.ink_secondary == "#374151"
    assert theme.colors.muted == "#6B7280"
    assert theme.colors.border == "#E5E7EB"


def test_hitam_is_light_theme_with_black_accent() -> None:
    theme = resolve_theme("hitam")

    assert theme.mode == "light"
    assert theme.colors.background == "#F7F8FA"
    assert theme.colors.surface == "#FFFFFF"
    assert theme.colors.accent == "#111827"
    assert theme.colors.accent_deep == "#000000"


def test_theme_resolves_geometry_typography_and_code_tokens() -> None:
    theme = resolve_theme("indigo")

    assert theme.typography == Typography(
        family="Arial",
        weights=(400, 600, 700, 800),
        display_pt=44.0,
        cover_title_pt=38.0,
        title_pt=34.0,
        cover_subtitle_pt=18.0,
        body_pt=14.0,
        metric_pt=28.0,
        caption_pt=10.0,
        label_pt=10.0,
        kicker_pt=11.0,
        author_pt=20.0,
        affiliation_pt=14.0,
        minimum_pt=10.0,
        line_height=1.08,
        cover_title_line_height=1.04,
        title_line_height=1.05,
        cover_subtitle_line_height=1.0,
        author_line_height=1.12,
        kicker_line_height=1.0,
        label_line_height=1.0,
        caption_line_height=1.0,
        metric_line_height=0.95,
        tracking_em=-0.01,
        kicker_tracking_em=0.08,
    )
    assert theme.table == TableTokens(
        header_bold=True,
        first_column_bold=True,
        header_fill="#FFFFFF",
        body_fill="#FFFFFF",
        body_alt_fill="#FAFAFB",
        body_color="#111827",
        border_emu=15875,
        padding_left_emu=73152,
        padding_right_emu=54864,
        padding_top_emu=36576,
        padding_bottom_emu=27432,
        header_size_pt=14.0,
        header_row_height_pt=30.24,
        body_row_height_pt=38.88,
        variants={
            "s": TableVariant(size_pt=11.0),
            "m": TableVariant(size_pt=13.0),
            "l": TableVariant(size_pt=15.0),
        },
    )
    assert theme.grid == GridTokens(
        columns=12,
        gutter_emu=91440,
        margin_left_emu=822960,
        margin_right_emu=822960,
        margin_top_emu=502920,
        margin_bottom_emu=585216,
        row_gap_emu=182880,
        slide_width_emu=12192000,
        slide_height_emu=6858000,
    )
    assert theme.spacing == SpacingTokens(
        sm_emu=45720,
        md_emu=91440,
        lg_emu=137160,
        card_padding_emu=182880,
        divider_emu=12700,
    )
    assert theme.radius == RadiusTokens(sm_emu=45720, md_emu=91440, lg_emu=182880)
    assert theme.card == CardTokens(
        fill="#FFFFFF",
        border_emu=9525,
        padding_x_emu=274320,
        padding_y_emu=228600,
        radius_ratio=0.06,
    )
    assert theme.cards == CardsTokens(
        kicker_top_emu=356616,
        kicker_height_emu=146304,
        title_top_emu=557784,
        title_height_emu=548640,
        body_top_emu=1161288,
        body_height_emu=1371600,
        metric_top_emu=2606040,
        metric_height_emu=384048,
        metric_label_top_emu=3035808,
        metric_label_height_emu=146304,
        source_top_emu=3309120,
        source_height_emu=146304,
        typography=CardTypographyTokens(
            kicker_pt=10.0,
            title_pt=18.0,
            body_pt=14.0,
            metric_pt=28.0,
            metric_label_pt=10.0,
            source_pt=10.0,
        ),
    )
    assert theme.cards2 == CardStackTokens(
        kicker=CardRoleTokens(top_emu=356616, height_emu=146304),
        title=CardRoleTokens(top_emu=557784, height_emu=548640),
        body=CardRoleTokens(top_emu=1161288, height_emu=1097280),
        bullets=CardRoleTokens(top_emu=2286000, height_emu=1188720),
        metric=CardRoleTokens(top_emu=3502152, height_emu=384048),
        metric_label=CardRoleTokens(top_emu=3904488, height_emu=146304),
        source=CardRoleTokens(top_emu=4069080, height_emu=146304),
    )
    assert theme.split_cards == CardStackTokens(
        kicker=CardRoleTokens(top_emu=73152, height_emu=128016),
        title=CardRoleTokens(top_emu=219456, height_emu=274320),
        body=CardRoleTokens(top_emu=502920, height_emu=960120),
        bullets=CardRoleTokens(top_emu=502920, height_emu=960120),
        metric=CardRoleTokens(top_emu=1508760, height_emu=292608, width_emu=1554480),
        metric_label=CardRoleTokens(
            top_emu=1536192,
            height_emu=128016,
            left_emu=1554480,
        ),
        source=CardRoleTokens(top_emu=1755648, height_emu=128016),
    )
    assert theme.toc == TocTokens(
        number_pt=12.0,
        label_pt=15.5,
        number_width_emu=457200,
        divider_emu=9525,
    )
    assert theme.list == ListTokens(
        number_pt=12.0,
        text_pt=14.0,
        number_width_emu=457200,
        divider_emu=9525,
    )
    assert theme.cover == CoverTokens(
        bar_width_emu=128016,
        rule_width_emu=1143000,
        rule_height_emu=45720,
        rule_gap_emu=219456,
    )
    assert theme.slide_number == SlideNumberTokens(
        left_emu=10881360,
        top_emu=6528816,
        width_emu=484632,
        height_emu=201168,
        size_pt=10.0,
    )
    assert theme.shadow == ShadowTokens(
        card="0 1 2 0 rgba(17, 24, 39, 0.08)",
        overlay="0 8 24 0 rgba(17, 24, 39, 0.16)",
        none="none",
    )
    assert theme.code == CodeTokens(
        family="Consolas",
        size_pt=12.0,
        filename_pt=12.5,
        line_height=1.35,
    )
    assert theme.quote == QuoteTokens(size_pt=20.0, italic=True)
    assert theme.chart == ChartPalette(
        series=("#4F46E5", "#0F766E", "#B45309", "#BE123C"),
        grid="#E5E7EB",
        axis="#6B7280",
        legend="#374151",
    )


def test_split_cards_body_and_bullets_share_one_area() -> None:
    """Body dan bullets image-split-cards memakai rect yang sama."""
    split = resolve_theme("indigo").split_cards
    inch = 914400

    assert split.body == split.bullets
    assert split.kicker.top_emu == round(0.08 * inch)
    assert split.title.top_emu == round(0.24 * inch)
    assert split.body.top_emu == round(0.55 * inch)
    assert split.body.height_emu == round(1.05 * inch)
    assert split.body.top_emu + split.body.height_emu == round(1.60 * inch)
    assert split.metric.top_emu == round(1.65 * inch)
    assert split.metric.height_emu == round(0.32 * inch)
    assert split.metric_label.top_emu == round(1.68 * inch)
    assert split.metric_label.height_emu == round(0.14 * inch)
    assert split.source.top_emu == round(1.92 * inch)
    assert split.source.height_emu == round(0.14 * inch)


def test_token_chart_defaults_match_indigo_palette() -> None:
    chart = load_tokens()["chart"]

    assert chart["series"] == ("#4F46E5", "#0F766E", "#B45309", "#BE123C")
    assert chart["grid"] == "#E5E7EB"
    assert chart["axis"] == "#6B7280"


def test_status_palette_matches_accessible_contract_values() -> None:
    theme = resolve_theme("hitam")

    assert dict(theme.colors.status) == {
        "neutral": "#374151",
        "success": "#0F766E",
        "warning": "#B45309",
        "danger": "#BE123C",
    }


def test_typography_and_code_tiers_resolve_from_tokens() -> None:
    theme = resolve_theme("indigo")

    assert theme.typography.display_pt == 44.0
    assert theme.typography.cover_title_pt == 38.0
    assert theme.typography.title_pt == 34.0
    assert theme.typography.cover_subtitle_pt == 18.0
    assert theme.typography.body_pt == 14.0
    assert theme.typography.metric_pt == 28.0
    assert theme.typography.caption_pt == 10.0
    assert theme.typography.label_pt == 10.0
    assert theme.typography.kicker_pt == 11.0
    assert theme.typography.author_pt == 20.0
    assert theme.typography.affiliation_pt == 14.0
    assert theme.typography.kicker_tracking_em > 0
    assert theme.code.size_pt == 12.0
    assert theme.code.filename_pt == 12.5
    assert theme.code.family == "Consolas"
    assert theme.quote.size_pt == 20.0
    assert theme.quote.italic is True


def test_theme_changes_color_but_not_geometry() -> None:
    indigo = resolve_theme("indigo")
    hitam = resolve_theme("hitam")

    assert indigo.colors != hitam.colors
    assert indigo.chart != hitam.chart
    assert indigo.grid == hitam.grid
    assert indigo.typography == hitam.typography
    assert indigo.table == hitam.table
    assert indigo.spacing == hitam.spacing
    assert indigo.radius == hitam.radius
    assert indigo.card == hitam.card
    assert indigo.cards2 == hitam.cards2
    assert indigo.split_cards == hitam.split_cards
    assert indigo.cover == hitam.cover
    assert indigo.slide_number == hitam.slide_number
    assert indigo.shadow == hitam.shadow
    assert indigo.code == hitam.code
    assert indigo.quote == hitam.quote


def test_only_two_product_themes_exist() -> None:
    themes = load_themes()

    assert themes["default"] == "indigo"
    assert theme_names() == ("indigo", "hitam")
    assert tuple(themes["themes"]) == ("indigo", "hitam")
    assert {
        "merah",
        "jingga",
        "amber",
        "biru",
        "hijau",
        "coklat",
        "teal",
        "plum",
        "marun",
        "malam",
    }.isdisjoint(themes["themes"])


def test_unknown_theme_raises_clear_error() -> None:
    with pytest.raises(DesignTokenError, match=r"unknown theme.*'malam'") as error:
        resolve_theme("malam")

    message = str(error.value)
    assert "indigo" in message
    assert "hitam" in message


def test_theme_is_frozen_and_status_is_read_only() -> None:
    theme = resolve_theme("indigo")

    with pytest.raises(FrozenInstanceError):
        theme.name = "hitam"
    with pytest.raises(TypeError):
        theme.colors.status["success"] = "#000000"


def test_resolved_theme_keeps_contract_shape() -> None:
    assert {field.name for field in fields(Theme)} == {
        "name",
        "mode",
        "colors",
        "chart",
        "typography",
        "table",
        "grid",
        "spacing",
        "radius",
        "card",
        "cards",
        "cards2",
        "split_cards",
        "toc",
        "list",
        "cover",
        "slide_number",
        "shadow",
        "code",
        "quote",
    }


def test_python_modules_do_not_hardcode_hex_colors() -> None:
    offenders = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in AUTOOFFICE_SRC.rglob("*.py")
        if HEX_COLOR.search(path.read_text(encoding="utf-8"))
    ]

    assert offenders == []
