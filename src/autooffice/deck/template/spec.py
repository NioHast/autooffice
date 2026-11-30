"""Loader tunggal spec template deck v2 berbasis grid area dan frame absolut.

Spec menyimpan dua hal terpisah:

- ``grid``: jumlah kolom kanvas.
- ``layouts``: bobot row dan area bernama yang menempati sel grid, atau
  rect absolut pada layout ``frame``.
- ``slots``: metadata tiap nama area, yaitu kind, role, teks contoh, dan
  kewajiban pengisiannya.

Tidak ada koordinat EMU di YAML. Rect area grid dihitung dari bobot row, kolom,
gutter, dan margin theme; rect frame dibaca dari x/y/width/height inci dan
dibatasi kanvas theme oleh :func:`validate_frame_bounds`.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from importlib import resources
from pathlib import Path
from types import MappingProxyType
from typing import Never

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from autooffice.design.theme import Theme
from autooffice.errors import AutoOfficeError

SPEC_PACKAGE = "autooffice.deck"
SPEC_RESOURCE = "data/template-spec.yaml"
SPEC_VERSION = 2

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
    "cards-3",
    "cards-2",
    "image-split-cards",
    "list",
)
SLOT_KINDS: frozenset[str] = frozenset(
    {
        "text",
        "bullets",
        "metric",
        "table",
        "chart",
        "image",
        "point",
        "step",
        "matrix",
        "code",
        "quote",
        "card",
        "toc_group",
        "list_items",
    }
)
ROLE_NAMES: frozenset[str] = frozenset(
    {
        "display",
        "title",
        "subtitle",
        "body",
        "caption",
        "label",
        "kicker",
        "metric",
        "author",
        "affiliation",
    }
)
ALIGN_NAMES: frozenset[str] = frozenset({"left", "center"})
SURFACE_NAMES: frozenset[str] = frozenset({"card"})
TEXT_BOX_NAMES: frozenset[str] = frozenset({"surface"})
ANCHOR_NAMES: frozenset[str] = frozenset({"top", "middle", "bottom"})
TOP_LEVEL_KEYS = frozenset({"version", "grid", "layouts", "slots"})
GRID_KEYS = frozenset({"columns"})
LAYOUT_KEYS = frozenset({"rows", "areas", "align", "frame"})
ROW_KEYS = frozenset({"weight"})
AREA_KEYS = frozenset(
    {
        "name",
        "row",
        "column",
        "column_span",
        "row_span",
        "surface",
        "x",
        "y",
        "width",
        "height",
        "anchor",
        "text_box",
    }
)
FRAME_AREA_KEYS = frozenset({"name", "x", "y", "width", "height", "surface", "anchor", "text_box"})
EMU_PER_INCH = 914400
OVERLAP_TOLERANCE_EMU = 9144
TOC_GROUP_ROWS = 5
LIST_ROWS = 7
SLOT_KEYS = frozenset(
    {
        "type",
        "role",
        "role_text",
        "sample",
        "sample_label",
        "sample_text",
        "sample_kicker",
        "sample_body",
        "sample_bullets",
        "sample_metric",
        "sample_metric_label",
        "sample_source",
        "required",
        "min_one",
        "status",
        "field",
        "accepts",
    }
)


class SpecError(AutoOfficeError):
    """Spec template tidak dapat dibaca atau tidak memenuhi kontrak grid."""

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


@dataclass(frozen=True, slots=True)
class Area:
    """Satu area bernama pada grid atau rect absolut satu layout."""

    name: str
    row: int = 0
    column: int = 0
    column_span: int = 12
    row_span: int = 1
    surface: str | None = None
    rect: tuple[int, int, int, int] | None = None
    anchor: str | None = None
    text_box: str | None = None


@dataclass(frozen=True, slots=True)
class SlotSpec:
    """Metadata satu nama area: kind, role, contoh, dan kewajiban isi."""

    name: str
    kind: str
    role: str
    sample: str
    sample_label: str | None = None
    sample_text: str | None = None
    sample_kicker: str | None = None
    sample_body: str | None = None
    sample_bullets: str | None = None
    sample_metric: str | None = None
    sample_metric_label: str | None = None
    sample_source: str | None = None
    role_text: str = "body"
    required: bool = False
    min_one: str | None = None
    status: bool = False
    field: bool = True
    kinds: tuple[str, ...] = ()

    @property
    def accepted_kinds(self) -> tuple[str, ...]:
        """Kind author yang diterima area; default hanya kind utama."""
        return self.kinds if self.kinds else (self.kind,)


@dataclass(frozen=True, slots=True)
class LayoutSpec:
    """Satu layout: bobot row atau frame absolut, area, dan perataan teks."""

    layout_id: str
    rows: tuple[Fraction, ...]
    areas: tuple[Area, ...]
    align: str = "left"
    frame: bool = False


@dataclass(frozen=True, slots=True)
class Spec:
    """Spec template lengkap: grid, layout, dan metadata slot."""

    version: int
    columns: int
    layouts: tuple[LayoutSpec, ...]
    slots: Mapping[str, SlotSpec]

    def layout(self, layout_id: str) -> LayoutSpec:
        """Kembalikan layout berdasarkan nama."""
        for layout in self.layouts:
            if layout.layout_id == layout_id:
                return layout
        raise KeyError(layout_id)


@dataclass(frozen=True, slots=True)
class NumberedRowLayout:
    """Jumlah baris dan token baris bernomor satu area."""

    rows: int
    number_width_emu: int
    divider_emu: int
    inset_surface: bool


@dataclass(frozen=True, slots=True)
class Grid:
    """Grid kanvas yang dihitung dari token theme."""

    columns: int
    gutter_emu: int
    margin_left_emu: int
    margin_right_emu: int
    margin_top_emu: int
    margin_bottom_emu: int
    row_gap_emu: int
    slide_width_emu: int
    slide_height_emu: int

    @classmethod
    def from_theme(cls, theme: Theme) -> Grid:
        """Bentuk grid dari token grid theme yang sudah di-resolve."""
        tokens = theme.grid
        return cls(
            columns=tokens.columns,
            gutter_emu=tokens.gutter_emu,
            margin_left_emu=tokens.margin_left_emu,
            margin_right_emu=tokens.margin_right_emu,
            margin_top_emu=tokens.margin_top_emu,
            margin_bottom_emu=tokens.margin_bottom_emu,
            row_gap_emu=tokens.row_gap_emu,
            slide_width_emu=tokens.slide_width_emu,
            slide_height_emu=tokens.slide_height_emu,
        )

    @property
    def content_left_emu(self) -> int:
        """Batas kiri area konten."""
        return self.margin_left_emu

    @property
    def content_top_emu(self) -> int:
        """Batas atas area konten."""
        return self.margin_top_emu

    @property
    def content_width_emu(self) -> int:
        """Lebar area konten di antara margin kiri dan kanan."""
        return self.slide_width_emu - self.margin_left_emu - self.margin_right_emu

    @property
    def content_height_emu(self) -> int:
        """Tinggi area konten di antara margin atas dan bawah."""
        return self.slide_height_emu - self.margin_top_emu - self.margin_bottom_emu

    @property
    def content_right_emu(self) -> int:
        """Batas kanan area konten."""
        return self.margin_left_emu + self.content_width_emu

    def span_width(self, span: int) -> int:
        """Hitung lebar ``span`` kolom."""
        numerator = span * self.content_width_emu + (span - self.columns) * self.gutter_emu
        return round(Fraction(numerator, self.columns))

    def column_left(self, start_column: int) -> int:
        """Hitung batas kiri kolom 0-based di dalam area konten."""
        if start_column == self.columns:
            return self.content_right_emu
        numerator = start_column * (self.content_width_emu + self.gutter_emu)
        return self.content_left_emu + round(Fraction(numerator, self.columns))


def _fail(path: str, message: str) -> Never:
    """Lempar error spec dengan path field."""
    raise SpecError(path, message)


def _field(path: str, name: str) -> str:
    """Path field turunan dari mapping."""
    return f"{path}.{name}" if path else name


def _item(path: str, index: int) -> str:
    """Path item turunan dari array."""
    return f"{path}[{index}]"


def _mapping(value: object, path: str) -> dict[str, object]:
    """Validasi mapping dengan kunci teks."""
    if not isinstance(value, Mapping):
        _fail(path, "wajib berupa mapping")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            _fail(path, "kunci mapping wajib berupa teks")
        result[key] = item
    return result


def _items(value: object, path: str) -> list[object]:
    """Validasi array YAML."""
    if not isinstance(value, (list, tuple)):
        _fail(path, "wajib berupa array")
    return list(value)


def _require(mapping: Mapping[str, object], key: str, path: str) -> object:
    """Ambil field wajib atau lempar error path field."""
    if key not in mapping:
        _fail(_field(path, key), "wajib diisi")
    return mapping[key]


def _reject_unknown(mapping: Mapping[str, object], allowed: frozenset[str], path: str) -> None:
    """Tolak setiap kunci di luar kontrak."""
    for key in sorted(mapping):
        if key not in allowed:
            _fail(_field(path, key), "kunci tidak dikenal")


def _text(value: object, path: str) -> str:
    """Validasi teks tidak kosong."""
    if not isinstance(value, str):
        _fail(path, "wajib berupa teks")
    if not value.strip():
        _fail(path, "wajib berisi teks tidak kosong")
    return value


def _boolean(value: object, path: str) -> bool:
    """Validasi boolean murni."""
    if not isinstance(value, bool):
        _fail(path, "wajib berupa boolean")
    return value


def _integer(value: object, path: str) -> int:
    """Validasi bilangan bulat murni."""
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "wajib berupa bilangan bulat")
    return value


def _weight(value: object, path: str) -> Fraction:
    """Validasi bobot row positif dan finite, lalu ubah ke pecahan eksak."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(path, "wajib berupa angka positif")
    if isinstance(value, float) and not math.isfinite(value):
        _fail(path, "wajib berupa angka finite")
    result = Fraction(str(value))
    if result <= 0:
        _fail(path, "wajib lebih besar dari nol")
    return result


def _inches(value: object, path: str, *, positive: bool) -> int:
    """Validasi ukuran inci dan ubah ke EMU."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(path, "wajib berupa angka inci")
    if isinstance(value, float) and not math.isfinite(value):
        _fail(path, "wajib berupa angka finite")
    if positive and value <= 0:
        _fail(path, "wajib lebih besar dari nol")
    if not positive and value < 0:
        _fail(path, "wajib nol atau lebih")
    return round(Fraction(str(value)) * EMU_PER_INCH)


def _parse_text_box(
    mapping: Mapping[str, object],
    surface: str | None,
    path: str,
) -> str | None:
    """Validasi text_box opsional yang hanya berlaku di atas surface card."""
    if "text_box" not in mapping:
        return None
    text_box = _text(mapping["text_box"], _field(path, "text_box"))
    if text_box not in TEXT_BOX_NAMES:
        choices = ", ".join(sorted(TEXT_BOX_NAMES))
        _fail(
            _field(path, "text_box"),
            f"text_box {text_box!r} tidak dikenal; pilihan: {choices}",
        )
    if surface != "card":
        _fail(_field(path, "text_box"), "hanya untuk area dengan surface card")
    return text_box


def _parse_anchor(mapping: Mapping[str, object], path: str) -> str | None:
    """Validasi anchor opsional satu area."""
    if "anchor" not in mapping:
        return None
    anchor = _text(mapping["anchor"], _field(path, "anchor"))
    if anchor not in ANCHOR_NAMES:
        choices = ", ".join(sorted(ANCHOR_NAMES))
        _fail(
            _field(path, "anchor"),
            f"anchor {anchor!r} tidak dikenal; pilihan: {choices}",
        )
    return anchor


CARD_SAMPLE_KEYS: tuple[str, ...] = (
    "sample_kicker",
    "sample_body",
    "sample_bullets",
    "sample_metric",
    "sample_metric_label",
    "sample_source",
)


def _card_samples(mapping: Mapping[str, object], path: str) -> dict[str, str]:
    """Validasi seluruh teks contoh yang membentuk satu kartu."""
    return {key: _text(_require(mapping, key, path), _field(path, key)) for key in CARD_SAMPLE_KEYS}


def _reject_foreign_samples(
    kind: str,
    mapping: Mapping[str, object],
    path: str,
    allowed: tuple[str, ...],
) -> None:
    """Tolak kunci contoh yang bukan milik kind slot."""
    for key in ("sample_label", "sample_text", *CARD_SAMPLE_KEYS):
        if key not in mapping or key in allowed:
            continue
        owner = (
            "card" if key in CARD_SAMPLE_KEYS else "metric" if key == "sample_label" else "matrix"
        )
        _fail(_field(path, key), f"hanya untuk slot {owner}")


def _parse_slot_samples(
    kind: str,
    mapping: Mapping[str, object],
    path: str,
) -> tuple[str | None, str | None, str, dict[str, str] | None]:
    """Validasi sample per kind slot dan role teks matrix."""
    sample_label: str | None = None
    sample_text: str | None = None
    role_text = "body"
    card: dict[str, str] | None = None
    if kind == "metric":
        sample_label = _text(
            _require(mapping, "sample_label", path),
            _field(path, "sample_label"),
        )
        _reject_foreign_samples(kind, mapping, path, ("sample_label",))
    elif kind == "matrix":
        sample_text = _text(
            _require(mapping, "sample_text", path),
            _field(path, "sample_text"),
        )
        if "role_text" in mapping:
            role_text = _text(mapping["role_text"], _field(path, "role_text"))
            if role_text not in ROLE_NAMES:
                choices = ", ".join(sorted(ROLE_NAMES))
                _fail(
                    _field(path, "role_text"),
                    f"role {role_text!r} tidak dikenal; pilihan: {choices}",
                )
        _reject_foreign_samples(kind, mapping, path, ("sample_text", "role_text"))
    elif kind == "card":
        card = _card_samples(mapping, path)
        _reject_foreign_samples(kind, mapping, path, tuple(card))
    else:
        _reject_foreign_samples(kind, mapping, path, ())
    if kind != "matrix" and "role_text" in mapping:
        _fail(_field(path, "role_text"), "hanya untuk slot matrix")
    return sample_label, sample_text, role_text, card


def _parse_slot_flags(
    kind: str,
    mapping: Mapping[str, object],
    path: str,
) -> tuple[bool, str | None, bool, bool]:
    """Validasi required, min_one, status, dan field satu slot."""
    required = False
    if "required" in mapping:
        required = _boolean(mapping["required"], _field(path, "required"))
    min_one: str | None = None
    if "min_one" in mapping:
        min_one = _text(mapping["min_one"], _field(path, "min_one"))
    status = False
    if "status" in mapping:
        status = _boolean(mapping["status"], _field(path, "status"))
        if kind != "metric":
            _fail(_field(path, "status"), "hanya untuk slot metric")
    field = True
    if "field" in mapping:
        field = _boolean(mapping["field"], _field(path, "field"))
    return required, min_one, status, field


def _parse_slot_kinds(
    kind: str,
    mapping: Mapping[str, object],
    path: str,
) -> tuple[str, ...]:
    """Validasi daftar kind author yang diterima satu slot."""
    if "accepts" not in mapping:
        return ()
    accepts_path = _field(path, "accepts")
    raw_kinds = _items(mapping["accepts"], accepts_path)
    if not raw_kinds:
        _fail(accepts_path, "wajib berisi minimal satu kind")
    parsed: list[str] = []
    for index, raw_kind in enumerate(raw_kinds):
        accepted = _text(raw_kind, _item(accepts_path, index))
        if accepted not in SLOT_KINDS:
            choices = ", ".join(sorted(SLOT_KINDS))
            _fail(
                _item(accepts_path, index),
                f"kind {accepted!r} tidak dikenal; pilihan: {choices}",
            )
        parsed.append(accepted)
    if len(parsed) != len(set(parsed)):
        _fail(accepts_path, "memuat kind duplikat")
    if kind not in parsed:
        _fail(accepts_path, f"wajib memuat kind utama {kind!r}")
    return tuple(parsed)


def _parse_slot(name: str, value: object) -> SlotSpec:
    """Validasi metadata satu slot."""
    path = f"slots.{name}"
    mapping = _mapping(value, path)
    _reject_unknown(mapping, SLOT_KEYS, path)
    kind = _text(_require(mapping, "type", path), _field(path, "type"))
    if kind not in SLOT_KINDS:
        choices = ", ".join(sorted(SLOT_KINDS))
        _fail(_field(path, "type"), f"kind {kind!r} tidak dikenal; pilihan: {choices}")
    role = _text(_require(mapping, "role", path), _field(path, "role"))
    if role not in ROLE_NAMES:
        choices = ", ".join(sorted(ROLE_NAMES))
        _fail(_field(path, "role"), f"role {role!r} tidak dikenal; pilihan: {choices}")
    sample = _text(_require(mapping, "sample", path), _field(path, "sample"))
    sample_label, sample_text, role_text, card = _parse_slot_samples(kind, mapping, path)
    required, min_one, status, field = _parse_slot_flags(kind, mapping, path)
    kinds = _parse_slot_kinds(kind, mapping, path)
    return SlotSpec(
        name=name,
        kind=kind,
        role=role,
        sample=sample,
        sample_label=sample_label,
        sample_text=sample_text,
        sample_kicker=None if card is None else card["sample_kicker"],
        sample_body=None if card is None else card["sample_body"],
        sample_bullets=None if card is None else card["sample_bullets"],
        sample_metric=None if card is None else card["sample_metric"],
        sample_metric_label=None if card is None else card["sample_metric_label"],
        sample_source=None if card is None else card["sample_source"],
        role_text=role_text,
        required=required,
        min_one=min_one,
        status=status,
        field=field,
        kinds=kinds,
    )


def _parse_area(index: int, value: object, path: str, *, frame: bool) -> Area:
    """Validasi satu area grid atau frame absolut pada layout."""
    where = _item(f"{path}.areas", index)
    mapping = _mapping(value, where)
    _reject_unknown(mapping, FRAME_AREA_KEYS if frame else AREA_KEYS, where)
    name = _text(_require(mapping, "name", where), _field(where, "name"))
    surface: str | None = None
    if "surface" in mapping:
        surface = _text(mapping["surface"], _field(where, "surface"))
        if surface not in SURFACE_NAMES:
            choices = ", ".join(sorted(SURFACE_NAMES))
            _fail(
                _field(where, "surface"),
                f"surface {surface!r} tidak dikenal; pilihan: {choices}",
            )
    text_box = _parse_text_box(mapping, surface, where)
    anchor = _parse_anchor(mapping, where)
    if frame:
        x = _inches(_require(mapping, "x", where), _field(where, "x"), positive=False)
        y = _inches(_require(mapping, "y", where), _field(where, "y"), positive=False)
        width = _inches(_require(mapping, "width", where), _field(where, "width"), positive=True)
        height = _inches(_require(mapping, "height", where), _field(where, "height"), positive=True)
        return Area(
            name=name,
            surface=surface,
            rect=(x, y, width, height),
            anchor=anchor,
            text_box=text_box,
        )
    row = _integer(_require(mapping, "row", where), _field(where, "row"))
    column = _integer(_require(mapping, "column", where), _field(where, "column"))
    column_span = _integer(
        _require(mapping, "column_span", where),
        _field(where, "column_span"),
    )
    row_span = 1
    if "row_span" in mapping:
        row_span = _integer(mapping["row_span"], _field(where, "row_span"))
    if row < 0:
        _fail(_field(where, "row"), f"wajib nol atau lebih, bukan {row}")
    if column < 0:
        _fail(_field(where, "column"), f"wajib nol atau lebih, bukan {column}")
    if column_span < 1:
        _fail(_field(where, "column_span"), f"wajib minimal satu, bukan {column_span}")
    if row_span < 1:
        _fail(_field(where, "row_span"), f"wajib minimal satu, bukan {row_span}")
    return Area(
        name=name,
        row=row,
        column=column,
        column_span=column_span,
        row_span=row_span,
        surface=surface,
        anchor=anchor,
        text_box=text_box,
    )


def _parse_layout_rows(
    path: str,
    mapping: Mapping[str, object],
) -> list[Fraction]:
    """Validasi daftar row berbobot satu layout."""
    raw_rows = _items(_require(mapping, "rows", path), _field(path, "rows"))
    if not raw_rows:
        _fail(_field(path, "rows"), "wajib berisi minimal satu row")
    rows: list[Fraction] = []
    for index, raw_row in enumerate(raw_rows):
        row_path = _item(f"{path}.rows", index)
        row = _mapping(raw_row, row_path)
        _reject_unknown(row, ROW_KEYS, row_path)
        rows.append(_weight(_require(row, "weight", row_path), _field(row_path, "weight")))
    return rows


def _validate_area_placement(
    area: Area,
    area_path: str,
    columns: int,
    row_count: int,
    slots: Mapping[str, SlotSpec],
) -> None:
    """Validasi area terhadap slot, grid, dan syarat row span matrix."""
    if area.name not in slots:
        _fail(_field(area_path, "name"), f"area {area.name!r} tidak ada di slots")
    if area.rect is not None:
        return
    if area.row + area.row_span > row_count:
        _fail(
            _field(area_path, "row"),
            f"area {area.name!r} melewati {row_count} row layout",
        )
    if area.column + area.column_span > columns:
        _fail(
            _field(area_path, "column"),
            f"area {area.name!r} melewati {columns} kolom grid",
        )
    slot = slots[area.name]
    if slot.kind == "matrix" and area.row_span < 2:
        _fail(
            _field(area_path, "row_span"),
            f"area matrix {area.name!r} wajib menempati minimal dua row",
        )


def _rects_overlap(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> bool:
    """True bila dua rect bertumpuk melebihi toleransi tepi 0,01 in."""
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[0] + first[2], second[0] + second[2])
    bottom = min(first[1] + first[3], second[1] + second[3])
    return right - left > OVERLAP_TOLERANCE_EMU and bottom - top > OVERLAP_TOLERANCE_EMU


def _occupy_area(
    area: Area,
    area_path: str,
    occupied: dict[tuple[int, int], str],
) -> None:
    """Tandai seluruh sel area dan tolak tumpang tindih."""
    for row_index in range(area.row, area.row + area.row_span):
        for column_index in range(area.column, area.column + area.column_span):
            other = occupied.get((row_index, column_index))
            if other is not None:
                _fail(
                    _field(area_path, "name"),
                    f"area {area.name!r} bertumpuk dengan {other!r}",
                )
            occupied[(row_index, column_index)] = area.name


@dataclass(frozen=True, slots=True)
class _LayoutGeometry:
    """Parameter geometri satu layout saat area diparse."""

    columns: int
    rows: tuple[Fraction, ...]
    slots: Mapping[str, SlotSpec]
    frame: bool


def _parse_layout_areas(
    path: str,
    mapping: Mapping[str, object],
    geometry: _LayoutGeometry,
) -> tuple[Area, ...]:
    """Validasi area satu layout beserta keunikan dan tumpang tindihnya."""
    raw_areas = _items(_require(mapping, "areas", path), _field(path, "areas"))
    if not raw_areas:
        _fail(_field(path, "areas"), "wajib berisi minimal satu area")
    areas = tuple(
        _parse_area(index, raw_area, path, frame=geometry.frame)
        for index, raw_area in enumerate(raw_areas)
    )
    names: set[str] = set()
    occupied: dict[tuple[int, int], str] = {}
    rects: list[Area] = []
    for index, area in enumerate(areas):
        area_path = _item(f"{path}.areas", index)
        if area.name in names:
            _fail(_field(area_path, "name"), f"area {area.name!r} duplikat")
        names.add(area.name)
        _validate_area_placement(
            area,
            area_path,
            geometry.columns,
            len(geometry.rows),
            geometry.slots,
        )
        if area.rect is None:
            _occupy_area(area, area_path, occupied)
        else:
            for other in rects:
                if other.rect is not None and _rects_overlap(area.rect, other.rect):
                    _fail(
                        _field(area_path, "name"),
                        f"area {area.name!r} bertumpuk dengan {other.name!r}",
                    )
            rects.append(area)
    return areas


def _parse_layout(
    layout_id: str,
    value: object,
    columns: int,
    slots: Mapping[str, SlotSpec],
) -> LayoutSpec:
    """Validasi satu layout: row/frame, area, rentang, dan tumpang tindih."""
    path = f"layouts.{layout_id}"
    if layout_id not in LAYOUT_NAMES:
        _fail(path, f"layout {layout_id!r} tidak dikenal")
    mapping = _mapping(value, path)
    _reject_unknown(mapping, LAYOUT_KEYS, path)
    frame = False
    if "frame" in mapping:
        frame = _boolean(mapping["frame"], _field(path, "frame"))
    if frame:
        if "rows" in mapping:
            _fail(_field(path, "rows"), "tidak boleh ada pada layout frame")
        rows: list[Fraction] = []
    else:
        rows = _parse_layout_rows(path, mapping)
    geometry = _LayoutGeometry(
        columns=columns,
        rows=tuple(rows),
        slots=slots,
        frame=frame,
    )
    areas = _parse_layout_areas(path, mapping, geometry)
    align = "left"
    if "align" in mapping:
        align = _text(mapping["align"], _field(path, "align"))
        if align not in ALIGN_NAMES:
            choices = ", ".join(sorted(ALIGN_NAMES))
            _fail(_field(path, "align"), f"align {align!r} tidak dikenal; pilihan: {choices}")
    return LayoutSpec(
        layout_id=layout_id,
        rows=tuple(rows),
        areas=areas,
        align=align,
        frame=frame,
    )


def parse_spec(value: object) -> Spec:
    """Validasi mapping spec dan kembalikan :class:`Spec` immutable."""
    root = _mapping(value, "")
    _reject_unknown(root, TOP_LEVEL_KEYS, "")
    version = _integer(_require(root, "version", ""), "version")
    if version != SPEC_VERSION:
        _fail("version", f"wajib {SPEC_VERSION}, bukan {version}")
    grid = _mapping(_require(root, "grid", ""), "grid")
    _reject_unknown(grid, GRID_KEYS, "grid")
    columns = _integer(_require(grid, "columns", "grid"), "grid.columns")
    if columns < 1:
        _fail("grid.columns", f"wajib minimal satu, bukan {columns}")
    raw_slots = _mapping(_require(root, "slots", ""), "slots")
    if not raw_slots:
        _fail("slots", "wajib berisi minimal satu slot")
    slots = {name: _parse_slot(name, raw_slot) for name, raw_slot in raw_slots.items()}
    raw_layouts = _mapping(_require(root, "layouts", ""), "layouts")
    unknown = [name for name in raw_layouts if name not in LAYOUT_NAMES]
    if unknown:
        _fail(f"layouts.{unknown[0]}", f"layout {unknown[0]!r} tidak dikenal")
    missing = [name for name in LAYOUT_NAMES if name not in raw_layouts]
    if missing:
        _fail("layouts", f"kehilangan layout: {', '.join(missing)}")
    if tuple(raw_layouts) != LAYOUT_NAMES:
        _fail("layouts", f"wajib memuat {len(LAYOUT_NAMES)} layout sesuai urutan kontrak")
    layouts = tuple(_parse_layout(name, raw_layouts[name], columns, slots) for name in LAYOUT_NAMES)
    referenced = {area.name for layout in layouts for area in layout.areas}
    unused = sorted(set(slots) - referenced)
    if unused:
        _fail("slots", f"slot tidak dipakai layout mana pun: {', '.join(unused)}")
    return Spec(
        version=version,
        columns=columns,
        layouts=layouts,
        slots=MappingProxyType(slots),
    )


def _load_text(text: str) -> Spec:
    """Parse teks YAML menjadi spec tervalidasi."""
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        value = loader.load(text)
    except YAMLError as error:
        _fail("spec", f"spec template bukan YAML valid: {error}")
    return parse_spec(value)


@lru_cache(maxsize=1)
def default_spec() -> Spec:
    """Muat spec bawaan package data satu kali."""
    resource = resources.files(SPEC_PACKAGE).joinpath(SPEC_RESOURCE)
    try:
        text = resource.read_text(encoding="utf-8-sig")
    except OSError as error:
        _fail("spec", f"spec template tidak dapat dibaca: {error}")
    return _load_text(text)


def load_spec(path: Path | None = None) -> Spec:
    """Muat spec bawaan atau spec eksplisit dari path."""
    if path is None:
        return default_spec()
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        _fail("spec", f"spec template tidak dapat dibaca: {path}: {error}")
    return _load_text(text)


def validate_frame_bounds(
    spec: Spec,
    slide_width_emu: int,
    slide_height_emu: int,
) -> None:
    """Pastikan rect frame berada di dalam kanvas theme."""
    for layout in spec.layouts:
        for index, area in enumerate(layout.areas):
            if area.rect is None:
                continue
            x, y, width, height = area.rect
            if x + width <= slide_width_emu and y + height <= slide_height_emu:
                continue
            _fail(
                f"layouts.{layout.layout_id}.areas[{index}].width",
                f"area {area.name!r} melewati kanvas {slide_width_emu}x{slide_height_emu}",
            )


def row_heights(
    rows: Sequence[Fraction],
    content_height: int,
    row_gap: int,
) -> tuple[int, ...]:
    """Hitung tinggi setiap row dari bobot relatif dan row gap."""
    if not rows:
        _fail("layouts", "layout wajib memiliki minimal satu row")
    available = content_height - row_gap * (len(rows) - 1)
    if available <= 0:
        _fail("layouts", "row gap menghabiskan tinggi area konten")
    total_weight = sum(rows, Fraction(0))
    boundaries: list[int] = [0]
    cumulative = Fraction(0)
    for weight in rows:
        cumulative += weight
        boundaries.append(round(available * cumulative / total_weight))
    heights = tuple(
        boundaries[index + 1] - boundaries[index] for index in range(len(boundaries) - 1)
    )
    if any(height <= 0 for height in heights):
        _fail("layouts", "bobot row menghasilkan tinggi nol")
    if sum(heights) != available:
        _fail("layouts", "pembulatan tinggi row tidak mengisi area konten")
    return heights


def row_rect(
    area: Area,
    row: int,
    heights: Sequence[int],
    grid: Grid,
) -> tuple[int, int, int, int]:
    """Rect satu row di dalam rentang kolom sebuah area."""
    if area.rect is not None:
        return area.rect
    if not 0 <= row < len(heights):
        _fail("layouts", f"row {row} di luar rentang layout")
    top = grid.content_top_emu + sum(heights[:row]) + grid.row_gap_emu * row
    return (
        grid.column_left(area.column),
        top,
        grid.span_width(area.column_span),
        heights[row],
    )


def area_rect(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
) -> tuple[int, int, int, int]:
    """Rect area dari frame absolut atau baris, kolom, dan span grid."""
    if area.rect is not None:
        return area.rect
    if area.row + area.row_span > len(heights):
        _fail("layouts", f"area {area.name!r} melewati row layout")
    left, top, width, _ = row_rect(area, area.row, heights, grid)
    height = sum(heights[area.row : area.row + area.row_span])
    height += grid.row_gap_emu * (area.row_span - 1)
    return (left, top, width, height)


def surface_rect(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
    theme: Theme,
) -> tuple[int, int, int, int]:
    """Rect surface di belakang area."""
    del theme
    return area_rect(area, heights, grid)


def text_rect(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
    theme: Theme,
) -> tuple[int, int, int, int]:
    """Rect text box yang sudah diinset dari surface area."""
    rect = surface_rect(area, heights, grid, theme)
    left, top, width, height = rect
    if area.surface == "card":
        pad_x = theme.card.padding_x_emu
        pad_y = theme.card.padding_y_emu
        left += pad_x
        width -= 2 * pad_x
        if area.text_box == "surface":
            # Text box mulai di tepi surface; padding atas dipasang sebagai
            # margin paragraf sehingga gambar dan body rata atas.
            height -= pad_y
        else:
            top += pad_y
            height -= 2 * pad_y
    if width <= 0 or height <= 0:
        _fail("layouts", f"surface padding menghabiskan area {area.name!r}")
    return (left, top, width, height)


def toc_group_row_names(area_name: str, row: int) -> tuple[str, str, str]:
    """Nama shape nomor, teks, dan divider satu baris grup TOC."""
    return (
        f"ph_{area_name}_num{row}",
        f"ph_{area_name}_text{row}",
        f"decor_{area_name}_div{row}",
    )


def toc_group_placeholder_names(area_name: str) -> tuple[str, ...]:
    """Placeholder teks semua baris satu grup TOC."""
    return tuple(
        name
        for row in range(1, TOC_GROUP_ROWS + 1)
        for name in toc_group_row_names(area_name, row)[:2]
    )


def toc_group_decor_names(area_name: str) -> tuple[str, ...]:
    """Nama divider semua baris satu grup TOC."""
    return tuple(toc_group_row_names(area_name, row)[2] for row in range(1, TOC_GROUP_ROWS + 1))


def list_row_names(row: int) -> tuple[str, str, str]:
    """Nama shape nomor, teks, dan divider satu baris layout list."""
    return (f"ph_item{row}_num", f"ph_item{row}_text", f"decor_item{row}_div")


def list_placeholder_names() -> tuple[str, ...]:
    """Placeholder teks semua baris layout list."""
    return tuple(name for row in range(1, LIST_ROWS + 1) for name in list_row_names(row)[:2])


def list_decor_names() -> tuple[str, ...]:
    """Nama divider semua baris layout list."""
    return tuple(list_row_names(row)[2] for row in range(1, LIST_ROWS + 1))


def numbered_row_rects(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
    theme: Theme,
    layout: NumberedRowLayout,
) -> tuple[
    tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int]],
    ...,
]:
    """Rect nomor, teks, dan divider per baris yang didistribusikan merata.

    Tinggi satu baris dihitung dari batas band yang dibulatkan kumulatif agar
    seluruh baris mengisi area tanpa celah pembulatan. Divider ditempatkan di
    tepi bawah band. Bila ``layout.inset_surface`` benar, koordinat diinset
    oleh padding kartu dari token ``card``.
    """
    if layout.rows <= 0:
        _fail("layouts", "layout bernomor wajib memiliki minimal satu baris")
    left, top, width, height = surface_rect(area, heights, grid, theme)
    if layout.inset_surface and area.surface == "card":
        left += theme.card.padding_x_emu
        top += theme.card.padding_y_emu
        width -= 2 * theme.card.padding_x_emu
        height -= 2 * theme.card.padding_y_emu
    if width <= layout.number_width_emu or height <= layout.divider_emu * layout.rows:
        _fail("layouts", f"area bernomor {area.name!r} tidak cukup untuk {layout.rows} baris")
    boundaries = [round(height * index / layout.rows) for index in range(layout.rows + 1)]
    text_left = left + layout.number_width_emu
    text_width = width - layout.number_width_emu
    rects: list[
        tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int]]
    ] = []
    for index in range(layout.rows):
        row_top = top + boundaries[index]
        row_height = boundaries[index + 1] - boundaries[index]
        number = (left, row_top, layout.number_width_emu, row_height)
        text = (text_left, row_top, text_width, row_height)
        divider = (
            left,
            row_top + row_height - layout.divider_emu,
            width,
            layout.divider_emu,
        )
        rects.append((number, text, divider))
    return tuple(rects)


def matrix_text_rects(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
    theme: Theme,
) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
    """Rect heading dan teks matrix setelah inset surface kartu."""
    left, top, width, height = surface_rect(area, heights, grid, theme)
    if area.rect is not None:
        heading_height = round(
            theme.typography.label_pt * theme.typography.label_line_height * 12700
        )
    else:
        heading_height = row_rect(area, area.row, heights, grid)[3]
    if area.surface == "card":
        pad_x = theme.card.padding_x_emu
        pad_y = theme.card.padding_y_emu
        left += pad_x
        width -= 2 * pad_x
        top += pad_y
        if area.rect is None:
            heading_height -= pad_y
        height -= 2 * pad_y
    if heading_height <= 0 or height <= heading_height + grid.row_gap_emu:
        _fail("layouts", f"surface padding menghabiskan area matrix {area.name!r}")
    heading = (left, top, width, heading_height)
    text_top = top + heading_height + grid.row_gap_emu
    text_height = height - heading_height - grid.row_gap_emu
    return (heading, (left, text_top, width, text_height))


CARD_TEXT_ROLES: tuple[str, ...] = (
    "kicker",
    "title",
    "body",
    "bullets",
    "metric",
    "metric_label",
    "source",
)
CARDS3_TEXT_ROLES: tuple[str, ...] = tuple(role for role in CARD_TEXT_ROLES if role != "bullets")
SPLIT_CARD_TEXT_ROLES: tuple[str, ...] = ("kicker", "title", "body", "bullets")
CARD_TEXT_ROLES_BY_LAYOUT: dict[str, tuple[str, ...]] = {
    "cards-3": CARDS3_TEXT_ROLES,
    "cards-2": CARD_TEXT_ROLES,
    "image-split-cards": SPLIT_CARD_TEXT_ROLES,
}


def _cards3_text_rects(
    top: int,
    text_left: int,
    text_width: int,
    theme: Theme,
) -> dict[str, tuple[int, int, int, int]]:
    """Rect kartu cards-3 dari geometri flat token ``cards``."""
    cards = theme.cards
    rects: dict[str, tuple[int, int, int, int]] = {}
    for role in CARDS3_TEXT_ROLES:
        role_top = getattr(cards, f"{role}_top_emu")
        role_height = getattr(cards, f"{role}_height_emu")
        rects[role] = (text_left, top + role_top, text_width, role_height)
    return rects


def _stack_text_rects(
    top: int,
    text_left: int,
    text_width: int,
    stack: object,
    roles: tuple[str, ...],
) -> dict[str, tuple[int, int, int, int]]:
    """Rect peran kartu dari geometri token stack per layout."""
    rects: dict[str, tuple[int, int, int, int]] = {}
    for role in roles:
        geometry = getattr(stack, role)
        left = text_left + geometry.left_emu
        width = geometry.width_emu or (text_width - geometry.left_emu)
        rects[role] = (left, top + geometry.top_emu, width, geometry.height_emu)
    return rects


def card_text_rects(
    area: Area,
    heights: Sequence[int],
    grid: Grid,
    theme: Theme,
    layout_id: str = "cards-3",
) -> dict[str, tuple[int, int, int, int]]:
    """Rect seluruh text box di dalam satu kartu untuk layout kartu.

    Posisi vertikal berasal dari token ``cards`` untuk cards-3, ``cards2``
    untuk cards-2, atau ``split_cards`` untuk image-split-cards, relatif
    terhadap tepi atas kartu. Padding kiri dan kanan memakai token ``card``
    yang sama dengan surface kartu.
    """
    left, top, width, height = surface_rect(area, heights, grid, theme)
    text_left = left + theme.card.padding_x_emu
    text_width = width - 2 * theme.card.padding_x_emu
    if layout_id == "cards-3":
        rects = _cards3_text_rects(top, text_left, text_width, theme)
    elif layout_id == "cards-2":
        rects = _stack_text_rects(top, text_left, text_width, theme.cards2, CARD_TEXT_ROLES)
    elif layout_id == "image-split-cards":
        rects = _stack_text_rects(
            top,
            text_left,
            text_width,
            theme.split_cards,
            SPLIT_CARD_TEXT_ROLES,
        )
    else:
        _fail("cards", f"layout {layout_id!r} tidak memiliki komposisi kartu")
    bottom = max(rect[1] + rect[3] for rect in rects.values())
    if text_width <= 0 or bottom + theme.card.padding_y_emu > top + height:
        _fail("cards", f"komposisi kartu tidak muat pada area {area.name!r}")
    return rects


__all__ = [
    "ALIGN_NAMES",
    "ANCHOR_NAMES",
    "CARDS3_TEXT_ROLES",
    "CARD_TEXT_ROLES",
    "CARD_TEXT_ROLES_BY_LAYOUT",
    "LAYOUT_NAMES",
    "LIST_ROWS",
    "ROLE_NAMES",
    "SLOT_KINDS",
    "SPEC_VERSION",
    "SPLIT_CARD_TEXT_ROLES",
    "SURFACE_NAMES",
    "TOC_GROUP_ROWS",
    "Area",
    "Grid",
    "LayoutSpec",
    "NumberedRowLayout",
    "SlotSpec",
    "Spec",
    "SpecError",
    "area_rect",
    "card_text_rects",
    "default_spec",
    "list_decor_names",
    "list_placeholder_names",
    "list_row_names",
    "load_spec",
    "matrix_text_rects",
    "numbered_row_rects",
    "parse_spec",
    "row_heights",
    "row_rect",
    "surface_rect",
    "text_rect",
    "toc_group_decor_names",
    "toc_group_placeholder_names",
    "toc_group_row_names",
    "validate_frame_bounds",
]
