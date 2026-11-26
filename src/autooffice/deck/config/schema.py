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
from ..model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR

SCHEMA_ID = "autooffice.deck/v2"
LAYOUT_NAMES: tuple[str, ...] = (
    "cover",
    "toc",
    "content",
    "background",
    "flow",
    "kpi",
    "table",
    "chart",
    "diagram",
    "closing",
    "prose",
    "image-full",
    "image-split",
    "chart-split",
    "comparison",
    "matrix",
)
THEME_NAMES: tuple[str, ...] = ("indigo", "hitam")
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp"})
CHART_KINDS: tuple[str, ...] = ("bar", "line", "donut")
CHART_ORIENTATIONS: tuple[str, ...] = ("vertical", "horizontal")
METRIC_STATUSES: tuple[str, ...] = ("neutral", "success", "warning", "danger")
MAX_TABLE_COLUMNS = 12
MAX_TABLE_ROWS = 30
SLIDE_ID_PATTERN = re.compile(r"^s[0-9]{2,}$")
SLIDE_FIELDS = frozenset({"id", "layout", "notes"})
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
class SlotRule:
    """Kontrak satu slot pada satu layout."""

    name: str
    kind: str
    required: bool = False
    status: bool = False


LAYOUT_RULES: dict[str, tuple[SlotRule, ...]] = {
    "cover": (
        SlotRule("kicker", "text"),
        SlotRule("title", "text", required=True),
        SlotRule("subtitle", "text"),
        SlotRule("author", "text", required=True),
        SlotRule("role", "text"),
        SlotRule("summary", "metric"),
    ),
    "toc": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("group1", "bullets"),
        SlotRule("group2", "bullets"),
        SlotRule("group3", "bullets"),
    ),
    "content": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("points", "bullets", required=True),
        SlotRule("note", "text"),
    ),
    "background": (
        SlotRule("kicker", "text"),
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("point1", "point", required=True),
        SlotRule("point2", "point", required=True),
        SlotRule("point3", "point", required=True),
    ),
    "flow": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("step1", "step", required=True),
        SlotRule("step2", "step", required=True),
        SlotRule("step3", "step", required=True),
        SlotRule("step4", "step", required=True),
    ),
    "kpi": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("kpi1", "metric", status=True),
        SlotRule("kpi2", "metric", status=True),
        SlotRule("kpi3", "metric", status=True),
        SlotRule("kpi4", "metric", status=True),
        SlotRule("note", "text"),
    ),
    "table": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("table1", "table", required=True),
        SlotRule("note", "text"),
    ),
    "chart": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("chart1", "chart", required=True),
        SlotRule("note", "text"),
    ),
    "diagram": (
        SlotRule("title", "text", required=True),
        SlotRule("subtitle", "text"),
        SlotRule("diagram1", "diagram", required=True),
    ),
    "closing": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("contact", "text", required=True),
        SlotRule("note", "text"),
    ),
    "prose": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("body", "text", required=True),
        SlotRule("note", "text"),
    ),
    "image-full": (
        SlotRule("title", "text", required=True),
        SlotRule("image1", "image", required=True),
        SlotRule("subtitle", "text"),
        SlotRule("credit", "text"),
    ),
    "image-split": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("body", "text", required=True),
        SlotRule("image1", "image", required=True),
    ),
    "chart-split": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("chart1", "chart", required=True),
        SlotRule("text1", "text", required=True),
        SlotRule("note", "text"),
    ),
    "comparison": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("left_heading", "text", required=True),
        SlotRule("right_heading", "text", required=True),
        SlotRule("left_points", "bullets", required=True),
        SlotRule("right_points", "bullets", required=True),
        SlotRule("note", "text"),
    ),
    "matrix": (
        SlotRule("title", "text", required=True),
        SlotRule("lead", "text"),
        SlotRule("q1", "matrix", required=True),
        SlotRule("q2", "matrix", required=True),
        SlotRule("q3", "matrix", required=True),
        SlotRule("q4", "matrix", required=True),
        SlotRule("note", "text"),
    ),
}
MIN_ONE_OF: dict[str, tuple[str, ...]] = {
    "toc": ("group1", "group2", "group3"),
    "kpi": ("kpi1", "kpi2", "kpi3", "kpi4"),
}
BLOCK_KINDS = {
    "text": "text",
    "bullets": "bullets",
    "metric": "metric",
    "table": "table",
    "chart": "chart",
    "diagram": "diagram",
    "image": "image",
    "point": "text",
    "step": "text",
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


def _math_list(value: object, path: str) -> tuple[str, ...]:
    """Validasi array teks tampil beserta pasangan dolar math."""
    items = _string_list(value, path)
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
    """Validasi tabel persegi dengan batas kolom, baris, dan emphasis."""
    mapping = _mapping(value, path)
    _reject_unknown(
        mapping,
        frozenset({"columns", "rows", "emphasis_column"}),
        path,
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


def _diagram_source(value: object, path: str) -> str:
    """Validasi path diagram relatif berekstensi .puml."""
    source, suffix = _relative_source(value, path)
    if suffix != ".puml":
        _fail(DECK_SCHEMA, path, "source wajib berekstensi .puml")
    return source


def _image_source(value: object, path: str) -> str:
    """Validasi path gambar relatif dengan format yang didukung."""
    source, suffix = _relative_source(value, path)
    if suffix not in IMAGE_SUFFIXES:
        _fail(
            DECK_SCHEMA,
            path,
            "source wajib berekstensi .png, .jpg, .jpeg, atau .webp",
        )
    return source


def _diagram_payload(value: object, path: str) -> dict[str, object]:
    """Validasi diagram dan alt text."""
    mapping = _mapping(value, path)
    _reject_unknown(mapping, frozenset({"source", "alt"}), path)
    return {
        "source": _diagram_source(
            _require(mapping, "source", path),
            _field(path, "source"),
        ),
        "alt": _text(_require(mapping, "alt", path), _field(path, "alt")),
    }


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
        frozenset(
            {"kind", "title", "alt", "categories", "series", "unit", "orientation", "legend"}
        ),
        path,
    )
    kind = _chart_kind(mapping, path)
    title = _text(_require(mapping, "title", path), _field(path, "title"))
    alt = _text(_require(mapping, "alt", path), _field(path, "alt"))
    categories = _chart_categories(mapping, path, kind)
    series = _chart_series_for_kind(mapping, path, categories, kind)
    unit = _optional_chart_text(mapping, "unit", path)
    orientation = _optional_orientation(mapping, path)
    legend = _optional_legend(mapping, path)
    payload: dict[str, object] = {
        "kind": kind,
        "title": title,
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
        title=title,
        alt=alt,
        categories=categories,
        series=series,
        unit=unit,
        orientation=orientation,
        legend=legend,
    )
    return payload, chart


def _block(rule: SlotRule, value: object, path: str) -> BlockIR:
    """Validasi satu field slot dan bangun BlockIR."""
    chart: ChartIR | None = None
    if rule.kind == "text":
        payload: dict[str, object] = {"text": _math_text(value, path)}
    elif rule.kind == "bullets":
        payload = {"items": _math_list(value, path)}
    elif rule.kind == "metric":
        payload = _metric_payload(value, path, with_status=rule.status)
    elif rule.kind in {"point", "step"}:
        payload = _point_payload(value, path)
    elif rule.kind == "table":
        payload = _table_payload(value, path)
    elif rule.kind == "chart":
        payload, chart = _chart_payload(value, path)
    elif rule.kind == "diagram":
        payload = _diagram_payload(value, path)
    else:
        payload = _image_payload(value, path)
    return BlockIR(slot=rule.name, kind=BLOCK_KINDS[rule.kind], payload=payload, chart=chart)


def _slide(value: object, index: int) -> SlideIR:
    """Validasi satu slide beserta field slot sesuai layout."""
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
    if layout not in LAYOUT_RULES:
        _fail(
            DECK_SCHEMA,
            _field(path, "layout"),
            f"layout {layout!r} tidak dikenal; pilihan: {', '.join(LAYOUT_NAMES)}",
        )
    rules = LAYOUT_RULES[layout]
    allowed = SLIDE_FIELDS | {rule.name for rule in rules}
    _reject_unknown(mapping, frozenset(allowed), path)
    notes = None
    if "notes" in mapping:
        notes = _text(mapping["notes"], _field(path, "notes"))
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
    required_group = MIN_ONE_OF.get(layout)
    if required_group is not None and not present.intersection(required_group):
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
    )


def validate_deck(value: object) -> DeckIR:
    """Validasi mapping YAML deck dan kembalikan IR immutable."""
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
        slide = _slide(raw_slide, index)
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
    "CHART_KINDS",
    "CHART_ORIENTATIONS",
    "IMAGE_SUFFIXES",
    "LAYOUT_NAMES",
    "LAYOUT_RULES",
    "MAX_TABLE_COLUMNS",
    "MAX_TABLE_ROWS",
    "METRIC_STATUSES",
    "SCHEMA_ID",
    "THEME_NAMES",
    "SlotRule",
    "parse_deck",
    "validate_deck",
]
