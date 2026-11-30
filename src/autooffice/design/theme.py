"""Model theme yang sudah diresolusi untuk renderer."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, cast

from autooffice.design.tokens import ThemeData, TokensData, load_theme


@dataclass(frozen=True, slots=True)
class ThemeColors:
    """Warna theme yang siap dipakai renderer."""

    background: str
    surface: str
    surface_alt: str
    ink: str
    ink_secondary: str
    muted: str
    border: str
    accent: str
    accent_deep: str
    accent_soft: str
    accent_line: str
    accent_ink: str
    status: Mapping[str, str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", MappingProxyType(dict(self.status)))


@dataclass(frozen=True, slots=True)
class ChartPalette:
    """Empat slot warna chart beserta warna elemen pendukungnya."""

    series: tuple[str, str, str, str]
    grid: str
    axis: str
    legend: str


@dataclass(frozen=True, slots=True)
class Typography:
    """Family, weight, tracking, dan ukuran tipografi deck."""

    family: str
    weights: tuple[int, int, int, int]
    display_pt: float
    cover_title_pt: float
    title_pt: float
    cover_subtitle_pt: float
    body_pt: float
    metric_pt: float
    caption_pt: float
    label_pt: float
    kicker_pt: float
    author_pt: float
    affiliation_pt: float
    minimum_pt: float
    line_height: float
    cover_title_line_height: float
    title_line_height: float
    cover_subtitle_line_height: float
    author_line_height: float
    kicker_line_height: float
    label_line_height: float
    caption_line_height: float
    metric_line_height: float
    tracking_em: float
    kicker_tracking_em: float


@dataclass(frozen=True, slots=True)
class TableVariant:
    """Ukuran teks satu varian tabel."""

    size_pt: float


@dataclass(frozen=True, slots=True)
class TableTokens:
    """Warna, padding, header tebal, dan varian ukuran tabel."""

    header_bold: bool
    first_column_bold: bool
    header_fill: str
    body_fill: str
    body_alt_fill: str
    body_color: str
    border_emu: int
    padding_left_emu: int
    padding_right_emu: int
    padding_top_emu: int
    padding_bottom_emu: int
    header_size_pt: float
    header_row_height_pt: float
    body_row_height_pt: float
    variants: Mapping[str, TableVariant]

    def __post_init__(self) -> None:
        object.__setattr__(self, "variants", MappingProxyType(dict(self.variants)))


@dataclass(frozen=True, slots=True)
class QuoteTokens:
    """Ukuran dan gaya teks kutipan."""

    size_pt: float
    italic: bool


@dataclass(frozen=True, slots=True)
class GridTokens:
    """Token grid 12 kolom, jarak baris, dan dimensi kanvas."""

    columns: int
    gutter_emu: int
    margin_left_emu: int
    margin_right_emu: int
    margin_top_emu: int
    margin_bottom_emu: int
    row_gap_emu: int
    slide_width_emu: int
    slide_height_emu: int


@dataclass(frozen=True, slots=True)
class SpacingTokens:
    """Token jarak, padding kartu, dan divider."""

    sm_emu: int
    md_emu: int
    lg_emu: int
    card_padding_emu: int
    divider_emu: int


@dataclass(frozen=True, slots=True)
class RadiusTokens:
    """Token radius sudut kecil, sedang, dan besar."""

    sm_emu: int
    md_emu: int
    lg_emu: int


@dataclass(frozen=True, slots=True)
class CardTokens:
    """Token kartu konten: fill, border, padding, dan rasio radius."""

    fill: str
    border_emu: int
    padding_x_emu: int
    padding_y_emu: int
    radius_ratio: float


@dataclass(frozen=True, slots=True)
class CardTypographyTokens:
    """Ukuran teks di dalam satu kartu."""

    kicker_pt: float
    title_pt: float
    body_pt: float
    metric_pt: float
    metric_label_pt: float
    source_pt: float


@dataclass(frozen=True, slots=True)
class CardsTokens:
    """Geometri internal dan tipografi kartu cards-3."""

    kicker_top_emu: int
    kicker_height_emu: int
    title_top_emu: int
    title_height_emu: int
    body_top_emu: int
    body_height_emu: int
    metric_top_emu: int
    metric_height_emu: int
    metric_label_top_emu: int
    metric_label_height_emu: int
    source_top_emu: int
    source_height_emu: int
    typography: CardTypographyTokens


@dataclass(frozen=True, slots=True)
class CardRoleTokens:
    """Rect satu peran teks kartu relatif terhadap tepi atas kartu.

    ``left_emu`` dan ``width_emu`` bernilai nol berarti memakai lebar teks
    kartu penuh; nilai bukan nol menggeser atau mempersempit shape peran itu.
    """

    top_emu: int
    height_emu: int
    left_emu: int = 0
    width_emu: int = 0


@dataclass(frozen=True, slots=True)
class CardStackTokens:
    """Geometri tujuh peran teks untuk satu layout kartu."""

    kicker: CardRoleTokens
    title: CardRoleTokens
    body: CardRoleTokens
    bullets: CardRoleTokens
    metric: CardRoleTokens
    metric_label: CardRoleTokens
    source: CardRoleTokens


@dataclass(frozen=True, slots=True)
class SplitCardsTokens:
    """Geometri empat peran teks kartu image-split-cards.

    Kartu 2,35 in hanya menyediakan kicker, title, body, dan bullets; peran
    body dan bullets memakai rect yang sama sehingga schema hanya mengizinkan
    salah satunya per kartu.
    """

    kicker: CardRoleTokens
    title: CardRoleTokens
    body: CardRoleTokens
    bullets: CardRoleTokens


@dataclass(frozen=True, slots=True)
class TocTokens:
    """Token baris TOC bernomor."""

    number_pt: float
    label_pt: float
    number_width_emu: int
    divider_emu: int


@dataclass(frozen=True, slots=True)
class ListTokens:
    """Token baris layout list bernomor."""

    number_pt: float
    text_pt: float
    number_width_emu: int
    divider_emu: int


@dataclass(frozen=True, slots=True)
class SlideNumberTokens:
    """Rect dan ukuran teks nomor slide."""

    left_emu: int
    top_emu: int
    width_emu: int
    height_emu: int
    size_pt: float


@dataclass(frozen=True, slots=True)
class CoverTokens:
    """Token dekorasi cover: bar tepi dan garis aksen."""

    bar_width_emu: int
    rule_width_emu: int
    rule_height_emu: int
    rule_gap_emu: int


@dataclass(frozen=True, slots=True)
class ShadowTokens:
    """Token bayangan kartu, overlay, dan tanpa bayangan."""

    card: str
    overlay: str
    none: str


@dataclass(frozen=True, slots=True)
class CodeTokens:
    """Token tipografi blok kode."""

    family: str
    size_pt: float
    filename_pt: float
    line_height: float


@dataclass(frozen=True, slots=True)
class Theme:
    """Theme lengkap yang sudah diresolusi untuk renderer."""

    name: str
    mode: Literal["light"]
    colors: ThemeColors
    chart: ChartPalette
    typography: Typography
    table: TableTokens
    grid: GridTokens
    spacing: SpacingTokens
    radius: RadiusTokens
    card: CardTokens
    cards: CardsTokens
    cards2: CardStackTokens
    split_cards: SplitCardsTokens
    toc: TocTokens
    list: ListTokens
    cover: CoverTokens
    slide_number: SlideNumberTokens
    shadow: ShadowTokens
    code: CodeTokens
    quote: QuoteTokens


def _card_role_tokens(data: Mapping[str, object], name: str) -> CardRoleTokens:
    """Bentuk rect satu peran kartu dari data token tervalidasi."""
    value = data[name]
    if not isinstance(value, Mapping):
        raise TypeError(f"token kartu {name!r} bukan mapping")
    return CardRoleTokens(
        top_emu=cast(int, value["top_emu"]),
        height_emu=cast(int, value["height_emu"]),
        left_emu=cast(int, value["left_emu"]),
        width_emu=cast(int, value["width_emu"]),
    )


def _card_stack_tokens(data: Mapping[str, object]) -> CardStackTokens:
    """Bentuk geometri tujuh peran kartu dari data token tervalidasi."""
    return CardStackTokens(
        kicker=_card_role_tokens(data, "kicker"),
        title=_card_role_tokens(data, "title"),
        body=_card_role_tokens(data, "body"),
        bullets=_card_role_tokens(data, "bullets"),
        metric=_card_role_tokens(data, "metric"),
        metric_label=_card_role_tokens(data, "metric_label"),
        source=_card_role_tokens(data, "source"),
    )


def _split_cards_tokens(data: Mapping[str, object]) -> SplitCardsTokens:
    """Bentuk geometri empat peran kartu image-split-cards."""
    return SplitCardsTokens(
        kicker=_card_role_tokens(data, "kicker"),
        title=_card_role_tokens(data, "title"),
        body=_card_role_tokens(data, "body"),
        bullets=_card_role_tokens(data, "bullets"),
    )


def _theme_from_data(tokens: TokensData, data: ThemeData, name: str) -> Theme:
    colors_data = tokens["colors"]
    overrides = data["colors"]
    return Theme(
        name=name,
        mode="light",
        colors=ThemeColors(
            background=colors_data["background"],
            surface=colors_data["surface"],
            surface_alt=colors_data["surface_alt"],
            ink=colors_data["ink"],
            ink_secondary=colors_data["ink_secondary"],
            muted=colors_data["muted"],
            border=colors_data["border"],
            accent=overrides["accent"],
            accent_deep=overrides["accent_deep"],
            accent_soft=overrides["accent_soft"],
            accent_line=overrides["accent_line"],
            accent_ink=overrides["accent_ink"],
            status={
                "neutral": colors_data["status"]["neutral"],
                "success": colors_data["status"]["success"],
                "warning": colors_data["status"]["warning"],
                "danger": colors_data["status"]["danger"],
            },
        ),
        chart=ChartPalette(
            series=data["chart"]["series"],
            grid=data["chart"]["grid"],
            axis=data["chart"]["axis"],
            legend=data["chart"]["legend"],
        ),
        typography=Typography(
            family=tokens["typography"]["family"],
            weights=tokens["typography"]["weights"],
            display_pt=tokens["typography"]["display_pt"],
            cover_title_pt=tokens["typography"]["cover_title_pt"],
            title_pt=tokens["typography"]["title_pt"],
            cover_subtitle_pt=tokens["typography"]["cover_subtitle_pt"],
            body_pt=tokens["typography"]["body_pt"],
            metric_pt=tokens["typography"]["metric_pt"],
            caption_pt=tokens["typography"]["caption_pt"],
            label_pt=tokens["typography"]["label_pt"],
            kicker_pt=tokens["typography"]["kicker_pt"],
            author_pt=tokens["typography"]["author_pt"],
            affiliation_pt=tokens["typography"]["affiliation_pt"],
            minimum_pt=tokens["typography"]["minimum_pt"],
            line_height=tokens["typography"]["line_height"],
            cover_title_line_height=tokens["typography"]["cover_title_line_height"],
            title_line_height=tokens["typography"]["title_line_height"],
            cover_subtitle_line_height=tokens["typography"]["cover_subtitle_line_height"],
            author_line_height=tokens["typography"]["author_line_height"],
            kicker_line_height=tokens["typography"]["kicker_line_height"],
            label_line_height=tokens["typography"]["label_line_height"],
            caption_line_height=tokens["typography"]["caption_line_height"],
            metric_line_height=tokens["typography"]["metric_line_height"],
            tracking_em=tokens["typography"]["tracking_em"],
            kicker_tracking_em=tokens["typography"]["kicker_tracking_em"],
        ),
        table=TableTokens(
            header_bold=tokens["table"]["header_bold"],
            first_column_bold=tokens["table"]["first_column_bold"],
            header_fill=tokens["table"]["header_fill"],
            body_fill=tokens["table"]["body_fill"],
            body_alt_fill=tokens["table"]["body_alt_fill"],
            body_color=tokens["table"]["body_color"],
            border_emu=tokens["table"]["border_emu"],
            padding_left_emu=tokens["table"]["padding_left_emu"],
            padding_right_emu=tokens["table"]["padding_right_emu"],
            padding_top_emu=tokens["table"]["padding_top_emu"],
            padding_bottom_emu=tokens["table"]["padding_bottom_emu"],
            header_size_pt=tokens["table"]["header_size_pt"],
            header_row_height_pt=tokens["table"]["header_row_height_pt"],
            body_row_height_pt=tokens["table"]["body_row_height_pt"],
            variants={
                name: TableVariant(size_pt=variant["size_pt"])
                for name, variant in tokens["table"]["variants"].items()
            },
        ),
        grid=GridTokens(
            columns=tokens["grid"]["columns"],
            gutter_emu=tokens["grid"]["gutter_emu"],
            margin_left_emu=tokens["grid"]["margin_left_emu"],
            margin_right_emu=tokens["grid"]["margin_right_emu"],
            margin_top_emu=tokens["grid"]["margin_top_emu"],
            margin_bottom_emu=tokens["grid"]["margin_bottom_emu"],
            row_gap_emu=tokens["grid"]["row_gap_emu"],
            slide_width_emu=tokens["grid"]["slide_width_emu"],
            slide_height_emu=tokens["grid"]["slide_height_emu"],
        ),
        spacing=SpacingTokens(
            sm_emu=tokens["spacing"]["sm_emu"],
            md_emu=tokens["spacing"]["md_emu"],
            lg_emu=tokens["spacing"]["lg_emu"],
            card_padding_emu=tokens["spacing"]["card_padding_emu"],
            divider_emu=tokens["spacing"]["divider_emu"],
        ),
        radius=RadiusTokens(
            sm_emu=tokens["radius"]["sm_emu"],
            md_emu=tokens["radius"]["md_emu"],
            lg_emu=tokens["radius"]["lg_emu"],
        ),
        card=CardTokens(
            fill=tokens["card"]["fill"],
            border_emu=tokens["card"]["border_emu"],
            padding_x_emu=tokens["card"]["padding_x_emu"],
            padding_y_emu=tokens["card"]["padding_y_emu"],
            radius_ratio=tokens["card"]["radius_ratio"],
        ),
        cards=CardsTokens(
            kicker_top_emu=tokens["cards"]["kicker_top_emu"],
            kicker_height_emu=tokens["cards"]["kicker_height_emu"],
            title_top_emu=tokens["cards"]["title_top_emu"],
            title_height_emu=tokens["cards"]["title_height_emu"],
            body_top_emu=tokens["cards"]["body_top_emu"],
            body_height_emu=tokens["cards"]["body_height_emu"],
            metric_top_emu=tokens["cards"]["metric_top_emu"],
            metric_height_emu=tokens["cards"]["metric_height_emu"],
            metric_label_top_emu=tokens["cards"]["metric_label_top_emu"],
            metric_label_height_emu=tokens["cards"]["metric_label_height_emu"],
            source_top_emu=tokens["cards"]["source_top_emu"],
            source_height_emu=tokens["cards"]["source_height_emu"],
            typography=CardTypographyTokens(
                kicker_pt=tokens["cards"]["typography"]["kicker_pt"],
                title_pt=tokens["cards"]["typography"]["title_pt"],
                body_pt=tokens["cards"]["typography"]["body_pt"],
                metric_pt=tokens["cards"]["typography"]["metric_pt"],
                metric_label_pt=tokens["cards"]["typography"]["metric_label_pt"],
                source_pt=tokens["cards"]["typography"]["source_pt"],
            ),
        ),
        cards2=_card_stack_tokens(tokens["cards2"]),
        split_cards=_split_cards_tokens(tokens["split_cards"]),
        toc=TocTokens(
            number_pt=tokens["toc"]["number_pt"],
            label_pt=tokens["toc"]["label_pt"],
            number_width_emu=tokens["toc"]["number_width_emu"],
            divider_emu=tokens["toc"]["divider_emu"],
        ),
        list=ListTokens(
            number_pt=tokens["list"]["number_pt"],
            text_pt=tokens["list"]["text_pt"],
            number_width_emu=tokens["list"]["number_width_emu"],
            divider_emu=tokens["list"]["divider_emu"],
        ),
        cover=CoverTokens(
            bar_width_emu=tokens["cover"]["bar_width_emu"],
            rule_width_emu=tokens["cover"]["rule_width_emu"],
            rule_height_emu=tokens["cover"]["rule_height_emu"],
            rule_gap_emu=tokens["cover"]["rule_gap_emu"],
        ),
        slide_number=SlideNumberTokens(
            left_emu=tokens["slide_number"]["left_emu"],
            top_emu=tokens["slide_number"]["top_emu"],
            width_emu=tokens["slide_number"]["width_emu"],
            height_emu=tokens["slide_number"]["height_emu"],
            size_pt=tokens["slide_number"]["size_pt"],
        ),
        shadow=ShadowTokens(
            card=tokens["shadow"]["card"],
            overlay=tokens["shadow"]["overlay"],
            none=tokens["shadow"]["none"],
        ),
        code=CodeTokens(
            family=tokens["code"]["family"],
            size_pt=tokens["code"]["size_pt"],
            filename_pt=tokens["code"]["filename_pt"],
            line_height=tokens["code"]["line_height"],
        ),
        quote=QuoteTokens(
            size_pt=tokens["quote"]["size_pt"],
            italic=tokens["quote"]["italic"],
        ),
    )


def resolve_theme(name: str = "indigo") -> Theme:
    """Resolve data token YAML menjadi Theme immutable untuk renderer."""
    tokens, data = load_theme(name)
    return _theme_from_data(tokens, data, name)
