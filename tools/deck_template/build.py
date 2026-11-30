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
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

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

from autooffice.deck.template.spec import (
    CARD_TEXT_ROLES,
    LIST_ROWS,
    TOC_GROUP_ROWS,
    Area,
    Grid,
    LayoutSpec,
    NumberedRowLayout,
    SlotSpec,
    Spec,
    area_rect,
    card_rule_rect,
    card_text_rects,
    list_row_names,
    load_spec,
    matrix_text_rects,
    numbered_row_rects,
    row_heights,
    surface_rect,
    text_rect,
    toc_group_row_names,
    validate_frame_bounds,
)
from autooffice.design.theme import Theme, resolve_theme
from autooffice.design.tokens import THEME_NAMES
from autooffice.errors import AutoOfficeError

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "src" / "autooffice" / "deck" / "data" / "templates"
HASH_FILE = "templates.sha256"
MEDIA_KINDS = frozenset({"table", "chart", "diagram", "image"})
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


class TemplateError(Exception):
    """Spec, token, atau paket template tidak dapat diproses."""


@dataclass(frozen=True, slots=True)
class TextStyle:
    """Gaya teks yang seluruhnya diresolusi dari token typography."""

    family: str
    size_pt: float
    weight: int
    color: str
    tracking_em: float
    uppercase: bool = False
    line_height: float = 1.0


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
    uppercase = False
    line_height = typography.line_height
    if role == "display":
        size, weight, color, tracking = (
            typography.display_pt,
            weights[3],
            colors.ink,
            typography.tracking_em,
        )
    elif role == "title":
        if layout_id in {"cover", "closing"}:
            size = typography.cover_title_pt
            line_height = typography.cover_title_line_height
        else:
            size = typography.title_pt
            line_height = typography.title_line_height
        weight, color, tracking = weights[2], colors.ink, typography.tracking_em
    elif role == "subtitle":
        if layout_id == "cover":
            size, weight, color = (
                typography.cover_subtitle_pt,
                weights[2],
                colors.accent_deep,
            )
        else:
            size, weight, color = (
                typography.cover_subtitle_pt,
                weights[0],
                colors.muted,
            )
        tracking = typography.tracking_em
        line_height = typography.cover_subtitle_line_height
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
        line_height = typography.caption_line_height
    elif role == "label":
        size, weight, color, tracking = (
            typography.label_pt,
            weights[1],
            colors.ink_secondary,
            typography.tracking_em,
        )
        line_height = typography.label_line_height
    elif role == "kicker":
        size, weight, color, tracking = (
            typography.kicker_pt,
            weights[2],
            colors.accent,
            typography.kicker_tracking_em,
        )
        uppercase = True
        line_height = typography.kicker_line_height
    elif role == "metric":
        size, weight, color, tracking = (
            typography.metric_pt,
            weights[3],
            colors.ink,
            typography.tracking_em,
        )
        line_height = typography.metric_line_height
    elif role == "author":
        size, weight, color, tracking = (
            typography.author_pt,
            weights[2],
            colors.ink,
            typography.tracking_em,
        )
        line_height = typography.author_line_height
    elif role == "affiliation":
        size, weight, color, tracking = (
            typography.affiliation_pt,
            weights[0],
            colors.ink_secondary,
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
        uppercase=uppercase,
        line_height=line_height,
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
    if style.uppercase:
        run_properties.set("cap", "all")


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
    margin_top_emu: int = 0,
    bullet: bool = False,
    absolute_line_spacing: bool = False,
) -> None:
    text_frame = shape.text_frame  # type: ignore[attr-defined]
    text_frame.clear()  # type: ignore[no-untyped-call]
    text_frame.word_wrap = True
    text_frame.auto_size = MSO_AUTO_SIZE.NONE
    text_frame.vertical_anchor = vertical
    text_frame.margin_left = Emu(margin_emu)
    text_frame.margin_right = Emu(margin_emu)
    text_frame.margin_top = Emu(margin_top_emu)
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
        paragraph.line_spacing = (
            Pt(style.size_pt * style.line_height) if absolute_line_spacing else style.line_height
        )
        if bullet:
            _add_bullet(paragraph, theme)
        for run in paragraph.runs:
            _apply_run(run, style)


def _line_height_emu(style: TextStyle, theme: Theme) -> int:
    return round(style.size_pt * style.line_height * 12700)


def _vertical_anchor(role: str) -> MSO_ANCHOR:
    if role in {"title", "kicker", "subtitle", "body", "label", "author", "affiliation"}:
        return MSO_ANCHOR.TOP
    return MSO_ANCHOR.MIDDLE


def _paragraph_alignment(align: str) -> PP_ALIGN:
    return PP_ALIGN.CENTER if align == "center" else PP_ALIGN.LEFT


def _area_anchor(area_anchor: str | None, role: str) -> MSO_ANCHOR:
    """Anchor teks dari override area atau default role."""
    if area_anchor == "top":
        return MSO_ANCHOR.TOP
    if area_anchor == "middle":
        return MSO_ANCHOR.MIDDLE
    if area_anchor == "bottom":
        return MSO_ANCHOR.BOTTOM
    return _vertical_anchor(role)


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
    anchor: str | None = None,
    margin_top_emu: int = 0,
) -> None:
    shape = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    shape.name = f"ph_{slot.name}"
    style = _role_style(theme, slot.role, layout_id)
    _set_text_frame(
        shape,
        slot.sample,
        style,
        theme,
        alignment=alignment,
        vertical=_area_anchor(anchor, slot.role),
        margin_top_emu=margin_top_emu,
        bullet=slot.kind == "bullets",
    )


def _add_surface(
    slide: Slide,
    name: str,
    surface: str,
    theme: Theme,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Emu(left), Emu(top), Emu(width), Emu(height)
    )
    shape.name = f"surface_{name}"
    if surface != "card":
        raise TemplateError(f"surface {surface!r} tidak dikenal; pilihan: card")
    shape.adjustments[0] = theme.card.radius_ratio
    shape.shadow.inherit = False
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(theme.card.fill)
    shape.line.color.rgb = _rgb(theme.colors.border)
    shape.line.width = Emu(theme.card.border_emu)


def _add_cover_decor(
    slide: Slide,
    layout: LayoutSpec,
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> None:
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Emu(0),
        Emu(0),
        Emu(theme.cover.bar_width_emu),
        Emu(grid.slide_height_emu),
    )
    bar.name = "decor_cover_bar"
    bar.shadow.inherit = False
    bar.fill.solid()
    bar.fill.fore_color.rgb = _rgb(theme.colors.accent)
    bar.line.fill.background()
    subtitle = next(
        (area for area in layout.areas if area.name == "subtitle"),
        None,
    )
    if subtitle is None:
        return
    _, top, _, height = area_rect(subtitle, heights, grid)
    rule = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Emu(grid.content_left_emu),
        Emu(top + height + theme.cover.rule_gap_emu),
        Emu(theme.cover.rule_width_emu),
        Emu(theme.cover.rule_height_emu),
    )
    rule.name = "decor_cover_rule"
    rule.shadow.inherit = False
    rule.fill.solid()
    rule.fill.fore_color.rgb = _rgb(theme.colors.accent)
    rule.line.fill.background()


def _add_slide_number(slide: Slide, theme: Theme) -> None:
    number = theme.slide_number
    shape = slide.shapes.add_textbox(
        Emu(number.left_emu),
        Emu(number.top_emu),
        Emu(number.width_emu),
        Emu(number.height_emu),
    )
    shape.name = "decor_slide_number"
    style = TextStyle(
        family=theme.typography.family,
        size_pt=number.size_pt,
        weight=theme.typography.weights[0],
        color=theme.colors.muted,
        tracking_em=theme.typography.tracking_em,
        line_height=1.0,
    )
    _set_text_frame(
        shape,
        "00",
        style,
        theme,
        alignment=PP_ALIGN.RIGHT,
        vertical=MSO_ANCHOR.TOP,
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
    shape.name = f"ph_{slot.name}"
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
        raise TemplateError(f"slot metric '{slot.name}' tidak memiliki sample_label")
    value_style = _role_style(theme, "metric", "kpi")
    label_style = _role_style(theme, "label", "kpi")
    value_height = _line_height_emu(value_style, theme)
    label_height = _line_height_emu(label_style, theme)
    needed = value_height + label_height
    if needed > height:
        raise TemplateError(
            f"slot metric '{slot.name}' membutuhkan {needed} EMU, melebihi row {height} EMU"
        )
    offset = (height - needed) // 2
    value_shape = slide.shapes.add_textbox(
        Emu(left), Emu(top + offset), Emu(width), Emu(value_height)
    )
    value_shape.name = f"ph_{slot.name}_value"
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
    label_shape.name = f"ph_{slot.name}_label"
    _set_text_frame(
        label_shape,
        slot.sample_label,
        label_style,
        theme,
        alignment=alignment,
        vertical=MSO_ANCHOR.TOP,
    )


def _add_matrix_slot(
    slide: Slide,
    slot: SlotSpec,
    theme: Theme,
    layout_id: str,
    *,
    heading_rect: tuple[int, int, int, int],
    text_rect: tuple[int, int, int, int],
    alignment: PP_ALIGN,
) -> None:
    if slot.sample_text is None:
        raise TemplateError(f"slot matrix '{slot.name}' tidak memiliki sample_text")
    heading_shape = slide.shapes.add_textbox(
        Emu(heading_rect[0]),
        Emu(heading_rect[1]),
        Emu(heading_rect[2]),
        Emu(heading_rect[3]),
    )
    heading_shape.name = f"ph_{slot.name}_heading"
    heading_style = _role_style(theme, slot.role, layout_id)
    _set_text_frame(
        heading_shape,
        slot.sample,
        heading_style,
        theme,
        alignment=alignment,
        vertical=_vertical_anchor(slot.role),
    )
    text_shape = slide.shapes.add_textbox(
        Emu(text_rect[0]),
        Emu(text_rect[1]),
        Emu(text_rect[2]),
        Emu(text_rect[3]),
    )
    text_shape.name = f"ph_{slot.name}_text"
    text_style = _role_style(theme, slot.role_text, layout_id)
    _set_text_frame(
        text_shape,
        slot.sample_text,
        text_style,
        theme,
        alignment=alignment,
        vertical=_vertical_anchor(slot.role_text),
    )


def _card_style(theme: Theme, role: str) -> TextStyle:
    """Gaya teks satu peran di dalam kartu cards-3."""
    typography = theme.typography
    cards = theme.cards.typography
    if role == "kicker":
        return TextStyle(
            family=typography.family,
            size_pt=cards.kicker_pt,
            weight=typography.weights[2],
            color=theme.colors.accent,
            tracking_em=typography.kicker_tracking_em,
            uppercase=True,
            line_height=typography.kicker_line_height,
        )
    if role == "title":
        return TextStyle(
            family=typography.family,
            size_pt=cards.title_pt,
            weight=typography.weights[2],
            color=theme.colors.ink,
            tracking_em=typography.tracking_em,
            line_height=typography.title_line_height,
        )
    if role == "body":
        return TextStyle(
            family=typography.family,
            size_pt=cards.body_pt,
            weight=typography.weights[0],
            color=theme.colors.ink,
            tracking_em=typography.tracking_em,
            line_height=typography.line_height,
        )
    if role == "metric":
        return TextStyle(
            family=typography.family,
            size_pt=cards.metric_pt,
            weight=typography.weights[3],
            color=theme.colors.ink,
            tracking_em=typography.tracking_em,
            line_height=typography.metric_line_height,
        )
    if role == "metric_label":
        return TextStyle(
            family=typography.family,
            size_pt=cards.metric_label_pt,
            weight=typography.weights[0],
            color=theme.colors.muted,
            tracking_em=typography.tracking_em,
            line_height=typography.label_line_height,
        )
    if role == "source":
        return TextStyle(
            family=typography.family,
            size_pt=cards.source_pt,
            weight=typography.weights[0],
            color=theme.colors.muted,
            tracking_em=typography.tracking_em,
            line_height=typography.caption_line_height,
        )
    raise TemplateError(f"role kartu tidak dikenal: {role}")


def _card_sample(slot: SlotSpec, role: str) -> str:
    """Teks contoh satu shape kartu dari metadata slot."""
    if role == "title":
        return slot.sample
    sample = getattr(slot, f"sample_{role}")
    if sample is None:
        raise TemplateError(f"slot kartu '{slot.name}' tidak memiliki sample_{role}")
    return sample


def _render_card(
    slide: Slide,
    area: Area,
    slot: SlotSpec,
    theme: Theme,
    heights: tuple[int, ...],
    grid: Grid,
    alignment: PP_ALIGN,
) -> None:
    """Render surface sudah dibuat sebelumnya, lalu garis aksen dan teks kartu."""
    rects = card_text_rects(area, heights, grid, theme)
    rule_left, rule_top, rule_width, rule_height = card_rule_rect(
        area,
        heights,
        grid,
        theme,
    )
    rule = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Emu(rule_left),
        Emu(rule_top),
        Emu(rule_width),
        Emu(rule_height),
    )
    rule.name = f"decor_{slot.name}_rule"
    rule.shadow.inherit = False
    rule.fill.solid()
    rule.fill.fore_color.rgb = _rgb(theme.colors.accent)
    rule.line.fill.background()
    for role in CARD_TEXT_ROLES:
        left, top, width, height = rects[role]
        shape = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
        shape.name = f"ph_{slot.name}_{role}"
        _set_text_frame(
            shape,
            _card_sample(slot, role),
            _card_style(theme, role),
            theme,
            alignment=alignment,
            vertical=MSO_ANCHOR.TOP,
            absolute_line_spacing=True,
        )


def _numbered_style(theme: Theme, kind: str, role: str) -> TextStyle:
    """Gaya nomor atau teks baris bernomor dari token toc/list."""
    typography = theme.typography
    if kind == "toc_group":
        if role == "number":
            size_pt, weight, color = (
                theme.toc.number_pt,
                typography.weights[2],
                theme.colors.accent,
            )
        else:
            size_pt, weight, color = (
                theme.toc.label_pt,
                typography.weights[0],
                theme.colors.ink,
            )
    elif role == "number":
        size_pt, weight, color = (
            theme.list.number_pt,
            typography.weights[2],
            theme.colors.accent,
        )
    else:
        size_pt, weight, color = (
            theme.list.text_pt,
            typography.weights[0],
            theme.colors.ink,
        )
    return TextStyle(
        family=typography.family,
        size_pt=size_pt,
        weight=weight,
        color=color,
        tracking_em=typography.tracking_em,
        line_height=typography.line_height,
    )


def _numbered_names(kind: str, area_name: str) -> tuple[tuple[str, str, str], ...]:
    """Nama nomor, teks, dan divider setiap baris bernomor."""
    if kind == "toc_group":
        return tuple(toc_group_row_names(area_name, row) for row in range(1, TOC_GROUP_ROWS + 1))
    return tuple(list_row_names(row) for row in range(1, LIST_ROWS + 1))


def _render_numbered_rows(
    slide: Slide,
    area: Area,
    slot: SlotSpec,
    theme: Theme,
    heights: tuple[int, ...],
    grid: Grid,
    alignment: PP_ALIGN,
    *,
    kind: str,
    start_number: int,
) -> None:
    """Render baris TOC atau list bernomor beserta divider-nya."""
    if kind == "toc_group":
        rows = TOC_GROUP_ROWS
        number_width = theme.toc.number_width_emu
        divider_height = theme.toc.divider_emu
        inset_surface = True
    else:
        rows = LIST_ROWS
        number_width = theme.list.number_width_emu
        divider_height = theme.list.divider_emu
        inset_surface = False
    lines = slot.sample.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if len(lines) < rows:
        raise TemplateError(
            f"slot bernomor '{slot.name}' membutuhkan {rows} baris sample, ditemukan {len(lines)}"
        )
    names = _numbered_names(kind, slot.name)
    rects = numbered_row_rects(
        area,
        heights,
        grid,
        theme,
        NumberedRowLayout(
            rows=rows,
            number_width_emu=number_width,
            divider_emu=divider_height,
            inset_surface=inset_surface,
        ),
    )
    number_style = _numbered_style(theme, kind, "number")
    text_style = _numbered_style(theme, kind, "text")
    for index, (row_names, row_rects) in enumerate(zip(names, rects, strict=True)):
        divider_left, divider_top, divider_width, divider_row_height = row_rects[2]
        divider = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(divider_left),
            Emu(divider_top),
            Emu(divider_width),
            Emu(divider_row_height),
        )
        divider.name = row_names[2]
        divider.shadow.inherit = False
        divider.fill.solid()
        divider.fill.fore_color.rgb = _rgb(theme.colors.border)
        divider.line.fill.background()

        number_left, number_top, number_row_width, number_row_height = row_rects[0]
        number = slide.shapes.add_textbox(
            Emu(number_left),
            Emu(number_top),
            Emu(number_row_width),
            Emu(number_row_height),
        )
        number.name = row_names[0]
        _set_text_frame(
            number,
            str(start_number + index),
            number_style,
            theme,
            alignment=alignment,
            vertical=MSO_ANCHOR.TOP,
            absolute_line_spacing=True,
        )

        text_left, text_top, text_width, text_height = row_rects[1]
        label = slide.shapes.add_textbox(
            Emu(text_left),
            Emu(text_top),
            Emu(text_width),
            Emu(text_height),
        )
        label.name = row_names[1]
        _set_text_frame(
            label,
            lines[index],
            text_style,
            theme,
            alignment=alignment,
            vertical=MSO_ANCHOR.TOP,
            absolute_line_spacing=True,
        )


def _render_layout(
    slide: Slide,
    layout: LayoutSpec,
    slots: Mapping[str, SlotSpec],
    grid: Grid,
    theme: Theme,
) -> None:
    heights = (
        () if layout.frame else row_heights(layout.rows, grid.content_height_emu, grid.row_gap_emu)
    )
    alignment = _paragraph_alignment(layout.align)
    toc_number = 1
    for area in layout.areas:
        slot = slots[area.name]
        if area.surface is not None:
            left, top, width, height = surface_rect(area, heights, grid, theme)
            _add_surface(
                slide,
                area.name,
                area.surface,
                theme,
                left=left,
                top=top,
                width=width,
                height=height,
            )
        left, top, width, height = text_rect(area, heights, grid, theme)
        if slot.kind in {"toc_group", "list_items"}:
            _render_numbered_rows(
                slide,
                area,
                slot,
                theme,
                heights,
                grid,
                alignment,
                kind=slot.kind,
                start_number=toc_number if slot.kind == "toc_group" else 1,
            )
            if slot.kind == "toc_group":
                toc_number += TOC_GROUP_ROWS
        elif slot.kind == "card":
            _render_card(
                slide,
                area,
                slot,
                theme,
                heights,
                grid,
                alignment,
            )
        elif slot.kind == "metric":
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
        elif slot.kind == "matrix":
            heading_rect, body_rect = matrix_text_rects(area, heights, grid, theme)
            _add_matrix_slot(
                slide,
                slot,
                theme,
                layout.layout_id,
                heading_rect=heading_rect,
                text_rect=body_rect,
                alignment=alignment,
            )
        elif slot.kind in MEDIA_KINDS:
            media_left, media_top, media_width, media_height = area_rect(area, heights, grid)
            _add_media_slot(
                slide,
                slot,
                theme,
                layout.layout_id,
                left=media_left,
                top=media_top,
                width=media_width,
                height=media_height,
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
                anchor=area.anchor,
                margin_top_emu=(theme.card.padding_y_emu if area.text_box == "surface" else 0),
            )


def _blank_layout(presentation: PresentationType) -> SlideLayout:
    for layout in presentation.slide_layouts:
        if layout.name == "Blank":
            return layout
    for layout in presentation.slide_layouts:
        if not layout.placeholders:
            return layout
    raise TemplateError("template library python-pptx tidak memiliki layout Blank")


def _apply_background(slide: Slide, theme: Theme, layout_id: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(
        theme.colors.surface if layout_id in {"cover", "closing"} else theme.colors.background
    )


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


def build_deck(spec: Spec, theme: Theme) -> bytes:
    """Bangun satu PPTX template untuk satu theme."""
    presentation = Presentation()
    presentation.slide_width = Emu(theme.grid.slide_width_emu)
    presentation.slide_height = Emu(theme.grid.slide_height_emu)
    _apply_theme(presentation, theme)
    _set_core_properties(presentation, theme)
    grid = Grid.from_theme(theme)
    if spec.columns != grid.columns:
        raise TemplateError(
            f"spec.grid.columns {spec.columns} tidak sama dengan grid theme {grid.columns}"
        )
    validate_frame_bounds(spec, grid.slide_width_emu, grid.slide_height_emu)
    layout = _blank_layout(presentation)
    for layout_spec in spec.layouts:
        slide = presentation.slides.add_slide(layout)
        _apply_background(slide, theme, layout_spec.layout_id)
        if layout_spec.layout_id in {"cover", "closing"}:
            heights = (
                ()
                if layout_spec.frame
                else row_heights(
                    layout_spec.rows,
                    grid.content_height_emu,
                    grid.row_gap_emu,
                )
            )
            _add_cover_decor(slide, layout_spec, heights, grid, theme)
        _render_layout(slide, layout_spec, spec.slots, grid, theme)
        if layout_spec.layout_id != "cover":
            _add_slide_number(slide, theme)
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
