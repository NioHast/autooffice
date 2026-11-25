#!/usr/bin/env python3
"""Bangun dua template PPTX deck v2 dari spec dan token desain.

Generator ini hanya membuat template review visual: satu slide per layout,
shape ``ph_<slot>`` dengan teks contoh, dan theme OOXML yang dipatch dari
``themes.yaml``. Tidak ada binder, layout engine, atau objek native chart,
table, dan diagram di sini.

Pemakaian:
    uv run python tools/deck_template/build.py
    uv run python tools/deck_template/build.py --check
    uv run python tools/deck_template/build.py --out-dir /path/keluaran
"""

import argparse
import hashlib
import io
import os
import sys
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from importlib import resources
from pathlib import Path
from typing import Literal

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.presentation import Presentation as PresentationType
from pptx.slide import Slide, SlideLayout
from pptx.util import Emu, Pt
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from autooffice.design.theme import Theme, resolve_theme
from autooffice.design.tokens import THEME_NAMES
from autooffice.errors import AutoOfficeError

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PACKAGE = "autooffice.deck"
SPEC_RESOURCE = "data/template-spec.yaml"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "src" / "autooffice" / "deck" / "data" / "templates"
HASH_FILE = "templates.sha256"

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

SLOT_KINDS = frozenset({"text", "bullets", "table", "chart", "diagram", "metric", "image"})
MEDIA_KINDS = frozenset({"table", "chart", "diagram", "image"})
ROLE_NAMES = frozenset({"display", "title", "lead", "body", "caption", "label", "kicker", "metric"})
ALIGN_NAMES = frozenset({"left", "center"})
COLOR_SCHEME_ORDER: tuple[str, ...] = (
    "dk1",
    "lt1",
    "dk2",
    "lt2",
    "accent1",
    "accent2",
    "accent3",
    "accent4",
    "accent5",
    "accent6",
    "hlink",
    "folHlink",
)
GENERIC_FAMILIES = frozenset(
    {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui"}
)
FIXED_DOCUMENT_TIME = datetime(2000, 1, 1)
ZIP_COMPRESSION_LEVEL = 9
MIN_ZIP_EPOCH = 315_532_800
MAX_ZIP_EPOCH = 4_354_819_199

SlotKind = Literal["text", "bullets", "table", "chart", "diagram", "metric", "image"]
TextAlign = Literal["left", "center"]


@dataclass(frozen=True, slots=True)
class Grid:
    """Grid 12 kolom yang dihitung dari token theme untuk generator template."""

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


class TemplateError(Exception):
    """Spec, token, atau paket template tidak dapat diproses."""


@dataclass(frozen=True, slots=True)
class SlotSpec:
    """Satu slot global dengan tipe, role, span, dan teks contoh."""

    slot_id: str
    kind: SlotKind
    role: str
    span: int
    sample: str
    sample_label: str | None = None


@dataclass(frozen=True, slots=True)
class RowSpec:
    """Satu row layout: bobot relatif, urutan slot, dan span efektif."""

    weight: Fraction
    slots: tuple[str, ...]
    spans: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class LayoutSpec:
    """Satu layout dengan row berurutan tanpa koordinat."""

    layout_id: str
    rows: tuple[RowSpec, ...]
    align: TextAlign = "left"


@dataclass(frozen=True, slots=True)
class TemplateSpec:
    """Spec lengkap 16 layout dan slot global."""

    version: int
    layouts: tuple[LayoutSpec, ...]
    slots: Mapping[str, SlotSpec]


@dataclass(frozen=True, slots=True)
class TextStyle:
    """Gaya teks yang seluruhnya diresolusi dari token typography."""

    family: str
    size_pt: float
    weight: int
    color: str
    tracking_em: float


def _mapping(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TemplateError(f"{where} wajib berupa mapping")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TemplateError(f"{where} memuat kunci non-string")
        result[key] = item
    return result


def _require_keys(
    mapping: Mapping[str, object],
    required: Sequence[str],
    allowed: Sequence[str],
    where: str,
) -> None:
    missing = [key for key in required if key not in mapping]
    if missing:
        raise TemplateError(f"{where} kehilangan kunci: {', '.join(missing)}")
    unexpected = [key for key in mapping if key not in allowed]
    if unexpected:
        raise TemplateError(f"{where} memuat kunci tak dikenal: {', '.join(unexpected)}")


def _text(mapping: Mapping[str, object], key: str, where: str) -> str:
    value = mapping[key]
    if not isinstance(value, str) or not value:
        raise TemplateError(f"{where}.{key} wajib berupa teks tidak kosong")
    return value


def _integer(mapping: Mapping[str, object], key: str, where: str) -> int:
    value = mapping[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise TemplateError(f"{where}.{key} wajib berupa bilangan bulat")
    return value


def _weight(value: object, where: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TemplateError(f"{where} wajib berupa angka positif")
    result = Fraction(str(value))
    if result <= 0:
        raise TemplateError(f"{where} wajib lebih besar dari nol")
    return result


def _string_list(value: object, where: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise TemplateError(f"{where} wajib berupa daftar")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item:
            raise TemplateError(f"{where}[{index}] wajib berupa teks tidak kosong")
        result.append(item)
    if not result:
        raise TemplateError(f"{where} wajib berisi minimal satu item")
    return tuple(result)


def _load_yaml(text: str, source: str) -> Mapping[str, object]:
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        loaded = loader.load(text)
    except YAMLError as error:
        raise TemplateError(f"spec bukan YAML valid: {source}: {error}") from error
    return _mapping(loaded, source)


def _parse_slot(slot_id: str, raw: object) -> SlotSpec:
    where = f"slots.{slot_id}"
    mapping = _mapping(raw, where)
    _require_keys(
        mapping,
        required=("type", "role", "span", "sample"),
        allowed=("type", "role", "span", "sample", "sample_label"),
        where=where,
    )
    kind_value = _text(mapping, "type", where)
    if kind_value not in SLOT_KINDS:
        allowed = ", ".join(sorted(SLOT_KINDS))
        raise TemplateError(f"{where}.type {kind_value!r} tidak dikenal; pilihan: {allowed}")
    kind: SlotKind = kind_value  # type: ignore[assignment]
    role = _text(mapping, "role", where)
    if role not in ROLE_NAMES:
        allowed = ", ".join(sorted(ROLE_NAMES))
        raise TemplateError(f"{where}.role {role!r} tidak dikenal; pilihan: {allowed}")
    span = _integer(mapping, "span", where)
    if not 1 <= span <= 12:
        raise TemplateError(f"{where}.span wajib 1 sampai 12, bukan {span}")
    sample = _text(mapping, "sample", where)
    sample_label: str | None = None
    if kind == "metric":
        sample_label = _text(mapping, "sample_label", where)
    elif "sample_label" in mapping:
        raise TemplateError(f"{where}.sample_label hanya untuk slot metric")
    return SlotSpec(
        slot_id=slot_id,
        kind=kind,
        role=role,
        span=span,
        sample=sample,
        sample_label=sample_label,
    )


def _parse_layout(layout_id: str, raw: object, slots: Mapping[str, SlotSpec]) -> LayoutSpec:
    where = f"layouts.{layout_id}"
    mapping = _mapping(raw, where)
    _require_keys(mapping, required=("rows",), allowed=("rows", "align"), where=where)
    align: TextAlign = "left"
    if "align" in mapping:
        align_value = _text(mapping, "align", where)
        if align_value not in ALIGN_NAMES:
            allowed_align = ", ".join(sorted(ALIGN_NAMES))
            raise TemplateError(
                f"{where}.align {align_value!r} tidak dikenal; pilihan: {allowed_align}"
            )
        align = align_value  # type: ignore[assignment]
    raw_rows = mapping["rows"]
    if not isinstance(raw_rows, list) or not raw_rows:
        raise TemplateError(f"{where}.rows wajib berupa daftar tidak kosong")
    rows: list[RowSpec] = []
    placed: set[str] = set()
    for index, raw_row in enumerate(raw_rows):
        row_where = f"{where}.rows[{index}]"
        row_mapping = _mapping(raw_row, row_where)
        _require_keys(
            row_mapping,
            required=("weight", "slots"),
            allowed=("weight", "slots", "spans"),
            where=row_where,
        )
        weight = _weight(row_mapping["weight"], f"{row_where}.weight")
        slot_ids = _string_list(row_mapping["slots"], f"{row_where}.slots")
        if len(slot_ids) != len(set(slot_ids)):
            raise TemplateError(f"{row_where}.slots memuat slot duplikat")
        duplicate = [slot_id for slot_id in slot_ids if slot_id in placed]
        if duplicate:
            raise TemplateError(f"{where} menempatkan slot lebih dari sekali: {duplicate[0]}")
        missing = [slot_id for slot_id in slot_ids if slot_id not in slots]
        if missing:
            raise TemplateError(f"{row_where} merujuk slot tidak dikenal: {missing[0]}")
        spans = tuple(slots[slot_id].span for slot_id in slot_ids)
        if "spans" in row_mapping:
            span_mapping = _mapping(row_mapping["spans"], f"{row_where}.spans")
            unknown = sorted(set(span_mapping) - set(slot_ids))
            if unknown:
                raise TemplateError(f"{row_where}.spans merujuk slot tidak dikenal: {unknown[0]}")
            for slot_id in span_mapping:
                span = _integer(span_mapping, slot_id, f"{row_where}.spans")
                if not 1 <= span <= 12:
                    raise TemplateError(
                        f"{row_where}.spans.{slot_id} wajib 1 sampai 12, bukan {span}"
                    )
            spans = tuple(span_mapping.get(slot_id, slots[slot_id].span) for slot_id in slot_ids)
        total_span = sum(spans)
        if total_span > 12:
            raise TemplateError(f"{row_where} memakai {total_span} kolom; maksimal 12")
        rows.append(RowSpec(weight=weight, slots=slot_ids, spans=spans))
        placed.update(slot_ids)
    return LayoutSpec(layout_id=layout_id, rows=tuple(rows), align=align)


def load_spec() -> TemplateSpec:
    """Muat dan validasi spec template dari package data."""
    spec_path = resources.files(SPEC_PACKAGE).joinpath(SPEC_RESOURCE)
    try:
        text = spec_path.read_text(encoding="utf-8")
    except OSError as error:
        raise TemplateError(f"spec tidak dapat dibaca: {spec_path}") from error
    data = _load_yaml(text, str(spec_path))
    _require_keys(
        data,
        required=("version", "layouts", "slots"),
        allowed=("version", "layouts", "slots"),
        where="spec",
    )
    version = _integer(data, "version", "spec")
    if version != 1:
        raise TemplateError(f"spec.version wajib 1, bukan {version}")

    raw_slots = _mapping(data["slots"], "slots")
    if not raw_slots:
        raise TemplateError("slots wajib berisi minimal satu slot")
    slots = {slot_id: _parse_slot(slot_id, raw) for slot_id, raw in raw_slots.items()}

    raw_layouts = _mapping(data["layouts"], "layouts")
    unmatched = [name for name in raw_layouts if name not in LAYOUT_NAMES]
    if unmatched:
        raise TemplateError(f"layouts memuat layout tidak dikenal: {', '.join(unmatched)}")
    missing_layouts = [name for name in LAYOUT_NAMES if name not in raw_layouts]
    if missing_layouts:
        raise TemplateError(f"layouts kehilangan layout: {', '.join(missing_layouts)}")
    layouts = tuple(
        _parse_layout(layout_id, raw_layouts[layout_id], slots) for layout_id in LAYOUT_NAMES
    )

    referenced = {slot_id for layout in layouts for row in layout.rows for slot_id in row.slots}
    unused = sorted(set(slots) - referenced)
    if unused:
        raise TemplateError(f"slots tidak dipakai layout mana pun: {', '.join(unused)}")
    return TemplateSpec(version=version, layouts=layouts, slots=slots)


def _row_heights(rows: Sequence[RowSpec], content_height: int, row_gap: int) -> tuple[int, ...]:
    if not rows:
        raise TemplateError("layout wajib memiliki minimal satu row")
    available = content_height - row_gap * (len(rows) - 1)
    if available <= 0:
        raise TemplateError("row gap menghabiskan tinggi area konten")
    total_weight = sum((row.weight for row in rows), Fraction(0))
    boundaries: list[int] = [0]
    cumulative = Fraction(0)
    for row in rows:
        cumulative += row.weight
        boundaries.append(round(available * cumulative / total_weight))
    heights = tuple(
        boundaries[index + 1] - boundaries[index] for index in range(len(boundaries) - 1)
    )
    if any(height <= 0 for height in heights):
        raise TemplateError("bobot row menghasilkan tinggi nol")
    if sum(heights) != available:
        raise TemplateError("pembulatan tinggi row tidak mengisi area konten")
    return heights


def _primary_typeface(family: str) -> str:
    for candidate in family.split(","):
        cleaned = candidate.strip().strip("'\"")
        if cleaned and cleaned.casefold() not in GENERIC_FAMILIES:
            return cleaned
    raise TemplateError(f"family font tidak memiliki typeface konkret: {family}")


def _rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.lstrip("#").upper())


def _role_style(theme: Theme, role: str, layout_id: str) -> TextStyle:
    typography = theme.typography
    colors = theme.colors
    weights = typography.weights
    if role == "display":
        size, weight, color, tracking = (
            typography.display_pt,
            weights[3],
            colors.ink,
            typography.tracking_em,
        )
    elif role == "title":
        size = typography.cover_title_pt if layout_id == "cover" else typography.title_pt
        weight, color, tracking = weights[2], colors.accent, typography.tracking_em
    elif role == "lead":
        size, weight, color, tracking = (
            typography.lead_pt,
            weights[1],
            colors.ink_secondary,
            typography.tracking_em,
        )
    elif role == "body":
        size, weight, color, tracking = (
            typography.body_pt,
            weights[0],
            colors.ink,
            typography.tracking_em,
        )
    elif role == "caption":
        size, weight, color, tracking = (
            typography.caption_pt,
            weights[0],
            colors.muted,
            typography.tracking_em,
        )
    elif role == "label":
        size, weight, color, tracking = (
            typography.label_pt,
            weights[1],
            colors.ink_secondary,
            typography.tracking_em,
        )
    elif role == "kicker":
        size, weight, color, tracking = (
            typography.caption_pt,
            weights[2],
            colors.accent,
            typography.kicker_tracking_em,
        )
    elif role == "metric":
        size, weight, color, tracking = (
            typography.metric_pt,
            weights[3],
            colors.ink,
            typography.tracking_em,
        )
    else:
        raise TemplateError(f"role teks tidak dikenal: {role}")
    return TextStyle(
        family=typography.family,
        size_pt=max(size, typography.minimum_pt),
        weight=weight,
        color=color,
        tracking_em=tracking,
    )


def _apply_run(run: object, style: TextStyle) -> None:
    font = run.font  # type: ignore[attr-defined]
    font.name = _primary_typeface(style.family)
    font.size = Pt(style.size_pt)
    font.bold = style.weight >= 600
    font.italic = False
    font.color.rgb = _rgb(style.color)
    run_properties = font._element  # type: ignore[attr-defined]
    run_properties.set("spc", str(round(style.tracking_em * style.size_pt * 100)))


def _add_bullet(paragraph: object, theme: Theme) -> None:
    indent = theme.spacing.card_padding_emu
    paragraph_properties = paragraph._p.get_or_add_pPr()  # type: ignore[attr-defined]
    paragraph_properties.set("marL", str(indent))
    paragraph_properties.set("indent", str(-indent))
    font = OxmlElement("a:buFont")
    font.set("typeface", _primary_typeface(theme.typography.family))
    paragraph_properties.insert_element_before(font, "a:tabLst", "a:defRPr", "a:extLst")
    bullet = OxmlElement("a:buChar")
    bullet.set("char", "\u2022")
    paragraph_properties.insert_element_before(bullet, "a:tabLst", "a:defRPr", "a:extLst")


def _set_text_frame(
    shape: object,
    text: str,
    style: TextStyle,
    theme: Theme,
    *,
    alignment: PP_ALIGN,
    vertical: MSO_ANCHOR,
    margin_emu: int = 0,
    bullet: bool = False,
) -> None:
    text_frame = shape.text_frame  # type: ignore[attr-defined]
    text_frame.clear()  # type: ignore[no-untyped-call]
    text_frame.word_wrap = True
    text_frame.auto_size = MSO_AUTO_SIZE.NONE
    text_frame.vertical_anchor = vertical
    text_frame.margin_left = Emu(margin_emu)
    text_frame.margin_right = Emu(margin_emu)
    text_frame.margin_top = Emu(margin_emu)
    text_frame.margin_bottom = Emu(margin_emu)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for index, line in enumerate(lines):
        paragraph = (
            text_frame.paragraphs[0] if index == 0 else text_frame.add_paragraph()  # type: ignore[no-untyped-call]
        )
        paragraph.text = line
        paragraph.alignment = alignment
        paragraph.space_before = Pt(0)
        paragraph.space_after = Pt(0)
        paragraph.line_spacing = Pt(round(style.size_pt * theme.typography.line_height, 2))
        if bullet:
            _add_bullet(paragraph, theme)
        for run in paragraph.runs:
            _apply_run(run, style)


def _line_height_emu(style: TextStyle, theme: Theme) -> int:
    return round(style.size_pt * theme.typography.line_height * 12700)


def _vertical_anchor(role: str) -> MSO_ANCHOR:
    return MSO_ANCHOR.TOP if role == "body" else MSO_ANCHOR.MIDDLE


def _paragraph_alignment(align: TextAlign) -> PP_ALIGN:
    return PP_ALIGN.CENTER if align == "center" else PP_ALIGN.LEFT


def _add_text_slot(
    slide: Slide,
    slot: SlotSpec,
    theme: Theme,
    layout_id: str,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    alignment: PP_ALIGN,
) -> None:
    shape = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    shape.name = f"ph_{slot.slot_id}"
    style = _role_style(theme, slot.role, layout_id)
    _set_text_frame(
        shape,
        slot.sample,
        style,
        theme,
        alignment=alignment,
        vertical=_vertical_anchor(slot.role),
        bullet=slot.kind == "bullets",
    )


def _add_media_slot(
    slide: Slide,
    slot: SlotSpec,
    theme: Theme,
    layout_id: str,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Emu(left), Emu(top), Emu(width), Emu(height)
    )
    shape.name = f"ph_{slot.slot_id}"
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(theme.colors.accent_soft)
    shape.line.color.rgb = _rgb(theme.colors.accent_line)
    shape.line.width = Emu(theme.spacing.divider_emu)
    shape.shadow.inherit = False
    style = _role_style(theme, slot.role, layout_id)
    _set_text_frame(
        shape,
        slot.sample,
        style,
        theme,
        alignment=PP_ALIGN.CENTER,
        vertical=MSO_ANCHOR.MIDDLE,
        margin_emu=theme.spacing.md_emu,
    )


def _add_metric_slot(
    slide: Slide,
    slot: SlotSpec,
    theme: Theme,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    alignment: PP_ALIGN,
) -> None:
    if slot.sample_label is None:
        raise TemplateError(f"slot metric '{slot.slot_id}' tidak memiliki sample_label")
    value_style = _role_style(theme, "metric", "kpi")
    label_style = _role_style(theme, "label", "kpi")
    value_height = _line_height_emu(value_style, theme)
    label_height = _line_height_emu(label_style, theme)
    needed = value_height + label_height
    if needed > height:
        raise TemplateError(
            f"slot metric '{slot.slot_id}' membutuhkan {needed} EMU, melebihi row {height} EMU"
        )
    offset = (height - needed) // 2
    value_shape = slide.shapes.add_textbox(
        Emu(left), Emu(top + offset), Emu(width), Emu(value_height)
    )
    value_shape.name = f"ph_{slot.slot_id}_value"
    _set_text_frame(
        value_shape,
        slot.sample,
        value_style,
        theme,
        alignment=alignment,
        vertical=MSO_ANCHOR.TOP,
    )
    label_shape = slide.shapes.add_textbox(
        Emu(left), Emu(top + offset + value_height), Emu(width), Emu(label_height)
    )
    label_shape.name = f"ph_{slot.slot_id}_label"
    _set_text_frame(
        label_shape,
        slot.sample_label,
        label_style,
        theme,
        alignment=alignment,
        vertical=MSO_ANCHOR.TOP,
    )


def _render_layout(
    slide: Slide,
    layout: LayoutSpec,
    slots: Mapping[str, SlotSpec],
    grid: Grid,
    theme: Theme,
) -> None:
    heights = _row_heights(layout.rows, grid.content_height_emu, grid.row_gap_emu)
    alignment = _paragraph_alignment(layout.align)
    top = grid.content_top_emu
    for row, height in zip(layout.rows, heights, strict=True):
        start_column = 0
        for slot_id, span in zip(row.slots, row.spans, strict=True):
            slot = slots[slot_id]
            left = grid.column_left(start_column)
            width = grid.span_width(span)
            if slot.kind == "metric":
                _add_metric_slot(
                    slide,
                    slot,
                    theme,
                    left=left,
                    top=top,
                    width=width,
                    height=height,
                    alignment=alignment,
                )
            elif slot.kind in MEDIA_KINDS:
                _add_media_slot(
                    slide,
                    slot,
                    theme,
                    layout.layout_id,
                    left=left,
                    top=top,
                    width=width,
                    height=height,
                )
            else:
                _add_text_slot(
                    slide,
                    slot,
                    theme,
                    layout.layout_id,
                    left=left,
                    top=top,
                    width=width,
                    height=height,
                    alignment=alignment,
                )
            start_column += span
        top += height + grid.row_gap_emu


def _blank_layout(presentation: PresentationType) -> SlideLayout:
    for layout in presentation.slide_layouts:
        if layout.name == "Blank":
            return layout
    for layout in presentation.slide_layouts:
        if not layout.placeholders:
            return layout
    raise TemplateError("template library python-pptx tidak memiliki layout Blank")


def _apply_background(slide: Slide, theme: Theme) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(theme.colors.background)


def _scheme_colors(theme: Theme) -> tuple[str, ...]:
    colors = theme.colors
    series = theme.chart.series
    return (
        colors.ink,
        colors.background,
        colors.ink_secondary,
        colors.surface,
        colors.accent,
        series[1],
        series[2],
        series[3],
        colors.accent_deep,
        colors.muted,
        colors.accent,
        colors.muted,
    )


def _patch_color_scheme(root: etree._Element, theme: Theme) -> None:
    scheme = root.find(".//" + qn("a:clrScheme"))
    if scheme is None:
        raise TemplateError("theme OOXML tidak memiliki a:clrScheme")
    scheme.set("name", f"AutoOffice {theme.name}")
    for name, color in zip(COLOR_SCHEME_ORDER, _scheme_colors(theme), strict=True):
        element = scheme.find(qn(f"a:{name}"))
        if element is None:
            raise TemplateError(f"theme OOXML tidak memiliki a:{name}")
        for child in list(element):
            element.remove(child)
        color_element = etree.SubElement(element, qn("a:srgbClr"))
        color_element.set("val", color[1:].upper())


def _patch_font_scheme(root: etree._Element, theme: Theme) -> None:
    scheme = root.find(".//" + qn("a:fontScheme"))
    if scheme is None:
        raise TemplateError("theme OOXML tidak memiliki a:fontScheme")
    family = _primary_typeface(theme.typography.family)
    scheme.set("name", f"AutoOffice {theme.name}")
    for kind in ("majorFont", "minorFont"):
        font = scheme.find(qn(f"a:{kind}"))
        if font is None:
            raise TemplateError(f"theme OOXML tidak memiliki a:{kind}")
        for tag in ("a:latin", "a:ea", "a:cs"):
            element = font.find(qn(tag))
            if element is None:
                raise TemplateError(f"theme OOXML tidak memiliki a:{kind}/{tag}")
            element.set("typeface", family)
            for attribute in ("panose", "pitchFamily", "charset"):
                element.attrib.pop(attribute, None)


def _apply_theme(presentation: PresentationType, theme: Theme) -> None:
    try:
        part = presentation.slide_masters[0].part.part_related_by(RT.THEME)
    except KeyError as error:
        raise TemplateError("presentasi tidak memiliki theme part") from error
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        root = etree.fromstring(part.blob, parser=parser)
    except (etree.LxmlError, ValueError) as error:
        raise TemplateError("theme part bukan XML valid") from error
    root.set("name", f"AutoOffice {theme.name}")
    _patch_color_scheme(root, theme)
    _patch_font_scheme(root, theme)
    part.blob = etree.tostring(
        root,
        xml_declaration=True,
        encoding="UTF-8",
        standalone=True,
    )


def _set_core_properties(presentation: PresentationType, theme: Theme) -> None:
    properties = presentation.core_properties
    properties.title = f"AutoOffice Deck Template {theme.name}"
    properties.subject = "Template deck v2"
    properties.author = "AutoOffice"
    properties.last_modified_by = "AutoOffice"
    properties.comments = "Dihasilkan oleh tools/deck_template/build.py dari spec.yaml."
    properties.category = "AutoOffice"
    properties.keywords = ""
    properties.revision = 1
    properties.created = FIXED_DOCUMENT_TIME
    properties.modified = FIXED_DOCUMENT_TIME


def _zip_timestamp() -> tuple[int, int, int, int, int, int]:
    raw = os.environ.get("SOURCE_DATE_EPOCH")
    if raw is None:
        epoch = MIN_ZIP_EPOCH
    else:
        try:
            epoch = int(raw)
        except ValueError as error:
            raise TemplateError(f"SOURCE_DATE_EPOCH bukan bilangan bulat: {raw!r}") from error
    epoch = min(max(epoch, MIN_ZIP_EPOCH), MAX_ZIP_EPOCH)
    moment = datetime.fromtimestamp(epoch, tz=UTC)
    return (moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second)


def _normalize_package(data: bytes) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            if len(names) != len(set(names)):
                raise TemplateError("paket PPTX memuat entry ZIP duplikat")
            parts = {name: archive.read(name) for name in names}
    except zipfile.BadZipFile as error:
        raise TemplateError("python-pptx menghasilkan ZIP tidak valid") from error
    if "[Content_Types].xml" not in parts or "ppt/presentation.xml" not in parts:
        raise TemplateError("paket PPTX kehilangan part wajib")
    timestamp = _zip_timestamp()
    stream = io.BytesIO()
    with zipfile.ZipFile(
        stream,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=ZIP_COMPRESSION_LEVEL,
    ) as archive:
        for name in sorted(parts):
            info = zipfile.ZipInfo(name, date_time=timestamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, parts[name])
    return stream.getvalue()


def build_deck(spec: TemplateSpec, theme: Theme) -> bytes:
    """Bangun satu PPTX template untuk satu theme."""
    presentation = Presentation()
    presentation.slide_width = Emu(theme.grid.slide_width_emu)
    presentation.slide_height = Emu(theme.grid.slide_height_emu)
    _apply_theme(presentation, theme)
    _set_core_properties(presentation, theme)
    grid = Grid.from_theme(theme)
    layout = _blank_layout(presentation)
    for layout_spec in spec.layouts:
        slide = presentation.slides.add_slide(layout)
        _apply_background(slide, theme)
        _render_layout(slide, layout_spec, spec.slots, grid, theme)
    stream = io.BytesIO()
    presentation.save(stream)
    return _normalize_package(stream.getvalue())


def _write_manifest(path: Path, hashes: Mapping[str, str]) -> None:
    lines = [f"{hashes[name]}  {name}" for name in sorted(hashes)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def build_templates(out_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[Path, ...]:
    """Bangun kedua template dan tulis manifest hash."""
    spec = load_spec()
    out_dir.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    outputs: list[Path] = []
    for theme_name in THEME_NAMES:
        theme = resolve_theme(theme_name)
        data = build_deck(spec, theme)
        path = out_dir / f"template-{theme_name}.pptx"
        path.write_bytes(data)
        hashes[path.name] = hashlib.sha256(data).hexdigest()
        outputs.append(path)
    _write_manifest(out_dir / HASH_FILE, hashes)
    return tuple(outputs)


def _read_manifest(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise TemplateError(f"manifest hash tidak dapat dibaca: {path}") from error
    entries: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        fields = stripped.split()
        if len(fields) != 2:
            raise TemplateError(f"{path.name}:{number} wajib berisi hash dan nama berkas")
        digest, name = fields
        name = name.removeprefix("*")
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest.lower()):
            raise TemplateError(f"{path.name}:{number} memuat hash SHA-256 tidak valid")
        if name in entries:
            raise TemplateError(f"{path.name}:{number} menduplikasi berkas {name}")
        entries[name] = digest.lower()
    return entries


def check_templates(out_dir: Path = DEFAULT_OUTPUT_DIR) -> int:
    """Bandingkan hash template dengan manifest; 0 bila cocok."""
    manifest = out_dir / HASH_FILE
    expected = _read_manifest(manifest)
    wanted = {f"template-{name}.pptx" for name in THEME_NAMES}
    missing = sorted(wanted - set(expected))
    extra = sorted(set(expected) - wanted)
    if missing:
        raise TemplateError(f"manifest tidak memuat: {', '.join(missing)}")
    if extra:
        raise TemplateError(f"manifest memuat berkas tak dikenal: {', '.join(extra)}")
    failed = False
    for name in sorted(wanted):
        path = out_dir / name
        try:
            data = path.read_bytes()
        except OSError as error:
            raise TemplateError(f"template tidak dapat dibaca: {path}") from error
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected[name]:
            print(f"BEDA: {name}: hash {actual} != {expected[name]}", file=sys.stderr)
            failed = True
        else:
            print(f"OK: {name} {actual}")
    if failed:
        return 1
    print(f"OK: {len(wanted)} template cocok dengan {HASH_FILE}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; mengembalikan kode keluar proses."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="periksa hash template terhadap templates.sha256 tanpa membangun ulang",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="direktori keluaran template dan manifest hash",
    )
    arguments = parser.parse_args(argv)
    try:
        if arguments.check:
            return check_templates(arguments.out_dir)
        paths = build_templates(arguments.out_dir)
    except (TemplateError, AutoOfficeError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    for path in paths:
        print(f"OK: {path}")
    print(f"OK: manifest {arguments.out_dir / HASH_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
