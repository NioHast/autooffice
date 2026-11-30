"""Pemuat dan validator token desain AutoOffice dari data package."""

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from autooffice.errors import AutoOfficeError

_DATA_DIR = Path(__file__).with_name("data")
TOKENS_PATH = _DATA_DIR / "tokens.yaml"
THEMES_PATH = _DATA_DIR / "themes.yaml"
TOKENS_SCHEMA = "autooffice.design-tokens/v1"
THEMES_SCHEMA = "autooffice.design-themes/v1"
THEME_NAMES: tuple[str, str] = ("indigo", "hitam")

_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")
_COLOR_KEYS = (
    "background",
    "surface",
    "surface_alt",
    "ink",
    "ink_secondary",
    "muted",
    "border",
    "accent",
    "accent_deep",
    "accent_soft",
    "accent_line",
    "accent_ink",
    "status",
)
_STATUS_KEYS = ("neutral", "success", "warning", "danger")
_THEME_COLOR_KEYS = ("accent", "accent_deep", "accent_soft", "accent_line", "accent_ink")
_TOKEN_KEYS = (
    "schema",
    "colors",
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
    "chart",
    "code",
    "quote",
)
_TABLE_VARIANTS = ("s", "m", "l")
CARD_STACK_ROLES = ("kicker", "title", "body", "bullets", "metric", "metric_label", "source")
SPLIT_CARD_ROLES = ("kicker", "title", "body", "bullets")
CARD_ROLE_REQUIRED_KEYS = ("top_emu", "height_emu")
CARD_ROLE_OPTIONAL_KEYS = ("left_emu", "width_emu")
_THEME_KEYS = ("label", "mode", "colors", "cover", "chart")


class DesignTokenError(AutoOfficeError, ValueError):
    """Token desain tidak valid atau theme tidak tersedia."""


class StatusData(TypedDict):
    """Warna status yang ditempelkan ke setiap theme."""

    neutral: str
    success: str
    warning: str
    danger: str


class ColorsData(TypedDict):
    """Warna netral, aksen default, dan status."""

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
    status: StatusData


class TypographyData(TypedDict):
    """Tipografi deck yang sudah divalidasi."""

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


class TableVariantData(TypedDict):
    """Ukuran teks satu varian tabel."""

    size_pt: float


class TableData(TypedDict):
    """Warna, padding, dan varian ukuran tabel."""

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
    variants: dict[str, TableVariantData]


class QuoteData(TypedDict):
    """Ukuran dan gaya teks kutipan."""

    size_pt: float
    italic: bool


class GridData(TypedDict):
    """Grid, margin, dan ukuran kanvas dalam EMU."""

    columns: int
    gutter_emu: int
    margin_left_emu: int
    margin_right_emu: int
    margin_top_emu: int
    margin_bottom_emu: int
    row_gap_emu: int
    slide_width_emu: int
    slide_height_emu: int


class SpacingData(TypedDict):
    """Jarak, padding kartu, dan divider dalam EMU."""

    sm_emu: int
    md_emu: int
    lg_emu: int
    card_padding_emu: int
    divider_emu: int


class RadiusData(TypedDict):
    """Radius sudut dalam EMU."""

    sm_emu: int
    md_emu: int
    lg_emu: int


class CardData(TypedDict):
    """Fill, border, padding, dan rasio radius kartu konten."""

    fill: str
    border_emu: int
    padding_x_emu: int
    padding_y_emu: int
    radius_ratio: float


class CardTypographyData(TypedDict):
    """Ukuran teks di dalam satu kartu."""

    kicker_pt: float
    title_pt: float
    body_pt: float
    metric_pt: float
    metric_label_pt: float
    source_pt: float


class CardsData(TypedDict):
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
    typography: CardTypographyData


class CardRoleData(TypedDict):
    """Rect satu peran teks kartu relatif terhadap tepi atas kartu."""

    top_emu: int
    height_emu: int
    left_emu: int
    width_emu: int


class CardStackData(TypedDict):
    """Geometri tujuh peran teks kartu untuk satu layout kartu."""

    kicker: CardRoleData
    title: CardRoleData
    body: CardRoleData
    bullets: CardRoleData
    metric: CardRoleData
    metric_label: CardRoleData
    source: CardRoleData


class SplitCardsData(TypedDict):
    """Geometri empat peran teks kartu image-split-cards.

    Kartu 2,35 in hanya menyediakan kicker, title, body, dan bullets; tidak ada
    slot metric, metric label, atau source.
    """

    kicker: CardRoleData
    title: CardRoleData
    body: CardRoleData
    bullets: CardRoleData


class TocData(TypedDict):
    """Ukuran nomor dan label baris TOC, lebar kolom nomor, dan divider."""

    number_pt: float
    label_pt: float
    number_width_emu: int
    divider_emu: int


class ListData(TypedDict):
    """Ukuran nomor dan teks baris list, lebar kolom nomor, dan divider."""

    number_pt: float
    text_pt: float
    number_width_emu: int
    divider_emu: int


class SlideNumberData(TypedDict):
    """Rect dan ukuran teks nomor slide."""

    left_emu: int
    top_emu: int
    width_emu: int
    height_emu: int
    size_pt: float


class CoverGeometryData(TypedDict):
    """Geometri bar dan garis aksen cover dalam EMU."""

    bar_width_emu: int
    rule_width_emu: int
    rule_height_emu: int
    rule_gap_emu: int


class ShadowData(TypedDict):
    """Bayangan kartu, overlay, dan tanpa bayangan."""

    card: str
    overlay: str
    none: str


class ChartDefaultsData(TypedDict):
    """Warna elemen chart yang dipakai bersama semua theme."""

    series: tuple[str, str, str, str]
    grid: str
    axis: str
    legend: str


class CodeData(TypedDict):
    """Tipografi blok kode."""

    family: str
    size_pt: float
    filename_pt: float
    line_height: float


class TokensData(TypedDict):
    """Dokumen token dasar yang sudah divalidasi."""

    schema: str
    colors: ColorsData
    typography: TypographyData
    table: TableData
    grid: GridData
    spacing: SpacingData
    radius: RadiusData
    card: CardData
    cards: CardsData
    cards2: CardStackData
    split_cards: SplitCardsData
    toc: TocData
    list: ListData
    cover: CoverGeometryData
    slide_number: SlideNumberData
    shadow: ShadowData
    chart: ChartDefaultsData
    code: CodeData
    quote: QuoteData


class ThemeColorsData(TypedDict, total=False):
    """Override warna aksen milik satu theme."""

    accent: str
    accent_deep: str
    accent_soft: str
    accent_line: str
    accent_ink: str


# Tiga stop gradient cover milik satu theme.
CoverData = TypedDict("CoverData", {"from": str, "mid": str, "to": str})


class ThemeChartData(TypedDict):
    """Palet chart milik satu theme."""

    series: tuple[str, str, str, str]
    grid: str
    axis: str
    legend: str


class ThemeData(TypedDict):
    """Satu theme yang sudah divalidasi."""

    label: str
    mode: str
    colors: ThemeColorsData
    cover: CoverData
    chart: ThemeChartData


class ThemesData(TypedDict):
    """Dokumen theme yang sudah divalidasi."""

    schema: str
    default: str
    themes: dict[str, ThemeData]


def _read_yaml(path: Path) -> Mapping[str, object]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DesignTokenError(f"berkas token tidak dapat dibaca: {path}") from exc
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        loaded = loader.load(text)
    except YAMLError as exc:
        raise DesignTokenError(f"berkas token bukan YAML valid: {path}: {exc}") from exc
    return _mapping(loaded, str(path))


def _mapping(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise DesignTokenError(f"{where} wajib berupa mapping")
    result: dict[str, object] = {}
    for raw_key, raw_value in value.items():
        if not isinstance(raw_key, str):
            raise DesignTokenError(f"{where} memuat kunci non-string")
        result[raw_key] = raw_value
    return result


def _require_exact(mapping: Mapping[str, object], keys: tuple[str, ...], where: str) -> None:
    missing = [key for key in keys if key not in mapping]
    if missing:
        raise DesignTokenError(f"{where} kehilangan kunci: {', '.join(missing)}")
    unexpected = [key for key in mapping if key not in keys]
    if unexpected:
        raise DesignTokenError(f"{where} memuat kunci tak dikenal: {', '.join(unexpected)}")


def _text(mapping: Mapping[str, object], key: str, where: str) -> str:
    value = mapping[key]
    if not isinstance(value, str) or not value.strip():
        raise DesignTokenError(f"{where}.{key} wajib berupa teks tidak kosong")
    return value


def _number(mapping: Mapping[str, object], key: str, where: str) -> float:
    value = mapping[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DesignTokenError(f"{where}.{key} wajib berupa angka")
    return float(value)


def _positive_number(mapping: Mapping[str, object], key: str, where: str) -> float:
    value = _number(mapping, key, where)
    if value <= 0:
        raise DesignTokenError(f"{where}.{key} wajib lebih besar dari nol")
    return value


def _integer(mapping: Mapping[str, object], key: str, where: str) -> int:
    value = mapping[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise DesignTokenError(f"{where}.{key} wajib berupa bilangan bulat")
    if value <= 0:
        raise DesignTokenError(f"{where}.{key} wajib lebih besar dari nol")
    return value


def _nonnegative_integer(mapping: Mapping[str, object], key: str, where: str) -> int:
    value = mapping[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise DesignTokenError(f"{where}.{key} wajib berupa bilangan bulat")
    if value < 0:
        raise DesignTokenError(f"{where}.{key} wajib nol atau lebih")
    return value


def _boolean(mapping: Mapping[str, object], key: str, where: str) -> bool:
    value = mapping[key]
    if not isinstance(value, bool):
        raise DesignTokenError(f"{where}.{key} wajib berupa boolean")
    return value


def _hex_value(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise DesignTokenError(f"{where} wajib berupa warna heksadesimal")
    valid = (
        len(value) == 7 and value.startswith("#") and all(char in _HEX_DIGITS for char in value[1:])
    )
    if not valid:
        raise DesignTokenError(f"{where} wajib berupa warna heksadesimal enam digit")
    return value.upper()


def _hex(mapping: Mapping[str, object], key: str, where: str) -> str:
    return _hex_value(mapping[key], f"{where}.{key}")


def _hex_sequence(
    mapping: Mapping[str, object], key: str, where: str, length: int
) -> tuple[str, ...]:
    value = mapping[key]
    if not isinstance(value, (list, tuple)):
        raise DesignTokenError(f"{where}.{key} wajib berupa daftar warna")
    if len(value) != length:
        raise DesignTokenError(f"{where}.{key} wajib berisi tepat {length} warna")
    colors = tuple(_hex_value(item, f"{where}.{key}[{index}]") for index, item in enumerate(value))
    return colors


def _validate_colors(mapping: Mapping[str, object], where: str) -> ColorsData:
    _require_exact(mapping, _COLOR_KEYS, where)
    status_mapping = _mapping(mapping["status"], f"{where}.status")
    _require_exact(status_mapping, _STATUS_KEYS, f"{where}.status")
    return ColorsData(
        background=_hex(mapping, "background", where),
        surface=_hex(mapping, "surface", where),
        surface_alt=_hex(mapping, "surface_alt", where),
        ink=_hex(mapping, "ink", where),
        ink_secondary=_hex(mapping, "ink_secondary", where),
        muted=_hex(mapping, "muted", where),
        border=_hex(mapping, "border", where),
        accent=_hex(mapping, "accent", where),
        accent_deep=_hex(mapping, "accent_deep", where),
        accent_soft=_hex(mapping, "accent_soft", where),
        accent_line=_hex(mapping, "accent_line", where),
        accent_ink=_hex(mapping, "accent_ink", where),
        status=StatusData(
            neutral=_hex(status_mapping, "neutral", f"{where}.status"),
            success=_hex(status_mapping, "success", f"{where}.status"),
            warning=_hex(status_mapping, "warning", f"{where}.status"),
            danger=_hex(status_mapping, "danger", f"{where}.status"),
        ),
    )


def _validate_typography(mapping: Mapping[str, object], where: str) -> TypographyData:
    _require_exact(
        mapping,
        (
            "family",
            "weights",
            "display_pt",
            "cover_title_pt",
            "title_pt",
            "cover_subtitle_pt",
            "body_pt",
            "metric_pt",
            "caption_pt",
            "label_pt",
            "kicker_pt",
            "author_pt",
            "affiliation_pt",
            "minimum_pt",
            "line_height",
            "cover_title_line_height",
            "title_line_height",
            "cover_subtitle_line_height",
            "author_line_height",
            "kicker_line_height",
            "label_line_height",
            "caption_line_height",
            "metric_line_height",
            "tracking_em",
            "kicker_tracking_em",
        ),
        where,
    )
    raw_weights = mapping["weights"]
    if not isinstance(raw_weights, (list, tuple)) or len(raw_weights) != 4:
        raise DesignTokenError(f"{where}.weights wajib berisi empat bilangan bulat")
    weights: list[int] = []
    for index, item in enumerate(raw_weights):
        if isinstance(item, bool) or not isinstance(item, int) or not 100 <= item <= 900:
            raise DesignTokenError(f"{where}.weights[{index}] wajib bilangan bulat 100-900")
        weights.append(item)
    return TypographyData(
        family=_text(mapping, "family", where),
        weights=(weights[0], weights[1], weights[2], weights[3]),
        display_pt=_positive_number(mapping, "display_pt", where),
        cover_title_pt=_positive_number(mapping, "cover_title_pt", where),
        title_pt=_positive_number(mapping, "title_pt", where),
        cover_subtitle_pt=_positive_number(mapping, "cover_subtitle_pt", where),
        body_pt=_positive_number(mapping, "body_pt", where),
        metric_pt=_positive_number(mapping, "metric_pt", where),
        caption_pt=_positive_number(mapping, "caption_pt", where),
        label_pt=_positive_number(mapping, "label_pt", where),
        kicker_pt=_positive_number(mapping, "kicker_pt", where),
        author_pt=_positive_number(mapping, "author_pt", where),
        affiliation_pt=_positive_number(mapping, "affiliation_pt", where),
        minimum_pt=_positive_number(mapping, "minimum_pt", where),
        line_height=_positive_number(mapping, "line_height", where),
        cover_title_line_height=_positive_number(mapping, "cover_title_line_height", where),
        title_line_height=_positive_number(mapping, "title_line_height", where),
        cover_subtitle_line_height=_positive_number(mapping, "cover_subtitle_line_height", where),
        author_line_height=_positive_number(mapping, "author_line_height", where),
        kicker_line_height=_positive_number(mapping, "kicker_line_height", where),
        label_line_height=_positive_number(mapping, "label_line_height", where),
        caption_line_height=_positive_number(mapping, "caption_line_height", where),
        metric_line_height=_positive_number(mapping, "metric_line_height", where),
        tracking_em=_number(mapping, "tracking_em", where),
        kicker_tracking_em=_positive_number(mapping, "kicker_tracking_em", where),
    )


def _validate_table(mapping: Mapping[str, object], where: str) -> TableData:
    _require_exact(
        mapping,
        (
            "header_bold",
            "first_column_bold",
            "header_fill",
            "body_fill",
            "body_alt_fill",
            "body_color",
            "border_emu",
            "padding_left_emu",
            "padding_right_emu",
            "padding_top_emu",
            "padding_bottom_emu",
            "header_size_pt",
            "header_row_height_pt",
            "body_row_height_pt",
            "variants",
        ),
        where,
    )
    raw_variants = _mapping(mapping["variants"], f"{where}.variants")
    _require_exact(raw_variants, _TABLE_VARIANTS, f"{where}.variants")
    variants: dict[str, TableVariantData] = {}
    for name in _TABLE_VARIANTS:
        variant_where = f"{where}.variants.{name}"
        variant = _mapping(raw_variants[name], variant_where)
        _require_exact(variant, ("size_pt",), variant_where)
        variants[name] = TableVariantData(
            size_pt=_positive_number(variant, "size_pt", variant_where),
        )
    return TableData(
        header_bold=_boolean(mapping, "header_bold", where),
        first_column_bold=_boolean(mapping, "first_column_bold", where),
        header_fill=_hex(mapping, "header_fill", where),
        body_fill=_hex(mapping, "body_fill", where),
        body_alt_fill=_hex(mapping, "body_alt_fill", where),
        body_color=_hex(mapping, "body_color", where),
        border_emu=_integer(mapping, "border_emu", where),
        padding_left_emu=_integer(mapping, "padding_left_emu", where),
        padding_right_emu=_integer(mapping, "padding_right_emu", where),
        padding_top_emu=_integer(mapping, "padding_top_emu", where),
        padding_bottom_emu=_integer(mapping, "padding_bottom_emu", where),
        header_size_pt=_positive_number(mapping, "header_size_pt", where),
        header_row_height_pt=_positive_number(mapping, "header_row_height_pt", where),
        body_row_height_pt=_positive_number(mapping, "body_row_height_pt", where),
        variants=variants,
    )


def _validate_quote(mapping: Mapping[str, object], where: str) -> QuoteData:
    _require_exact(mapping, ("size_pt", "italic"), where)
    return QuoteData(
        size_pt=_positive_number(mapping, "size_pt", where),
        italic=_boolean(mapping, "italic", where),
    )


def _validate_grid(mapping: Mapping[str, object], where: str) -> GridData:
    _require_exact(
        mapping,
        (
            "columns",
            "gutter_emu",
            "margin_left_emu",
            "margin_right_emu",
            "margin_top_emu",
            "margin_bottom_emu",
            "row_gap_emu",
            "slide_width_emu",
            "slide_height_emu",
        ),
        where,
    )
    columns = _integer(mapping, "columns", where)
    if columns != 12:
        raise DesignTokenError(f"{where}.columns wajib bernilai 12")
    return GridData(
        columns=columns,
        gutter_emu=_integer(mapping, "gutter_emu", where),
        margin_left_emu=_integer(mapping, "margin_left_emu", where),
        margin_right_emu=_integer(mapping, "margin_right_emu", where),
        margin_top_emu=_integer(mapping, "margin_top_emu", where),
        margin_bottom_emu=_integer(mapping, "margin_bottom_emu", where),
        row_gap_emu=_integer(mapping, "row_gap_emu", where),
        slide_width_emu=_integer(mapping, "slide_width_emu", where),
        slide_height_emu=_integer(mapping, "slide_height_emu", where),
    )


def _validate_spacing(mapping: Mapping[str, object], where: str) -> SpacingData:
    _require_exact(
        mapping,
        ("sm_emu", "md_emu", "lg_emu", "card_padding_emu", "divider_emu"),
        where,
    )
    return SpacingData(
        sm_emu=_integer(mapping, "sm_emu", where),
        md_emu=_integer(mapping, "md_emu", where),
        lg_emu=_integer(mapping, "lg_emu", where),
        card_padding_emu=_integer(mapping, "card_padding_emu", where),
        divider_emu=_integer(mapping, "divider_emu", where),
    )


def _validate_radius(mapping: Mapping[str, object], where: str) -> RadiusData:
    _require_exact(mapping, ("sm_emu", "md_emu", "lg_emu"), where)
    return RadiusData(
        sm_emu=_integer(mapping, "sm_emu", where),
        md_emu=_integer(mapping, "md_emu", where),
        lg_emu=_integer(mapping, "lg_emu", where),
    )


def _validate_card(mapping: Mapping[str, object], where: str) -> CardData:
    _require_exact(
        mapping,
        ("fill", "border_emu", "padding_x_emu", "padding_y_emu", "radius_ratio"),
        where,
    )
    return CardData(
        fill=_hex(mapping, "fill", where),
        border_emu=_integer(mapping, "border_emu", where),
        padding_x_emu=_integer(mapping, "padding_x_emu", where),
        padding_y_emu=_integer(mapping, "padding_y_emu", where),
        radius_ratio=_positive_number(mapping, "radius_ratio", where),
    )


def _validate_cards(mapping: Mapping[str, object], where: str) -> CardsData:
    _require_exact(
        mapping,
        (
            "kicker_top_emu",
            "kicker_height_emu",
            "title_top_emu",
            "title_height_emu",
            "body_top_emu",
            "body_height_emu",
            "metric_top_emu",
            "metric_height_emu",
            "metric_label_top_emu",
            "metric_label_height_emu",
            "source_top_emu",
            "source_height_emu",
            "typography",
        ),
        where,
    )
    typography_where = f"{where}.typography"
    typography = _mapping(mapping["typography"], typography_where)
    _require_exact(
        typography,
        (
            "kicker_pt",
            "title_pt",
            "body_pt",
            "metric_pt",
            "metric_label_pt",
            "source_pt",
        ),
        typography_where,
    )
    return CardsData(
        kicker_top_emu=_integer(mapping, "kicker_top_emu", where),
        kicker_height_emu=_integer(mapping, "kicker_height_emu", where),
        title_top_emu=_integer(mapping, "title_top_emu", where),
        title_height_emu=_integer(mapping, "title_height_emu", where),
        body_top_emu=_integer(mapping, "body_top_emu", where),
        body_height_emu=_integer(mapping, "body_height_emu", where),
        metric_top_emu=_integer(mapping, "metric_top_emu", where),
        metric_height_emu=_integer(mapping, "metric_height_emu", where),
        metric_label_top_emu=_integer(mapping, "metric_label_top_emu", where),
        metric_label_height_emu=_integer(mapping, "metric_label_height_emu", where),
        source_top_emu=_integer(mapping, "source_top_emu", where),
        source_height_emu=_integer(mapping, "source_height_emu", where),
        typography=CardTypographyData(
            kicker_pt=_positive_number(typography, "kicker_pt", typography_where),
            title_pt=_positive_number(typography, "title_pt", typography_where),
            body_pt=_positive_number(typography, "body_pt", typography_where),
            metric_pt=_positive_number(typography, "metric_pt", typography_where),
            metric_label_pt=_positive_number(
                typography,
                "metric_label_pt",
                typography_where,
            ),
            source_pt=_positive_number(typography, "source_pt", typography_where),
        ),
    )


def _validate_card_role(mapping: Mapping[str, object], where: str) -> CardRoleData:
    """Validasi rect satu peran teks kartu; left dan width opsional."""
    allowed = (*CARD_ROLE_REQUIRED_KEYS, *CARD_ROLE_OPTIONAL_KEYS)
    missing = [key for key in CARD_ROLE_REQUIRED_KEYS if key not in mapping]
    if missing:
        raise DesignTokenError(f"{where} kehilangan kunci: {', '.join(missing)}")
    unexpected = [key for key in mapping if key not in allowed]
    if unexpected:
        raise DesignTokenError(f"{where} memuat kunci tak dikenal: {', '.join(unexpected)}")
    return CardRoleData(
        top_emu=_nonnegative_integer(mapping, "top_emu", where),
        height_emu=_integer(mapping, "height_emu", where),
        left_emu=(_nonnegative_integer(mapping, "left_emu", where) if "left_emu" in mapping else 0),
        width_emu=(
            _nonnegative_integer(mapping, "width_emu", where) if "width_emu" in mapping else 0
        ),
    )


def _validate_card_stack(mapping: Mapping[str, object], where: str) -> CardStackData:
    """Validasi geometri tujuh peran teks satu layout kartu."""
    _require_exact(mapping, CARD_STACK_ROLES, where)
    roles = {
        role: _validate_card_role(_mapping(mapping[role], f"{where}.{role}"), f"{where}.{role}")
        for role in CARD_STACK_ROLES
    }
    return CardStackData(
        kicker=roles["kicker"],
        title=roles["title"],
        body=roles["body"],
        bullets=roles["bullets"],
        metric=roles["metric"],
        metric_label=roles["metric_label"],
        source=roles["source"],
    )


def _validate_split_cards(mapping: Mapping[str, object], where: str) -> SplitCardsData:
    """Validasi geometri empat peran kartu image-split-cards.

    Kartu 2,35 in tidak menyediakan slot metric, metric label, atau source.
    Schema melarang body dan bullets ditulis bersamaan pada layout ini, jadi
    kedua peran wajib memakai rect yang sama; token yang memisahkannya akan
    membuat aturan itu bohong.
    """
    _require_exact(mapping, SPLIT_CARD_ROLES, where)
    roles = {
        role: _validate_card_role(_mapping(mapping[role], f"{where}.{role}"), f"{where}.{role}")
        for role in SPLIT_CARD_ROLES
    }
    if roles["body"] != roles["bullets"]:
        raise DesignTokenError(f"{where}.bullets wajib memakai rect yang sama dengan body")
    return SplitCardsData(
        kicker=roles["kicker"],
        title=roles["title"],
        body=roles["body"],
        bullets=roles["bullets"],
    )


def _validate_toc(mapping: Mapping[str, object], where: str) -> TocData:
    """Validasi token baris TOC bernomor."""
    _require_exact(
        mapping,
        ("number_pt", "label_pt", "number_width_emu", "divider_emu"),
        where,
    )
    return TocData(
        number_pt=_positive_number(mapping, "number_pt", where),
        label_pt=_positive_number(mapping, "label_pt", where),
        number_width_emu=_integer(mapping, "number_width_emu", where),
        divider_emu=_integer(mapping, "divider_emu", where),
    )


def _validate_list(mapping: Mapping[str, object], where: str) -> ListData:
    """Validasi token baris layout list bernomor."""
    _require_exact(
        mapping,
        ("number_pt", "text_pt", "number_width_emu", "divider_emu"),
        where,
    )
    return ListData(
        number_pt=_positive_number(mapping, "number_pt", where),
        text_pt=_positive_number(mapping, "text_pt", where),
        number_width_emu=_integer(mapping, "number_width_emu", where),
        divider_emu=_integer(mapping, "divider_emu", where),
    )


def _validate_slide_number(mapping: Mapping[str, object], where: str) -> SlideNumberData:
    _require_exact(
        mapping,
        ("left_emu", "top_emu", "width_emu", "height_emu", "size_pt"),
        where,
    )
    return SlideNumberData(
        left_emu=_integer(mapping, "left_emu", where),
        top_emu=_integer(mapping, "top_emu", where),
        width_emu=_integer(mapping, "width_emu", where),
        height_emu=_integer(mapping, "height_emu", where),
        size_pt=_positive_number(mapping, "size_pt", where),
    )


def _validate_cover_geometry(mapping: Mapping[str, object], where: str) -> CoverGeometryData:
    _require_exact(
        mapping,
        ("bar_width_emu", "rule_width_emu", "rule_height_emu", "rule_gap_emu"),
        where,
    )
    return CoverGeometryData(
        bar_width_emu=_integer(mapping, "bar_width_emu", where),
        rule_width_emu=_integer(mapping, "rule_width_emu", where),
        rule_height_emu=_integer(mapping, "rule_height_emu", where),
        rule_gap_emu=_integer(mapping, "rule_gap_emu", where),
    )


def _validate_shadow(mapping: Mapping[str, object], where: str) -> ShadowData:
    _require_exact(mapping, ("card", "overlay", "none"), where)
    return ShadowData(
        card=_text(mapping, "card", where),
        overlay=_text(mapping, "overlay", where),
        none=_text(mapping, "none", where),
    )


def _validate_chart_defaults(mapping: Mapping[str, object], where: str) -> ChartDefaultsData:
    _require_exact(mapping, ("series", "grid", "axis", "legend"), where)
    series = _hex_sequence(mapping, "series", where, 4)
    return ChartDefaultsData(
        series=(series[0], series[1], series[2], series[3]),
        grid=_hex(mapping, "grid", where),
        axis=_hex(mapping, "axis", where),
        legend=_hex(mapping, "legend", where),
    )


def _validate_code(mapping: Mapping[str, object], where: str) -> CodeData:
    _require_exact(mapping, ("family", "size_pt", "filename_pt", "line_height"), where)
    return CodeData(
        family=_text(mapping, "family", where),
        size_pt=_positive_number(mapping, "size_pt", where),
        filename_pt=_positive_number(mapping, "filename_pt", where),
        line_height=_positive_number(mapping, "line_height", where),
    )


def load_tokens() -> TokensData:
    """Muat dan validasi token dasar dari data package."""
    data = _mapping(_read_yaml(TOKENS_PATH), "tokens")
    _require_exact(data, _TOKEN_KEYS, "tokens")
    schema = _text(data, "schema", "tokens")
    if schema != TOKENS_SCHEMA:
        raise DesignTokenError(f"tokens.schema wajib bernilai {TOKENS_SCHEMA!r}")
    return TokensData(
        schema=schema,
        colors=_validate_colors(_mapping(data["colors"], "tokens.colors"), "tokens.colors"),
        typography=_validate_typography(
            _mapping(data["typography"], "tokens.typography"), "tokens.typography"
        ),
        table=_validate_table(_mapping(data["table"], "tokens.table"), "tokens.table"),
        grid=_validate_grid(_mapping(data["grid"], "tokens.grid"), "tokens.grid"),
        spacing=_validate_spacing(_mapping(data["spacing"], "tokens.spacing"), "tokens.spacing"),
        radius=_validate_radius(_mapping(data["radius"], "tokens.radius"), "tokens.radius"),
        card=_validate_card(_mapping(data["card"], "tokens.card"), "tokens.card"),
        cards=_validate_cards(_mapping(data["cards"], "tokens.cards"), "tokens.cards"),
        cards2=_validate_card_stack(
            _mapping(data["cards2"], "tokens.cards2"),
            "tokens.cards2",
        ),
        split_cards=_validate_split_cards(
            _mapping(data["split_cards"], "tokens.split_cards"),
            "tokens.split_cards",
        ),
        toc=_validate_toc(_mapping(data["toc"], "tokens.toc"), "tokens.toc"),
        list=_validate_list(_mapping(data["list"], "tokens.list"), "tokens.list"),
        cover=_validate_cover_geometry(_mapping(data["cover"], "tokens.cover"), "tokens.cover"),
        slide_number=_validate_slide_number(
            _mapping(data["slide_number"], "tokens.slide_number"),
            "tokens.slide_number",
        ),
        shadow=_validate_shadow(_mapping(data["shadow"], "tokens.shadow"), "tokens.shadow"),
        chart=_validate_chart_defaults(_mapping(data["chart"], "tokens.chart"), "tokens.chart"),
        code=_validate_code(_mapping(data["code"], "tokens.code"), "tokens.code"),
        quote=_validate_quote(_mapping(data["quote"], "tokens.quote"), "tokens.quote"),
    )


def _validate_theme(entry: Mapping[str, object], name: str) -> ThemeData:
    where = f"themes.themes.{name}"
    _require_exact(entry, _THEME_KEYS, where)
    mode = _text(entry, "mode", where)
    if mode != "light":
        raise DesignTokenError(f"{where}.mode wajib bernilai 'light'")
    colors = _mapping(entry["colors"], f"{where}.colors")
    _require_exact(colors, _THEME_COLOR_KEYS, f"{where}.colors")
    cover = _mapping(entry["cover"], f"{where}.cover")
    _require_exact(cover, ("from", "mid", "to"), f"{where}.cover")
    cover_data: CoverData = {
        "from": _hex(cover, "from", f"{where}.cover"),
        "mid": _hex(cover, "mid", f"{where}.cover"),
        "to": _hex(cover, "to", f"{where}.cover"),
    }
    chart = _mapping(entry["chart"], f"{where}.chart")
    _require_exact(chart, ("series", "grid", "axis", "legend"), f"{where}.chart")
    series = _hex_sequence(chart, "series", f"{where}.chart", 4)
    return ThemeData(
        label=_text(entry, "label", where),
        mode=mode,
        colors=ThemeColorsData(
            accent=_hex(colors, "accent", f"{where}.colors"),
            accent_deep=_hex(colors, "accent_deep", f"{where}.colors"),
            accent_soft=_hex(colors, "accent_soft", f"{where}.colors"),
            accent_line=_hex(colors, "accent_line", f"{where}.colors"),
            accent_ink=_hex(colors, "accent_ink", f"{where}.colors"),
        ),
        cover=cover_data,
        chart=ThemeChartData(
            series=(series[0], series[1], series[2], series[3]),
            grid=_hex(chart, "grid", f"{where}.chart"),
            axis=_hex(chart, "axis", f"{where}.chart"),
            legend=_hex(chart, "legend", f"{where}.chart"),
        ),
    )


def load_themes() -> ThemesData:
    """Muat dan validasi seluruh theme yang didukung."""
    data = _mapping(_read_yaml(THEMES_PATH), "themes")
    _require_exact(data, ("schema", "default", "themes"), "themes")
    schema = _text(data, "schema", "themes")
    if schema != THEMES_SCHEMA:
        raise DesignTokenError(f"themes.schema wajib bernilai {THEMES_SCHEMA!r}")
    default = _text(data, "default", "themes")
    if default != THEME_NAMES[0]:
        raise DesignTokenError(f"themes.default wajib bernilai {THEME_NAMES[0]!r}")
    raw_themes = _mapping(data["themes"], "themes.themes")
    if tuple(raw_themes) != THEME_NAMES:
        expected = ", ".join(THEME_NAMES)
        raise DesignTokenError(f"themes.themes wajib berisi tepat: {expected}")
    themes = {
        name: _validate_theme(_mapping(raw_themes[name], f"themes.themes.{name}"), name)
        for name in THEME_NAMES
    }
    return ThemesData(schema=schema, default=default, themes=themes)


def theme_names() -> tuple[str, ...]:
    """Kembalikan nama theme yang tersedia sesuai urutan data."""
    return tuple(load_themes()["themes"])


def load_theme(name: str) -> tuple[TokensData, ThemeData]:
    """Muat token dasar dan satu theme bernama."""
    themes = load_themes()
    try:
        entry = themes["themes"][name]
    except KeyError as exc:
        available = ", ".join(themes["themes"])
        raise DesignTokenError(
            f"unknown theme (theme tidak dikenal): {name!r}; pilihan yang tersedia: {available}"
        ) from exc
    return load_tokens(), entry
