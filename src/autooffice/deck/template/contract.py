"""Kontrak berkas template PPTX terhadap spec grid area.

Kontrak menurunkan placeholder, jumlah shape, dan rect setiap area dari
``template/spec.py``. Geometri dihitung dari bobot row dan token theme yang
sama dengan generator sehingga perubahan span pada spec terdeteksi sebagai
pelanggaran template, bukan hanya perubahan nama shape.
"""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Never

from pptx import Presentation
from pptx.exc import PackageNotFoundError
from pptx.presentation import Presentation as PresentationType
from pptx.slide import Slide

from autooffice.design.theme import Theme, resolve_theme

from ..errors import DECK_TEMPLATE, DeckError
from .spec import (
    CARD_TEXT_ROLES,
    LAYOUT_NAMES,
    LIST_ROWS,
    TOC_GROUP_ROWS,
    Area,
    Grid,
    LayoutSpec,
    NumberedRowLayout,
    SlotSpec,
    Spec,
    SpecError,
    card_rule_rect,
    card_text_rects,
    list_decor_names,
    list_placeholder_names,
    list_row_names,
    load_spec,
    matrix_text_rects,
    numbered_row_rects,
    row_heights,
    surface_rect,
    text_rect,
    toc_group_decor_names,
    toc_group_placeholder_names,
    toc_group_row_names,
    validate_frame_bounds,
)

DATA_PACKAGE = "autooffice.deck"
TEMPLATE_RESOURCE_DIR = "data/templates"
THEME_NAMES: tuple[str, ...] = ("indigo", "hitam")
PLACEHOLDER_PREFIX = "ph_"


@dataclass(frozen=True, slots=True)
class TemplateReport:
    """Hasil pemeriksaan satu template."""

    theme: str
    layouts: tuple[str, ...]
    shape_counts: tuple[int, ...]
    violations: tuple[str, ...]

    @property
    def ok(self) -> bool:
        """True bila tidak ada pelanggaran kontrak."""
        return not self.violations

    @property
    def shape_count(self) -> int:
        """Jumlah shape pada seluruh slide yang diperiksa."""
        return sum(self.shape_counts)


@dataclass(frozen=True, slots=True)
class _LayoutContract:
    """Layout dan placeholder yang diwajibkan spec."""

    layout: LayoutSpec
    placeholders: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ExpectedShape:
    """Nama shape dan rect yang diharapkan untuk satu area."""

    name: str
    rect: tuple[int, int, int, int]
    exact: bool = True


@dataclass(frozen=True, slots=True)
class _CheckContext:
    """Slot, grid, dan theme yang dipakai pemeriksaan satu template."""

    slots: Mapping[str, SlotSpec]
    grid: Grid
    theme: Theme


def _fail(path: str, message: str) -> Never:
    """Lempar error kontrak template."""
    raise DeckError(DECK_TEMPLATE, message, path=path)


def _load_spec_or_fail(path: Path | None) -> Spec:
    """Muat spec atau ubah error loader menjadi DECK-TEMPLATE."""
    try:
        return load_spec(path)
    except SpecError as error:
        _fail(error.path or "spec", error.message)


def _placeholder_names(area: Area, slot: SlotSpec) -> tuple[str, ...]:
    """Nama shape placeholder untuk satu area sesuai kind slot."""
    if slot.kind == "metric":
        return (f"{PLACEHOLDER_PREFIX}{area.name}_value", f"{PLACEHOLDER_PREFIX}{area.name}_label")
    if slot.kind == "matrix":
        return (f"{PLACEHOLDER_PREFIX}{area.name}_heading", f"{PLACEHOLDER_PREFIX}{area.name}_text")
    if slot.kind == "card":
        return tuple(f"{PLACEHOLDER_PREFIX}{area.name}_{role}" for role in CARD_TEXT_ROLES)
    if slot.kind == "toc_group":
        return toc_group_placeholder_names(area.name)
    if slot.kind == "list_items":
        return list_placeholder_names()
    return (f"{PLACEHOLDER_PREFIX}{area.name}",)


def _layout_contracts(spec: Spec) -> tuple[_LayoutContract, ...]:
    """Turunkan placeholder setiap layout dari area dan slot spec."""
    contracts: list[_LayoutContract] = []
    for layout in spec.layouts:
        placeholders: list[str] = []
        for area in layout.areas:
            slot = spec.slots[area.name]
            placeholders.extend(_placeholder_names(area, slot))
        contracts.append(_LayoutContract(layout=layout, placeholders=tuple(placeholders)))
    names = tuple(contract.layout.layout_id for contract in contracts)
    if names != LAYOUT_NAMES:
        _fail(
            "layouts",
            f"spec wajib memuat {len(LAYOUT_NAMES)} layout sesuai urutan kontrak",
        )
    return tuple(contracts)


def _metric_rects(
    area: Area,
    slot: SlotSpec,
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Rect area untuk pasangan shape metric."""
    rect = text_rect(area, heights, grid, theme)
    return tuple(
        _ExpectedShape(name=name, rect=rect, exact=False) for name in _placeholder_names(area, slot)
    )


def _matrix_rects(
    area: Area,
    slot: SlotSpec,
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Rect heading dan teks matrix dari row yang dilintasi area."""
    heading_rect, text_rect_ = matrix_text_rects(area, heights, grid, theme)
    heading, text = _placeholder_names(area, slot)
    return (
        _ExpectedShape(name=heading, rect=heading_rect),
        _ExpectedShape(name=text, rect=text_rect_),
    )


def _numbered_expected_shapes(
    area: Area,
    slot: SlotSpec,
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Rect seluruh nomor dan teks baris bernomor satu area."""
    if slot.kind == "toc_group":
        rows = TOC_GROUP_ROWS
        number_width = theme.toc.number_width_emu
        divider = theme.toc.divider_emu
        inset = True
        names = tuple(toc_group_row_names(area.name, row) for row in range(1, rows + 1))
    else:
        rows = LIST_ROWS
        number_width = theme.list.number_width_emu
        divider = theme.list.divider_emu
        inset = False
        names = tuple(list_row_names(row) for row in range(1, rows + 1))
    rects = numbered_row_rects(
        area,
        heights,
        grid,
        theme,
        NumberedRowLayout(
            rows=rows,
            number_width_emu=number_width,
            divider_emu=divider,
            inset_surface=inset,
        ),
    )
    expected: list[_ExpectedShape] = []
    for row_names, row_rects in zip(names, rects, strict=True):
        expected.append(_ExpectedShape(name=row_names[0], rect=row_rects[0]))
        expected.append(_ExpectedShape(name=row_names[1], rect=row_rects[1]))
    return tuple(expected)


def _expected_shapes(
    contract: _LayoutContract,
    slots: Mapping[str, SlotSpec],
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Daftar shape dan rect yang diharapkan untuk satu layout."""
    expected: list[_ExpectedShape] = []
    for area in contract.layout.areas:
        slot = slots[area.name]
        if slot.kind == "metric":
            expected.extend(_metric_rects(area, slot, heights, grid, theme))
        elif slot.kind == "matrix":
            expected.extend(_matrix_rects(area, slot, heights, grid, theme))
        elif slot.kind == "card":
            rects = card_text_rects(area, heights, grid, theme)
            expected.extend(
                _ExpectedShape(
                    name=f"{PLACEHOLDER_PREFIX}{area.name}_{role}",
                    rect=rects[role],
                )
                for role in CARD_TEXT_ROLES
            )
        elif slot.kind in {"toc_group", "list_items"}:
            expected.extend(_numbered_expected_shapes(area, slot, heights, grid, theme))
        else:
            expected.append(
                _ExpectedShape(
                    name=f"{PLACEHOLDER_PREFIX}{area.name}",
                    rect=text_rect(area, heights, grid, theme),
                )
            )
    return tuple(expected)


def _expected_surfaces(
    contract: _LayoutContract,
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Daftar shape surface kartu atau bar catatan untuk satu layout."""
    return tuple(
        _ExpectedShape(
            name=f"surface_{area.name}",
            rect=surface_rect(area, heights, grid, theme),
        )
        for area in contract.layout.areas
        if area.surface is not None
    )


def _slide_violations(
    index: int,
    contract: _LayoutContract,
    slide: Slide,
) -> tuple[str, ...]:
    """Bandingkan placeholder satu slide dengan kontrak layout."""
    names = tuple(shape.name for shape in slide.shapes if shape.name.startswith(PLACEHOLDER_PREFIX))
    counts = Counter(names)
    expected = set(contract.placeholders)
    actual = set(names)
    prefix = f"slides[{index}] layout {contract.layout.layout_id!r}"
    violations: list[str] = []
    for name in sorted(expected - actual):
        violations.append(f"{prefix} kehilangan placeholder {name!r}")
    for name in sorted(actual - expected):
        violations.append(f"{prefix} memuat placeholder asing {name!r}")
    for name in sorted(name for name, count in counts.items() if count > 1):
        violations.append(f"{prefix} menduplikasi placeholder {name!r}")
    return tuple(violations)


def _geometry_violations(
    index: int,
    contract: _LayoutContract,
    slide: Slide,
    context: _CheckContext,
) -> tuple[str, ...]:
    """Bandingkan rect shape dengan rect area yang dihitung dari spec."""
    grid = context.grid
    heights = (
        ()
        if contract.layout.frame
        else row_heights(contract.layout.rows, grid.content_height_emu, grid.row_gap_emu)
    )
    shapes = {
        shape.name: shape for shape in slide.shapes if shape.name.startswith(PLACEHOLDER_PREFIX)
    }
    prefix = f"slides[{index}] layout {contract.layout.layout_id!r}"
    violations: list[str] = []
    for expected in _expected_shapes(contract, context.slots, heights, grid, context.theme):
        shape = shapes.get(expected.name)
        if shape is None:
            continue
        actual = (shape.left, shape.top, shape.width, shape.height)
        if expected.exact:
            if actual != expected.rect:
                violations.append(
                    f"{prefix} area {expected.name!r} memakai rect {actual}, "
                    f"diharapkan {expected.rect}"
                )
        elif actual[0] != expected.rect[0] or actual[2] != expected.rect[2]:
            violations.append(
                f"{prefix} area {expected.name!r} memakai kolom {actual[0]}:{actual[2]}, "
                f"diharapkan {expected.rect[0]}:{expected.rect[2]}"
            )
    return tuple(violations)


def _expected_decor(
    contract: _LayoutContract,
    slots: Mapping[str, SlotSpec],
    heights: tuple[int, ...],
    grid: Grid,
    theme: Theme,
) -> tuple[_ExpectedShape, ...]:
    """Garis aksen kartu dan divider baris bernomor yang diwajibkan spec."""
    expected: list[_ExpectedShape] = []
    for area in contract.layout.areas:
        slot = slots[area.name]
        if slot.kind == "card":
            expected.append(
                _ExpectedShape(
                    name=f"decor_{area.name}_rule",
                    rect=card_rule_rect(area, heights, grid, theme),
                )
            )
            continue
        if slot.kind not in {"toc_group", "list_items"}:
            continue
        if slot.kind == "toc_group":
            rows = TOC_GROUP_ROWS
            number_width = theme.toc.number_width_emu
            divider = theme.toc.divider_emu
            inset = True
            decor_names = toc_group_decor_names(area.name)
        else:
            rows = LIST_ROWS
            number_width = theme.list.number_width_emu
            divider = theme.list.divider_emu
            inset = False
            decor_names = list_decor_names()
        rects = numbered_row_rects(
            area,
            heights,
            grid,
            theme,
            NumberedRowLayout(
                rows=rows,
                number_width_emu=number_width,
                divider_emu=divider,
                inset_surface=inset,
            ),
        )
        expected.extend(
            _ExpectedShape(name=name, rect=row_rects[2])
            for name, row_rects in zip(decor_names, rects, strict=True)
        )
    return tuple(expected)


def _decor_violations(
    index: int,
    contract: _LayoutContract,
    slide: Slide,
    context: _CheckContext,
) -> tuple[str, ...]:
    """Bandingkan garis aksen kartu dengan rect dari token cards."""
    heights = (
        ()
        if contract.layout.frame
        else row_heights(
            contract.layout.rows,
            context.grid.content_height_emu,
            context.grid.row_gap_emu,
        )
    )
    shapes = {
        shape.name: shape
        for shape in slide.shapes
        if shape.name.startswith(("decor_card", "decor_group", "decor_item"))
    }
    expected = _expected_decor(
        contract,
        context.slots,
        heights,
        context.grid,
        context.theme,
    )
    prefix = f"slides[{index}] layout {contract.layout.layout_id!r}"
    violations: list[str] = []
    expected_names = {item.name for item in expected}
    for name in sorted(set(shapes) - expected_names):
        violations.append(f"{prefix} memuat dekorasi asing {name!r}")
    for item in expected:
        shape = shapes.get(item.name)
        if shape is None:
            violations.append(f"{prefix} kehilangan dekorasi {item.name!r}")
            continue
        actual = (shape.left, shape.top, shape.width, shape.height)
        if actual != item.rect:
            violations.append(
                f"{prefix} dekorasi {item.name!r} memakai rect {actual}, diharapkan {item.rect}"
            )
    return tuple(violations)


def _surface_violations(
    index: int,
    contract: _LayoutContract,
    slide: Slide,
    context: _CheckContext,
) -> tuple[str, ...]:
    """Bandingkan rect shape surface dengan area ber-surface pada spec."""
    grid = context.grid
    heights = (
        ()
        if contract.layout.frame
        else row_heights(contract.layout.rows, grid.content_height_emu, grid.row_gap_emu)
    )
    shapes = {shape.name: shape for shape in slide.shapes if shape.name.startswith("surface_")}
    expected = _expected_surfaces(contract, heights, grid, context.theme)
    prefix = f"slides[{index}] layout {contract.layout.layout_id!r}"
    violations: list[str] = []
    expected_names = {item.name for item in expected}
    for name in sorted(set(shapes) - expected_names):
        violations.append(f"{prefix} memuat surface asing {name!r}")
    for item in expected:
        shape = shapes.get(item.name)
        if shape is None:
            violations.append(f"{prefix} kehilangan surface {item.name!r}")
            continue
        actual = (shape.left, shape.top, shape.width, shape.height)
        if actual != item.rect:
            violations.append(
                f"{prefix} surface {item.name!r} memakai rect {actual}, diharapkan {item.rect}"
            )
    return tuple(violations)


def _validate_grid_columns(spec: Spec, grid: Grid) -> None:
    """Pastikan jumlah kolom spec sama dengan token grid theme."""
    if spec.columns == grid.columns:
        return
    _fail(
        "grid.columns",
        f"spec.grid.columns {spec.columns} tidak sama dengan grid theme {grid.columns}",
    )


def _open_presentation(theme: str, path: Path | None) -> PresentationType:
    """Buka template dari path eksplisit atau package data."""
    try:
        if path is not None:
            return Presentation(str(path))
        resource = resources.files(DATA_PACKAGE).joinpath(
            TEMPLATE_RESOURCE_DIR, f"template-{theme}.pptx"
        )
        with resources.as_file(resource) as extracted:
            return Presentation(str(extracted))
    except (OSError, PackageNotFoundError, ValueError) as error:
        _fail(f"templates.{theme}", f"template tidak dapat dibuka: {error}")


def check_template(
    theme: str,
    *,
    path: Path | None = None,
    spec_path: Path | None = None,
) -> TemplateReport:
    """Periksa satu template dan kembalikan laporan tanpa melempar pelanggaran."""
    if theme not in THEME_NAMES:
        _fail("theme", f"theme {theme!r} tidak dikenal; pilihan: {', '.join(THEME_NAMES)}")
    spec = _load_spec_or_fail(spec_path)
    resolved_theme = resolve_theme(theme)
    grid = Grid.from_theme(resolved_theme)
    _validate_grid_columns(spec, grid)
    try:
        validate_frame_bounds(spec, grid.slide_width_emu, grid.slide_height_emu)
    except SpecError as error:
        _fail(error.path or "layouts", error.message)
    contracts = _layout_contracts(spec)
    presentation = _open_presentation(theme, path)
    slides = tuple(presentation.slides)
    violations: list[str] = []
    shape_counts: list[int] = []
    if len(slides) != len(contracts):
        violations.append(
            f"jumlah slide {len(slides)} tidak sama dengan jumlah layout {len(contracts)}"
        )
    context = _CheckContext(spec.slots, grid, resolved_theme)
    for index, slide in enumerate(slides):
        if index >= len(contracts):
            violations.append(f"slides[{index}] kelebihan slide tanpa layout")
            shape_counts.append(len(slide.shapes))
            continue
        contract = contracts[index]
        violations.extend(_slide_violations(index, contract, slide))
        violations.extend(_geometry_violations(index, contract, slide, context))
        violations.extend(_surface_violations(index, contract, slide, context))
        violations.extend(_decor_violations(index, contract, slide, context))
        shape_counts.append(len(slide.shapes))
    for index in range(len(slides), len(contracts)):
        violations.append(
            f"slides[{index}] layout {contracts[index].layout.layout_id!r} tidak ditemukan"
        )
        shape_counts.append(0)
    return TemplateReport(
        theme=theme,
        layouts=tuple(contract.layout.layout_id for contract in contracts),
        shape_counts=tuple(shape_counts),
        violations=tuple(violations),
    )


def assert_template(theme: str, *, path: Path | None = None) -> TemplateReport:
    """Pastikan template memenuhi kontrak atau lempar DECK-TEMPLATE."""
    report = check_template(theme, path=path)
    if report.violations:
        raise DeckError(
            DECK_TEMPLATE,
            "kontrak template dilanggar: " + "; ".join(report.violations),
            path=f"templates.{theme}",
        )
    return report


__all__ = [
    "DATA_PACKAGE",
    "LAYOUT_NAMES",
    "TEMPLATE_RESOURCE_DIR",
    "THEME_NAMES",
    "TemplateReport",
    "assert_template",
    "check_template",
]
