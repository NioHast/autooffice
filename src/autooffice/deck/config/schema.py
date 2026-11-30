"""Validasi schema deck dan pembentukan IR."""

import math
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Never
from urllib.parse import urlsplit

from ..errors import DECK_SCHEMA, DECK_UNKNOWN_KEY, DeckError
from ..math.text import split_math
from ..model.ir import BlockIR, CardIR, ChartIR, DeckIR, SeriesIR, SlideIR
from ..template.spec import LAYOUT_NAMES, LIST_ROWS, TOC_GROUP_ROWS, Spec, default_spec

SCHEMA_ID = "autooffice.deck/v2"
THEME_NAMES: tuple[str, ...] = ("indigo", "hitam")
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
CHART_KINDS: tuple[str, ...] = ("bar", "line", "donut")
CHART_ORIENTATIONS: tuple[str, ...] = ("vertical", "horizontal")
METRIC_STATUSES: tuple[str, ...] = ("neutral", "success", "warning", "danger")
TABLE_SIZES: tuple[str, ...] = ("s", "m", "l")
MAX_TABLE_COLUMNS = 12
MAX_TABLE_ROWS = 30
SLIDE_ID_PATTERN = re.compile(r"^s[0-9]{2,}$")
SLIDE_FIELDS = frozenset({"id", "layout", "note", "notes"})
KICKER_SLOT = "kicker"
COVER_FIELDS = frozenset({"role"})
CARDS_LAYOUT = "cards-3"
SHARED_CARD_TEXT_LAYOUT = "image-split-cards"
CARD_LAYOUT_COUNTS: dict[str, int] = {
    "cards-3": 3,
    "cards-2": 2,
    "image-split-cards": 2,
}
CARD_BULLETS_MAX = 6
TOC_GROUP_ITEMS_MAX = TOC_GROUP_ROWS
LIST_ITEMS_MIN = 1
LIST_ITEMS_MAX = LIST_ROWS
CARD_FIELD_ORDER: tuple[str, ...] = (
    "kicker",
    "title",
    "body",
    "bullets",
    "metric",
    "metric_label",
    "source",
)
CARD_FIELDS = frozenset(CARD_FIELD_ORDER)
CARDS3_FIELDS = CARD_FIELDS - {"bullets"}
SPLIT_CARDS_FIELDS = frozenset({"kicker", "title", "body", "bullets"})
META_FIELDS = frozenset(
    {
        "title",
        "author",
        "subtitle",
        "organization",
        "date",
        "language",
        "description",
    }
)
META_OPTIONAL_FIELDS: tuple[str, ...] = (
    "subtitle",
    "organization",
    "date",
    "language",
    "description",
)
THEME_FIELDS = frozenset({"name"})
BLOCK_FIELDS = frozenset(
    {
        "type",
        "blocks",
        "rows",
        "span",
        "image",
        "code",
        "quote",
        "divider",
        "spacer",
    }
)


@dataclass(frozen=True, slots=True)
class AreaRule:
    """Kontrak satu field area yang diturunkan dari spec template."""

    name: str
    kind: str
    kinds: tuple[str, ...] = ()
    required: bool = False
    status: bool = False

    @property
    def accepted_kinds(self) -> tuple[str, ...]:
        """Kind author yang diterima area."""
        return self.kinds if self.kinds else (self.kind,)


def layout_rules(spec: Spec) -> dict[str, tuple[AreaRule, ...]]:
    """Turunkan field area per layout dari spec; area pendukung dilewati."""
    rules: dict[str, tuple[AreaRule, ...]] = {}
    for layout in spec.layouts:
        areas: list[AreaRule] = []
        for area in layout.areas:
            slot = spec.slots[area.name]
            if not slot.field:
                continue
            areas.append(
                AreaRule(
                    name=area.name,
                    kind=slot.kind,
                    kinds=slot.accepted_kinds,
                    required=slot.required,
                    status=slot.status,
                )
            )
        rules[layout.layout_id] = tuple(areas)
    return rules


def min_one_groups(spec: Spec) -> dict[str, tuple[tuple[str, ...], ...]]:
    """Kelompokkan field area yang berbagi ``min_one`` per layout."""
    groups: dict[str, tuple[tuple[str, ...], ...]] = {}
    for layout in spec.layouts:
        by_name: dict[str, list[str]] = {}
        for area in layout.areas:
            slot = spec.slots[area.name]
            if not slot.field or slot.min_one is None:
                continue
            by_name.setdefault(slot.min_one, []).append(area.name)
        groups[layout.layout_id] = tuple(tuple(items) for items in by_name.values())
    return groups


DEFAULT_SPEC = default_spec()
LAYOUT_RULES: dict[str, tuple[AreaRule, ...]] = layout_rules(DEFAULT_SPEC)
MIN_ONE_GROUPS = min_one_groups(DEFAULT_SPEC)
BLOCK_KINDS = {
    "text": "text",
    "bullets": "bullets",
    "metric": "metric",
    "table": "table",
    "chart": "chart",
    "image": "image",
    "point": "text",
    "step": "text",
    "matrix": "matrix",
    "code": "code",
    "quote": "quote",
    "toc_group": "toc_group",
    "list_items": "list_items",
}


def _fail(code: str, path: str, message: str) -> Never:
    """Lempar error domain dengan kode dan path field."""
    raise DeckError(code, message, path=path or "$")


def _field(path: str, name: str) -> str:
    """Path field turunan dari mapping."""
    return f"{path}.{name}" if path else name


def _item(path: str, index: int) -> str:
    """Path item turunan dari array."""
    return f"{path}[{index}]"


def _mapping(value: object, path: str) -> dict[str, object]:
    """Validasi mapping dengan kunci teks."""
    if not isinstance(value, Mapping):
        _fail(DECK_SCHEMA, path, "wajib berupa mapping")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            _fail(DECK_SCHEMA, path, "kunci mapping wajib berupa teks")
        result[key] = item
    return result


def _items(value: object, path: str) -> list[object]:
    """Validasi array YAML."""
    if not isinstance(value, (list, tuple)):
        _fail(DECK_SCHEMA, path, "wajib berupa array")
    return list(value)


def _require(mapping: Mapping[str, object], key: str, path: str) -> object:
    """Ambil field wajib atau lempar error path field."""
    if key not in mapping:
        _fail(DECK_SCHEMA, _field(path, key), "wajib diisi")
    return mapping[key]


def _text(value: object, path: str) -> str:
    """Validasi teks tidak kosong."""
    if not isinstance(value, str):
        _fail(DECK_SCHEMA, path, "wajib berupa teks")
    text = value.strip()
    if not text:
        _fail(DECK_SCHEMA, path, "wajib berisi teks tidak kosong")
    return text


def _speaker_note(value: object, path: str) -> str | None:
    """Validasi note speaker: teks tidak kosong atau false untuk kosong."""
    if value is False:
        return None
    if isinstance(value, str):
        return _text(value, path)
    _fail(DECK_SCHEMA, path, "wajib berupa teks atau false")


def _math_text(value: object, path: str) -> str:
    """Validasi teks tampil sekaligus pasangan dolar math."""
    text = _text(value, path)
    split_math(text, path=path)
    return text


def _integer(value: object, path: str) -> int:
    """Validasi bilangan bulat murni."""
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(DECK_SCHEMA, path, "wajib berupa bilangan bulat")
    return value


def _number(value: object, path: str) -> float:
    """Validasi angka finite."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(DECK_SCHEMA, path, "wajib berupa angka")
    number = float(value)
    if not math.isfinite(number):
        _fail(DECK_SCHEMA, path, "wajib berupa angka finite")
    return number


def _reject_unknown(mapping: Mapping[str, object], allowed: frozenset[str], path: str) -> None:
    """Tolak setiap kunci di luar kontrak."""
    for key in sorted(mapping):
        if key in allowed:
            continue
        note = " (field blok tidak didukung)" if key in BLOCK_FIELDS else ""
        _fail(DECK_UNKNOWN_KEY, _field(path, key), f"kunci tidak dikenal{note}")


def _string_list(
    value: object,
    path: str,
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> tuple[str, ...]:
    """Validasi array string tidak kosong dengan batas opsional."""
    raw = _items(value, path)
    if len(raw) < minimum:
        _fail(DECK_SCHEMA, path, f"wajib berisi minimal {minimum} item")
    if maximum is not None and len(raw) > maximum:
        _fail(DECK_SCHEMA, path, f"wajib berisi maksimal {maximum} item")
    return tuple(_text(item, _item(path, index)) for index, item in enumerate(raw))


def _math_list(
    value: object,
    path: str,
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> tuple[str, ...]:
    """Validasi array teks tampil beserta pasangan dolar math."""
    items = _string_list(value, path, minimum=minimum, maximum=maximum)
    for index, item in enumerate(items):
        split_math(item, path=_item(path, index))
    return items


def _meta(value: object) -> dict[str, str]:
    """Validasi metadata deck."""
    mapping = _mapping(value, "meta")
    _reject_unknown(mapping, META_FIELDS, "meta")
    result = {
        "title": _text(_require(mapping, "title", "meta"), "meta.title"),
        "author": _text(_require(mapping, "author", "meta"), "meta.author"),
    }
    for key in META_OPTIONAL_FIELDS:
        if key in mapping:
            result[key] = _text(mapping[key], f"meta.{key}")
    return result


def _theme(value: object) -> str:
    """Validasi theme dan kembalikan nama theme."""
    mapping = _mapping(value, "theme")
    _reject_unknown(mapping, THEME_FIELDS, "theme")
    name = _text(_require(mapping, "name", "theme"), "theme.name")
    if name not in THEME_NAMES:
        _fail(
            DECK_SCHEMA,
            "theme.name",
            f"theme {name!r} tidak dikenal; pilihan: {', '.join(THEME_NAMES)}",
        )
    return name


def _point_payload(value: object, path: str) -> dict[str, object]:
    """Validasi objek heading dan teks untuk point atau step."""
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"heading", "text"}), path)
    result: dict[str, object] = {}
    if "heading" in mapping:
        result["heading"] = _math_text(mapping["heading"], _field(path, "heading"))
    result["text"] = _math_text(_require(mapping, "text", path), _field(path, "text"))
    return result


def _matrix_payload(value: object, path: str) -> tuple[str, str]:
    """Validasi pasangan heading dan teks wajib untuk satu kuadran matrix."""
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"heading", "text"}), path)
    heading = _math_text(_require(mapping, "heading", path), _field(path, "heading"))
    text = _math_text(_require(mapping, "text", path), _field(path, "text"))
    return heading, text


def _metric_payload(value: object, path: str, *, with_status: bool) -> dict[str, object]:
    """Validasi nilai metric beserta label dan status opsional."""
    allowed = frozenset({"value", "label", "status"} if with_status else {"value", "label"})
    mapping = _mapping(value, path)
    _reject_unknown(mapping, allowed, path)
    result: dict[str, object] = {
        "value": _math_text(_require(mapping, "value", path), _field(path, "value")),
        "label": _math_text(_require(mapping, "label", path), _field(path, "label")),
    }
    if "status" in mapping:
        status = _text(mapping["status"], _field(path, "status"))
        if status not in METRIC_STATUSES:
            _fail(
                DECK_SCHEMA,
                _field(path, "status"),
                f"status {status!r} tidak dikenal; pilihan: {', '.join(METRIC_STATUSES)}",
            )
        result["status"] = status
    return result


def _table_payload(value: object, path: str) -> dict[str, object]:
    """Validasi tabel persegi, ukuran tampil, dan emphasis."""
    mapping = _mapping(value, path)
    _reject_unknown(
        mapping,
        frozenset({"columns", "rows", "emphasis_column", "size"}),
        path,
    )
    size: str | None = None
    if "size" in mapping:
        size = _text(mapping["size"], _field(path, "size"))
        if size not in TABLE_SIZES:
            choices = ", ".join(TABLE_SIZES)
            _fail(
                DECK_SCHEMA,
                _field(path, "size"),
                f"size {size!r} tidak dikenal; pilihan: {choices}",
            )
    columns_path = _field(path, "columns")
    columns = _string_list(
        _require(mapping, "columns", path),
        columns_path,
        maximum=MAX_TABLE_COLUMNS,
    )
    rows_path = _field(path, "rows")
    raw_rows = _items(_require(mapping, "rows", path), rows_path)
    if not raw_rows:
        _fail(DECK_SCHEMA, rows_path, "wajib berisi minimal satu baris")
    if len(raw_rows) > MAX_TABLE_ROWS:
        _fail(DECK_SCHEMA, rows_path, f"wajib berisi maksimal {MAX_TABLE_ROWS} baris")
    rows: list[tuple[str, ...]] = []
    for row_index, raw_row in enumerate(raw_rows):
        row_path = _item(rows_path, row_index)
        cells = _items(raw_row, row_path)
        if len(cells) != len(columns):
            _fail(
                DECK_SCHEMA,
                row_path,
                f"jumlah sel {len(cells)} tidak sama dengan jumlah kolom {len(columns)}",
            )
        rows.append(
            tuple(_text(cell, _item(row_path, cell_index)) for cell_index, cell in enumerate(cells))
        )
    result: dict[str, object] = {"columns": columns, "rows": tuple(rows)}
    if size is not None:
        result["size"] = size
    if "emphasis_column" in mapping:
        emphasis = _integer(
            mapping["emphasis_column"],
            _field(path, "emphasis_column"),
        )
        if not 1 <= emphasis <= len(columns):
            _fail(
                DECK_SCHEMA,
                _field(path, "emphasis_column"),
                f"emphasis_column wajib 1 sampai {len(columns)}, bukan {emphasis}",
            )
        result["emphasis_column"] = emphasis
    return result


def _relative_source(value: object, path: str) -> tuple[str, str]:
    """Validasi path sumber relatif, normalisasi ke ``/``, dan ambil suffix."""
    source = _text(value, path)
    if any(unicodedata.category(character) == "Cc" for character in source):
        _fail(DECK_SCHEMA, path, "source tidak boleh memuat karakter kontrol")
    if source.startswith(("/", "\\")):
        _fail(DECK_SCHEMA, path, "source wajib berupa path relatif")
    try:
        split = urlsplit(source)
    except ValueError:
        _fail(DECK_SCHEMA, path, "source wajib berupa path relatif")
    windows = PureWindowsPath(source)
    if split.scheme or split.netloc or windows.drive or windows.is_absolute():
        _fail(DECK_SCHEMA, path, "source wajib berupa path relatif")
    normalized = source.replace("\\", "/")
    if ".." in normalized.split("/"):
        _fail(DECK_SCHEMA, path, "source tidak boleh memuat '..'")
    return normalized, PurePosixPath(normalized).suffix.lower()


def _image_source(value: object, path: str) -> str:
    """Validasi path gambar relatif dengan format yang didukung."""
    source, suffix = _relative_source(value, path)
    if suffix not in IMAGE_SUFFIXES:
        _fail(
            DECK_SCHEMA,
            path,
            "source gambar wajib berekstensi .png, .jpg, atau .jpeg; "
            "kind diagram tidak lagi didukung, gunakan kind image",
        )
    return source


def _image_payload(value: object, path: str) -> dict[str, object]:
    """Validasi gambar dan alt text."""
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"source", "alt"}), path)
    return {
        "source": _image_source(
            _require(mapping, "source", path),
            _field(path, "source"),
        ),
        "alt": _text(_require(mapping, "alt", path), _field(path, "alt")),
    }


def _reject_diagram_kind(value: object, path: str) -> None:
    """Tolak kind diagram lama dengan arahan pengganti yang eksplisit."""
    if not isinstance(value, Mapping):
        return
    kind = value.get("kind")
    if not isinstance(kind, str) or kind != "diagram":
        return
    _fail(
        DECK_SCHEMA,
        _field(path, "kind"),
        "kind 'diagram' tidak lagi didukung; gunakan kind 'image' dengan berkas PNG atau JPEG",
    )


def _chart_series(
    value: object,
    path: str,
    categories: tuple[str, ...],
) -> tuple[SeriesIR, ...]:
    """Validasi seri chart dan panjang nilai terhadap kategori."""
    raw_series = _items(value, path)
    if not raw_series:
        _fail(DECK_SCHEMA, path, "wajib berisi minimal satu seri")
    result: list[SeriesIR] = []
    for index, raw_item in enumerate(raw_series):
        series_path = _item(path, index)
        series = _mapping(raw_item, series_path)
        _reject_unknown(series, frozenset({"name", "values"}), series_path)
        name = _text(
            _require(series, "name", series_path),
            _field(series_path, "name"),
        )
        values_path = _field(series_path, "values")
        raw_values = _items(_require(series, "values", series_path), values_path)
        if len(raw_values) != len(categories):
            _fail(
                DECK_SCHEMA,
                values_path,
                f"jumlah nilai {len(raw_values)} tidak sama dengan jumlah kategori "
                f"{len(categories)}",
            )
        result.append(
            SeriesIR(
                name=name,
                values=tuple(
                    _number(item, _item(values_path, value_index))
                    for value_index, item in enumerate(raw_values)
                ),
            )
        )
    return tuple(result)


def _chart_kind(mapping: Mapping[str, object], path: str) -> str:
    """Baca dan validasi kind chart."""
    kind = _text(_require(mapping, "kind", path), _field(path, "kind"))
    if kind not in CHART_KINDS:
        _fail(
            DECK_SCHEMA,
            _field(path, "kind"),
            f"kind {kind!r} tidak dikenal; pilihan: {', '.join(CHART_KINDS)}",
        )
    return kind


def _chart_categories(
    mapping: Mapping[str, object],
    path: str,
    kind: str,
) -> tuple[str, ...]:
    """Baca kategori dan terapkan batas khusus chart donut."""
    categories_path = _field(path, "categories")
    categories = _string_list(_require(mapping, "categories", path), categories_path, minimum=2)
    if kind == "donut" and len(categories) > 4:
        _fail(DECK_SCHEMA, categories_path, "chart donut wajib memiliki 2 sampai 4 kategori")
    return categories


def _chart_series_for_kind(
    mapping: Mapping[str, object],
    path: str,
    categories: tuple[str, ...],
    kind: str,
) -> tuple[SeriesIR, ...]:
    """Baca seri chart dan terapkan batas jumlah seri per kind."""
    series_path = _field(path, "series")
    series = _chart_series(_require(mapping, "series", path), series_path, categories)
    if kind == "donut":
        if len(series) != 1:
            _fail(DECK_SCHEMA, series_path, "chart donut wajib memiliki tepat satu seri")
    elif not 1 <= len(series) <= 4:
        _fail(DECK_SCHEMA, series_path, f"chart {kind} wajib memiliki 1 sampai 4 seri")
    return series


def _optional_chart_text(mapping: Mapping[str, object], key: str, path: str) -> str | None:
    """Baca field teks opsional chart."""
    if key not in mapping:
        return None
    return _text(mapping[key], _field(path, key))


def _optional_orientation(mapping: Mapping[str, object], path: str) -> str | None:
    """Baca dan validasi orientation chart bila ada."""
    orientation = _optional_chart_text(mapping, "orientation", path)
    if orientation is None:
        return None
    if orientation not in CHART_ORIENTATIONS:
        _fail(
            DECK_SCHEMA,
            _field(path, "orientation"),
            f"orientation {orientation!r} tidak dikenal; pilihan: {', '.join(CHART_ORIENTATIONS)}",
        )
    return orientation


def _optional_legend(mapping: Mapping[str, object], path: str) -> tuple[str, ...] | None:
    """Baca legend chart opsional."""
    if "legend" not in mapping:
        return None
    return _string_list(mapping["legend"], _field(path, "legend"))


def _chart_payload(value: object, path: str) -> tuple[dict[str, object], ChartIR]:
    """Validasi chart native beserta batas kind, seri, dan kategori."""
    mapping = _mapping(value, path)
    _reject_unknown(
        mapping,
        frozenset({"kind", "alt", "categories", "series", "unit", "orientation", "legend"}),
        path,
    )
    kind = _chart_kind(mapping, path)
    alt = _text(_require(mapping, "alt", path), _field(path, "alt"))
    categories = _chart_categories(mapping, path, kind)
    series = _chart_series_for_kind(mapping, path, categories, kind)
    unit = _optional_chart_text(mapping, "unit", path)
    orientation = _optional_orientation(mapping, path)
    legend = _optional_legend(mapping, path)
    payload: dict[str, object] = {
        "kind": kind,
        "alt": alt,
        "categories": categories,
        "series": tuple({"name": item.name, "values": item.values} for item in series),
    }
    for key, optional in (
        ("unit", unit),
        ("orientation", orientation),
        ("legend", legend),
    ):
        if optional is not None:
            payload[key] = optional
    chart = ChartIR(
        kind=kind,
        alt=alt,
        categories=categories,
        series=series,
        unit=unit,
        orientation=orientation,
        legend=legend,
    )
    return payload, chart


def _code_payload(value: object, path: str) -> dict[str, object]:
    """Validasi blok kode literal; hanya ``text`` yang masuk payload.

    Indentasi dan baris dipertahankan. Karakter tab ditolak karena kapasitas
    code dihitung per kolom monospace dan indentasi wajib memakai spasi.
    ``language`` bukan field payload: payload ``{text, language}`` pada area
    yang menerima text diproses sebagai text lalu ditolak sebagai field asing.
    """
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"text"}), path)
    text_path = _field(path, "text")
    raw_text = _require(mapping, "text", path)
    if not isinstance(raw_text, str):
        _fail(DECK_SCHEMA, text_path, "wajib berupa teks")
    if not raw_text.strip():
        _fail(DECK_SCHEMA, text_path, "wajib berisi teks tidak kosong")
    if "\t" in raw_text:
        _fail(
            DECK_SCHEMA,
            text_path,
            "kode tidak boleh memuat karakter tab; gunakan spasi untuk indentasi",
        )
    return {"text": raw_text}


def _quote_payload(value: object, path: str) -> dict[str, object]:
    """Validasi kutipan beserta sumber opsional.

    Math tidak diproses pada quote, sehingga dolar literal tidak ditafsirkan
    sebagai pasangan math dan tidak perlu di-escape.
    """
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"text", "source"}), path)
    payload: dict[str, object] = {
        "text": _text(_require(mapping, "text", path), _field(path, "text"))
    }
    if "source" in mapping:
        payload["source"] = _text(mapping["source"], _field(path, "source"))
    return payload


def _card_bullets(value: object, path: str) -> tuple[str, ...]:
    """Validasi bullets kartu: 1 sampai 6 butir satu baris tanpa math."""
    items = _string_list(value, path, maximum=CARD_BULLETS_MAX)
    for index, item in enumerate(items):
        if "\n" in item or "\r" in item:
            _fail(
                DECK_SCHEMA,
                _item(path, index),
                "bullet kartu wajib satu baris tanpa newline",
            )
    return items


def _card_item(value: object, path: str, layout: str) -> CardIR:
    """Validasi satu item kartu sebagai teks literal tanpa math.

    ``image-split-cards`` hanya punya kicker, title, body, dan bullets; body
    dan bullets berbagi satu rect sehingga hanya satu dari keduanya boleh
    diisi. Field metric, metric label, dan source ditolak sebagai kunci asing.
    """
    mapping = _mapping(value, path)
    if layout == CARDS_LAYOUT:
        allowed = CARDS3_FIELDS
    elif layout == SHARED_CARD_TEXT_LAYOUT:
        allowed = SPLIT_CARDS_FIELDS
    else:
        allowed = CARD_FIELDS
    _reject_unknown(mapping, allowed, path)
    title = _text(_require(mapping, "title", path), _field(path, "title"))
    body = _text(mapping["body"], _field(path, "body")) if "body" in mapping else None
    bullets = (
        _card_bullets(mapping["bullets"], _field(path, "bullets")) if "bullets" in mapping else ()
    )
    if body is None and not bullets:
        _fail(
            DECK_SCHEMA,
            _field(path, "body"),
            "kartu wajib memuat minimal satu dari body atau bullets",
        )
    if layout == SHARED_CARD_TEXT_LAYOUT and body is not None and bullets:
        _fail(
            DECK_SCHEMA,
            _field(path, "bullets"),
            f"layout {layout} memakai satu area untuk body dan bullets; "
            "tulis salah satu, tidak keduanya",
        )
    optional = {
        key: _text(mapping[key], _field(path, key))
        for key in ("kicker", "metric", "metric_label", "source")
        if key in mapping
    }
    return CardIR(
        title=title,
        body=body,
        bullets=bullets,
        kicker=optional.get("kicker"),
        metric=optional.get("metric"),
        metric_label=optional.get("metric_label"),
        source=optional.get("source"),
    )


def _cards_payload(value: object, path: str, layout: str) -> tuple[CardIR, ...]:
    """Validasi daftar kartu dengan jumlah tetap sesuai layout kartu."""
    count = CARD_LAYOUT_COUNTS[layout]
    items = _items(value, path)
    if len(items) != count:
        _fail(DECK_SCHEMA, path, f"layout {layout} wajib memuat tepat {count} kartu")
    return tuple(_card_item(item, _item(path, index), layout) for index, item in enumerate(items))


def _toc_group_payload(value: object, path: str) -> dict[str, object]:
    """Validasi daftar label satu grup TOC bernomor."""
    return {
        "items": _math_list(
            value,
            path,
            minimum=1,
            maximum=TOC_GROUP_ITEMS_MAX,
        )
    }


def _list_payload(value: object, path: str) -> dict[str, object]:
    """Validasi daftar butir layout list bernomor."""
    return {
        "items": _math_list(
            value,
            path,
            minimum=LIST_ITEMS_MIN,
            maximum=LIST_ITEMS_MAX,
        )
    }


def _item_list_payload(kind: str, value: object, path: str) -> dict[str, object]:
    """Validasi payload daftar teks untuk bullets, TOC, atau list."""
    if kind == "bullets":
        return {"items": _math_list(value, path)}
    if kind == "toc_group":
        return _toc_group_payload(value, path)
    return _list_payload(value, path)


def _text_payload(value: object, path: str) -> dict[str, object]:
    """Validasi payload teks: string langsung atau mapping dengan field ``text``."""
    if not isinstance(value, Mapping):
        return {"text": _math_text(value, path)}
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"text"}), path)
    return {"text": _math_text(_require(mapping, "text", path), _field(path, "text"))}


_TEXT_KINDS = frozenset({"text", "code", "quote"})


def _kind_required(kinds: tuple[str, ...]) -> str:
    """Pesan deterministik saat payload tidak dapat dipetakan ke satu kind."""
    choices = ", ".join(kinds)
    return f"kind wajib diisi karena payload tidak dapat dipetakan ke kind area; pilihan: {choices}"


def _explicit_kind(
    mapping: Mapping[str, object],
    kinds: tuple[str, ...],
    path: str,
) -> tuple[str, object] | None:
    """Ambil ``kind`` eksplisit dan buang field diskriminatornya."""
    if "kind" not in mapping:
        return None
    kind = _text(mapping["kind"], _field(path, "kind"))
    if kind not in kinds:
        choices = ", ".join(kinds)
        _fail(
            DECK_SCHEMA,
            _field(path, "kind"),
            f"kind {kind!r} tidak diterima area ini; pilihan: {choices}",
        )
    return kind, {key: item for key, item in mapping.items() if key != "kind"}


def _discriminator_kind(
    mapping: Mapping[str, object],
    kinds: tuple[str, ...],
    path: str,
) -> str | None:
    """Pilih kind dari diskriminator opsional ``source``."""
    if "source" not in mapping:
        return None
    if "quote" not in kinds:
        _fail(DECK_SCHEMA, path, _kind_required(kinds))
    return "quote"


def _area_payload(rule: AreaRule, value: object, path: str) -> tuple[str, object]:
    """Pilih kind author yang diterima area secara deterministik.

    Aturan: ``kind`` eksplisit selalu menang; tanpa ``kind``, ``source``
    memilih quote; bila tidak ada diskriminator dan area menerima text, payload
    menjadi text; selain itu ``kind`` wajib diisi. ``language`` bukan
    diskriminator, sehingga payload ``{text, language}`` diproses sebagai text
    dan field asing itu ditolak oleh validator text.
    Area dengan satu kind non-teks langsung memakai kind tersebut.
    """
    kinds = rule.accepted_kinds
    if len(kinds) == 1 and kinds[0] not in _TEXT_KINDS:
        return kinds[0], value
    if isinstance(value, str):
        if "text" not in kinds:
            _fail(DECK_SCHEMA, path, _kind_required(kinds))
        return "text", value
    mapping = _mapping(value, path)
    explicit = _explicit_kind(mapping, kinds, path)
    if explicit is not None:
        return explicit
    discriminated = _discriminator_kind(mapping, kinds, path)
    if discriminated is not None:
        return discriminated, value
    if "text" in kinds:
        return "text", value
    _fail(DECK_SCHEMA, path, _kind_required(kinds))


def _block(rule: AreaRule, value: object, path: str) -> BlockIR:
    """Validasi satu field area dan bangun BlockIR."""
    _reject_diagram_kind(value, path)
    kind, payload_value = _area_payload(rule, value, path)
    chart: ChartIR | None = None
    payload: dict[str, object]
    if kind == "text":
        payload = _text_payload(payload_value, path)
    elif kind in {"bullets", "toc_group", "list_items"}:
        payload = _item_list_payload(kind, payload_value, path)
    elif kind == "metric":
        payload = _metric_payload(payload_value, path, with_status=rule.status)
    elif kind in {"point", "step"}:
        payload = _point_payload(payload_value, path)
    elif kind == "table":
        payload = _table_payload(payload_value, path)
    elif kind == "chart":
        payload, chart = _chart_payload(payload_value, path)
    elif kind == "image":
        payload = _image_payload(payload_value, path)
    elif kind == "code":
        payload = _code_payload(payload_value, path)
    elif kind == "quote":
        payload = _quote_payload(payload_value, path)
    else:
        _fail(DECK_SCHEMA, path, f"kind area {kind!r} tidak dapat diisi langsung")
    return BlockIR(slot=rule.name, kind=BLOCK_KINDS[kind], payload=payload, chart=chart)


def _cover_fields(layout: str) -> frozenset[str]:
    """Field tambahan yang hanya diterima cover."""
    return COVER_FIELDS if layout == "cover" else frozenset()


def _cover_role_blocks(
    layout: str,
    mapping: Mapping[str, object],
    path: str,
) -> tuple[BlockIR, ...]:
    """Blok role cover yang tidak punya area sendiri."""
    if layout != "cover" or "role" not in mapping:
        return ()
    payload = _text_payload(mapping["role"], _field(path, "role"))
    return (BlockIR(slot="role", kind="text", payload=payload),)


def _slide_cards(
    layout: str,
    mapping: Mapping[str, object],
    path: str,
) -> tuple[CardIR, ...]:
    """Baca field cards hanya untuk layout yang memakai komposisi kartu."""
    if layout not in CARD_LAYOUT_COUNTS:
        return ()
    return _cards_payload(
        _require(mapping, "cards", path),
        _field(path, "cards"),
        layout,
    )


def _slide_notes(mapping: Mapping[str, object], path: str) -> str | None:
    """Baca note speaker; ``notes`` lama tetap diterima sebagai alias."""
    if "note" in mapping and "notes" in mapping:
        _fail(
            DECK_SCHEMA,
            _field(path, "note"),
            "note dan notes tidak boleh ditulis bersamaan; gunakan note",
        )
    if "note" in mapping:
        return _speaker_note(mapping["note"], _field(path, "note"))
    if "notes" in mapping:
        return _speaker_note(mapping["notes"], _field(path, "notes"))
    return None


def _require_kicker(layout: str, mapping: Mapping[str, object], path: str) -> None:
    """Tegakkan kicker wajib pada semua layout non-cover."""
    if layout == "cover" or KICKER_SLOT in mapping:
        return
    _fail(
        DECK_SCHEMA,
        _field(path, KICKER_SLOT),
        "kicker wajib diisi pada layout non-cover",
    )


def _slide(
    value: object,
    index: int,
    rules_by_layout: Mapping[str, tuple[AreaRule, ...]],
    groups_by_layout: Mapping[str, tuple[tuple[str, ...], ...]],
    layout_names: tuple[str, ...],
) -> SlideIR:
    """Validasi satu slide beserta field area sesuai layout."""
    path = _item("slides", index)
    mapping = _mapping(value, path)
    slide_id = _text(_require(mapping, "id", path), _field(path, "id"))
    if SLIDE_ID_PATTERN.fullmatch(slide_id) is None:
        _fail(
            DECK_SCHEMA,
            _field(path, "id"),
            "id slide wajib berpola ^s[0-9]{2,}$",
        )
    layout = _text(_require(mapping, "layout", path), _field(path, "layout"))
    if layout not in rules_by_layout:
        _fail(
            DECK_SCHEMA,
            _field(path, "layout"),
            f"layout {layout!r} tidak dikenal; pilihan: {', '.join(layout_names)}",
        )
    rules = rules_by_layout[layout]
    extra = {"cards"} if layout in CARD_LAYOUT_COUNTS else set()
    allowed = SLIDE_FIELDS | {rule.name for rule in rules} | _cover_fields(layout) | extra
    _reject_unknown(mapping, frozenset(allowed), path)
    _require_kicker(layout, mapping, path)
    notes = _slide_notes(mapping, path)
    cards = _slide_cards(layout, mapping, path)
    blocks: list[BlockIR] = []
    present: set[str] = set()
    for rule in rules:
        if rule.name in mapping:
            if rule.kind == "matrix":
                heading, text = _matrix_payload(mapping[rule.name], _field(path, rule.name))
                blocks.extend(
                    (
                        BlockIR(
                            slot=f"{rule.name}_heading",
                            kind="text",
                            payload={"text": heading},
                        ),
                        BlockIR(
                            slot=f"{rule.name}_text",
                            kind="text",
                            payload={"text": text},
                        ),
                    )
                )
            else:
                blocks.append(_block(rule, mapping[rule.name], _field(path, rule.name)))
            present.add(rule.name)
        elif rule.required:
            _fail(DECK_SCHEMA, _field(path, rule.name), "wajib diisi")
    blocks.extend(_cover_role_blocks(layout, mapping, path))
    for required_group in groups_by_layout.get(layout, ()):
        if not present.intersection(required_group):
            _fail(
                DECK_SCHEMA,
                _field(path, required_group[0]),
                f"wajib berisi minimal satu dari {', '.join(required_group)}",
            )
    return SlideIR(
        slide_id=slide_id,
        layout=layout,
        order=index,
        blocks=tuple(blocks),
        notes=notes,
        cards=cards,
    )


def validate_deck(value: object, *, spec: Spec | None = None) -> DeckIR:
    """Validasi mapping YAML deck dan kembalikan IR immutable."""
    rules_by_layout = LAYOUT_RULES if spec is None else layout_rules(spec)
    groups_by_layout = MIN_ONE_GROUPS if spec is None else min_one_groups(spec)
    layout_names = LAYOUT_NAMES if spec is None else tuple(rules_by_layout)
    root = _mapping(value, "")
    _reject_unknown(root, frozenset({"schema", "meta", "theme", "slides"}), "")
    schema = _text(_require(root, "schema", ""), "schema")
    if schema != SCHEMA_ID:
        _fail(DECK_SCHEMA, "schema", f"schema wajib {SCHEMA_ID!r}, bukan {schema!r}")
    meta = _meta(_require(root, "meta", ""))
    theme_name = _theme(_require(root, "theme", ""))
    raw_slides = _items(_require(root, "slides", ""), "slides")
    if not raw_slides:
        _fail(DECK_SCHEMA, "slides", "wajib berisi minimal satu slide")
    slides: list[SlideIR] = []
    seen: set[str] = set()
    for index, raw_slide in enumerate(raw_slides):
        slide = _slide(
            raw_slide,
            index,
            rules_by_layout,
            groups_by_layout,
            layout_names,
        )
        if slide.slide_id in seen:
            _fail(
                DECK_SCHEMA,
                _field(_item("slides", index), "id"),
                f"id slide {slide.slide_id!r} duplikat",
            )
        seen.add(slide.slide_id)
        slides.append(slide)
    return DeckIR(
        schema=schema,
        meta=meta,
        theme_name=theme_name,
        slides=tuple(slides),
    )


parse_deck = validate_deck


__all__ = [
    "CARDS_LAYOUT",
    "CARD_BULLETS_MAX",
    "CARD_FIELDS",
    "CARD_FIELD_ORDER",
    "CARD_LAYOUT_COUNTS",
    "CHART_KINDS",
    "CHART_ORIENTATIONS",
    "IMAGE_SUFFIXES",
    "LAYOUT_NAMES",
    "LAYOUT_RULES",
    "LIST_ITEMS_MAX",
    "LIST_ITEMS_MIN",
    "MAX_TABLE_COLUMNS",
    "MAX_TABLE_ROWS",
    "METRIC_STATUSES",
    "SCHEMA_ID",
    "TABLE_SIZES",
    "THEME_NAMES",
    "TOC_GROUP_ITEMS_MAX",
    "AreaRule",
    "layout_rules",
    "min_one_groups",
    "parse_deck",
    "validate_deck",
]
