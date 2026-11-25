"""Kontrak berkas template PPTX terhadap spec layout."""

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
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from ..errors import DECK_TEMPLATE, DeckError

DATA_PACKAGE = "autooffice.deck_next"
SPEC_RESOURCE = "data/template-spec.yaml"
TEMPLATE_RESOURCE_DIR = "data/templates"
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
SLOT_TYPES = frozenset({"text", "bullets", "table", "chart", "diagram", "metric", "image"})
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

    layout: str
    placeholders: tuple[str, ...]


def _fail(path: str, message: str) -> Never:
    """Lempar error kontrak template."""
    raise DeckError(DECK_TEMPLATE, message, path=path)


def _mapping(value: object, path: str) -> dict[str, object]:
    """Validasi mapping spec."""
    if not isinstance(value, Mapping):
        _fail(path, "wajib berupa mapping")
    result: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            _fail(path, "kunci mapping wajib berupa teks")
        result[key] = item
    return result


def _items(value: object, path: str) -> list[object]:
    """Validasi array spec."""
    if not isinstance(value, (list, tuple)):
        _fail(path, "wajib berupa array")
    return list(value)


def _text(value: object, path: str) -> str:
    """Validasi teks spec tidak kosong."""
    if not isinstance(value, str):
        _fail(path, "wajib berupa teks")
    text = value.strip()
    if not text:
        _fail(path, "wajib berisi teks tidak kosong")
    return text


def _load_spec(path: Path | None) -> dict[str, object]:
    """Baca spec template dari package data atau path eksplisit."""
    source = path if path is not None else resources.files(DATA_PACKAGE).joinpath(SPEC_RESOURCE)
    try:
        text = source.read_text(encoding="utf-8-sig")
    except OSError as error:
        _fail("spec", f"spec template tidak dapat dibaca: {error}")
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        value = loader.load(text)
    except YAMLError as error:
        _fail("spec", f"spec template bukan YAML valid: {error}")
    return _mapping(value, "spec")


def _slot_specs(spec: Mapping[str, object]) -> dict[str, str]:
    """Petakan slot ke tipe dari spec."""
    raw_slots = _mapping(spec.get("slots"), "slots")
    result: dict[str, str] = {}
    for slot_id, raw_slot in raw_slots.items():
        path = f"slots.{slot_id}"
        slot = _mapping(raw_slot, path)
        kind = _text(slot.get("type"), f"{path}.type")
        if kind not in SLOT_TYPES:
            _fail(f"{path}.type", f"tipe slot {kind!r} tidak dikenal")
        result[slot_id] = kind
    return result


def _expected_placeholders(
    slot_ids: tuple[str, ...],
    slot_types: Mapping[str, str],
) -> tuple[str, ...]:
    """Daftar nama shape placeholder untuk satu layout."""
    result: list[str] = []
    for slot_id in slot_ids:
        if slot_id not in slot_types:
            _fail("slots", f"slot {slot_id!r} tidak didefinisikan")
        if slot_types[slot_id] == "metric":
            result.extend(
                (f"{PLACEHOLDER_PREFIX}{slot_id}_value", f"{PLACEHOLDER_PREFIX}{slot_id}_label")
            )
        else:
            result.append(f"{PLACEHOLDER_PREFIX}{slot_id}")
    return tuple(result)


def _layout_contracts(spec: Mapping[str, object]) -> tuple[_LayoutContract, ...]:
    """Baca urutan layout dan placeholder yang diwajibkan spec."""
    slot_types = _slot_specs(spec)
    raw_layouts = _mapping(spec.get("layouts"), "layouts")
    contracts: list[_LayoutContract] = []
    for layout, raw_layout in raw_layouts.items():
        path = f"layouts.{layout}"
        if layout not in LAYOUT_NAMES:
            _fail(path, f"layout {layout!r} tidak dikenal")
        layout_mapping = _mapping(raw_layout, path)
        rows = _items(layout_mapping.get("rows"), f"{path}.rows")
        slot_ids: list[str] = []
        for row_index, raw_row in enumerate(rows):
            row = _mapping(raw_row, f"{path}.rows[{row_index}]")
            raw_slots = _items(row.get("slots"), f"{path}.rows[{row_index}].slots")
            slot_ids.extend(
                _text(item, f"{path}.rows[{row_index}].slots[{slot_index}]")
                for slot_index, item in enumerate(raw_slots)
            )
        contracts.append(
            _LayoutContract(
                layout=layout,
                placeholders=_expected_placeholders(tuple(slot_ids), slot_types),
            )
        )
    names = tuple(contract.layout for contract in contracts)
    if names != LAYOUT_NAMES:
        _fail(
            "layouts",
            f"spec wajib memuat {len(LAYOUT_NAMES)} layout sesuai urutan kontrak",
        )
    return tuple(contracts)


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
    prefix = f"slides[{index}] layout {contract.layout!r}"
    violations: list[str] = []
    for name in sorted(expected - actual):
        violations.append(f"{prefix} kehilangan placeholder {name!r}")
    for name in sorted(actual - expected):
        violations.append(f"{prefix} memuat placeholder asing {name!r}")
    for name in sorted(name for name, count in counts.items() if count > 1):
        violations.append(f"{prefix} menduplikasi placeholder {name!r}")
    return tuple(violations)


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
    spec = _load_spec(spec_path)
    contracts = _layout_contracts(spec)
    presentation = _open_presentation(theme, path)
    slides = tuple(presentation.slides)
    violations: list[str] = []
    shape_counts: list[int] = []
    if len(slides) != len(contracts):
        violations.append(
            f"jumlah slide {len(slides)} tidak sama dengan jumlah layout {len(contracts)}"
        )
    for index, slide in enumerate(slides):
        if index >= len(contracts):
            violations.append(f"slides[{index}] kelebihan slide tanpa layout")
            shape_counts.append(len(slide.shapes))
            continue
        contract = contracts[index]
        violations.extend(_slide_violations(index, contract, slide))
        shape_counts.append(len(slide.shapes))
    for index in range(len(slides), len(contracts)):
        violations.append(f"slides[{index}] layout {contracts[index].layout!r} tidak ditemukan")
        shape_counts.append(0)
    return TemplateReport(
        theme=theme,
        layouts=tuple(contract.layout for contract in contracts),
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
    "LAYOUT_NAMES",
    "THEME_NAMES",
    "TemplateReport",
    "assert_template",
    "check_template",
]
