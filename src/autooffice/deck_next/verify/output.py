"""Verifikasi struktural hasil PPTX deck v2."""

import zipfile
from collections.abc import Mapping
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Never

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError
from pptx.oxml.ns import qn
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from ..errors import DECK_OUTPUT, DeckError
from ..model.ir import DeckIR, SlideIR

DATA_PACKAGE = "autooffice.deck_next"
SPEC_RESOURCE = "data/template-spec.yaml"


def _fail(message: str, path: str) -> Never:
    """Lempar error verifikasi output."""
    raise DeckError(DECK_OUTPUT, message, path=path)


def _mapping(value: object, path: str) -> Mapping[str, object]:
    """Validasi mapping spec internal."""
    if not isinstance(value, Mapping):
        _fail(f"{path} wajib berupa mapping", "output")
    return value


def _spec() -> Mapping[str, object]:
    """Baca spec template dari package data."""
    resource = resources.files(DATA_PACKAGE).joinpath(SPEC_RESOURCE)
    try:
        text = resource.read_text(encoding="utf-8-sig")
    except OSError as error:
        _fail(f"spec template tidak dapat dibaca: {error}", "output")
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        value = loader.load(text)
    except YAMLError as error:
        _fail(f"spec template bukan YAML valid: {error}", "output")
    return _mapping(value, "spec")


@lru_cache(maxsize=1)
def _layout_slots() -> dict[str, tuple[str, ...]]:
    """Petakan layout ke urutan id slot dari spec."""
    layouts = _mapping(_spec().get("layouts"), "layouts")
    result: dict[str, tuple[str, ...]] = {}
    for layout, raw_layout in layouts.items():
        rows = _mapping(raw_layout, f"layouts.{layout}").get("rows")
        if not isinstance(rows, (list, tuple)):
            _fail(f"layouts.{layout}.rows wajib array", "output")
        slots: list[str] = []
        for raw_row in rows:
            row_slots = _mapping(raw_row, f"layouts.{layout}.rows").get("slots")
            if not isinstance(row_slots, (list, tuple)):
                _fail(f"layouts.{layout}.rows.slots wajib array", "output")
            slots.extend(str(slot) for slot in row_slots)
        result[layout] = tuple(slots)
    return result


@lru_cache(maxsize=1)
def _slot_samples() -> dict[str, tuple[str, ...]]:
    """Petakan id slot ke seluruh teks contoh dari spec."""
    slots = _mapping(_spec().get("slots"), "slots")
    result: dict[str, tuple[str, ...]] = {}
    for slot, raw_slot in slots.items():
        mapping = _mapping(raw_slot, f"slots.{slot}")
        samples: list[str] = []
        for key in ("sample", "sample_label"):
            value = mapping.get(key)
            if isinstance(value, str) and value:
                samples.append(value)
        result[slot] = tuple(samples)
    return result


def _slide_texts(slide: Any) -> set[str]:
    """Kumpulkan seluruh nilai a:t pada satu slide."""
    texts: set[str] = set()
    for element in slide._element.iter(qn("a:t")):
        if element.text:
            texts.add(element.text.strip())
    return texts


def _sample_parts(samples: tuple[str, ...]) -> tuple[str, ...]:
    """Pecah teks contoh menjadi baris yang bisa dibandingkan."""
    parts: list[str] = []
    for sample in samples:
        parts.extend(part.strip() for part in sample.splitlines() if part.strip())
    return tuple(parts)


@lru_cache(maxsize=1)
def _layout_sample_parts() -> dict[str, tuple[str, ...]]:
    """Petakan layout ke seluruh teks contoh slot miliknya."""
    samples_by_slot = _slot_samples()
    result: dict[str, tuple[str, ...]] = {}
    for layout, slots in _layout_slots().items():
        parts: list[str] = []
        for slot in slots:
            for part in _sample_parts(samples_by_slot.get(slot, ())):
                if part not in parts:
                    parts.append(part)
        result[layout] = tuple(parts)
    return result


def _payload_texts(value: object) -> set[str]:
    """Kumpulkan seluruh teks payload satu blok."""
    if isinstance(value, str):
        normalized = value.replace("\r\n", "\n").replace("\r", "\n")
        return {part.strip() for part in normalized.split("\n") if part.strip()}
    if isinstance(value, Mapping):
        texts: set[str] = set()
        for item in value.values():
            texts.update(_payload_texts(item))
        return texts
    if isinstance(value, (list, tuple)):
        texts = set()
        for item in value:
            texts.update(_payload_texts(item))
        return texts
    return set()


def _present_texts(slide_ir: SlideIR) -> set[str]:
    """Teks yang memang berasal dari blok present, bukan sisa template."""
    texts: set[str] = set()
    for block in slide_ir.blocks:
        texts.update(_payload_texts(block.payload))
    return texts


def _table_frames(slide: Any) -> tuple[tuple[Any, Any], ...]:
    """Ambil graphicFrame beserta elemen a:tbl native pada slide."""
    frames: list[tuple[Any, Any]] = []
    for shape in slide.shapes:
        element = shape._element
        if element.tag != qn("p:graphicFrame"):
            continue
        table = element.find(".//" + qn("a:tbl"))
        if table is not None:
            frames.append((shape, table))
    return tuple(frames)


def _table_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa jumlah baris/kolom tabel dan larangan merged cell."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind == "table"]
    frames = _table_frames(slide)
    if len(frames) != len(blocks):
        violations.append(f"{prefix} memuat {len(frames)} tabel native a:tbl, wajib {len(blocks)}")
    for block in blocks:
        frame = next(
            ((shape, table) for shape, table in frames if shape.name == block.slot),
            None,
        )
        if frame is None:
            violations.append(f"{prefix} tabel {block.slot!r} tidak ditemukan sebagai a:tbl")
            continue
        _, table = frame
        rows_value = block.payload.get("rows")
        columns_value = block.payload.get("columns")
        expected_rows = len(rows_value) if isinstance(rows_value, (list, tuple)) else 0
        expected_columns = len(columns_value) if isinstance(columns_value, (list, tuple)) else 0
        rows = table.findall(qn("a:tr"))
        if len(rows) != expected_rows:
            violations.append(
                f"{prefix} tabel {block.slot!r} memuat {len(rows)} baris, wajib {expected_rows}"
            )
        for row_index, row in enumerate(rows):
            cells = row.findall(qn("a:tc"))
            if len(cells) != expected_columns:
                violations.append(
                    f"{prefix} tabel {block.slot!r} baris[{row_index}] memuat "
                    f"{len(cells)} kolom, wajib {expected_columns}"
                )
        merged: set[str] = set()
        for cell in table.iter(qn("a:tc")):
            for attribute in ("gridSpan", "rowSpan", "hMerge", "vMerge"):
                if cell.get(attribute) is not None:
                    merged.add(attribute)
        if merged:
            violations.append(
                f"{prefix} tabel {block.slot!r} memuat merged cell {sorted(merged)!r}"
            )
    return violations


def _picture_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa picture diagram dan kesamaan descr dengan alt IR."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind == "diagram"]
    pictures = [shape for shape in slide.shapes if shape.shape_type == MSO_SHAPE_TYPE.PICTURE]
    if len(pictures) != len(blocks):
        violations.append(f"{prefix} memuat {len(pictures)} picture, wajib {len(blocks)} diagram")
    for block in blocks:
        picture = next((shape for shape in pictures if shape.name == block.slot), None)
        if picture is None:
            violations.append(f"{prefix} picture {block.slot!r} tidak ditemukan")
            continue
        alt = block.payload.get("alt")
        if not isinstance(alt, str):
            violations.append(f"{prefix} diagram {block.slot!r} tidak memiliki alt teks")
            continue
        description = picture._element.nvPicPr.cNvPr.get("descr", "")
        if description != alt:
            violations.append(
                f"{prefix} picture {block.slot!r} descr {description!r} "
                f"tidak sama dengan alt {alt!r}"
            )
    return violations


def _notes_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa notes slide bila IR memuat notes."""
    if slide_ir.notes is None:
        return []
    if not slide.has_notes_slide:
        return [f"{prefix} tidak memiliki notes slide"]
    notes_text = slide.notes_slide.notes_text_frame.text
    if notes_text != slide_ir.notes:
        return [f"{prefix} notes {notes_text!r} tidak sama dengan IR {slide_ir.notes!r}"]
    return []


def _xml_violations(slide: Any, prefix: str) -> list[str]:
    """Periksa timing, transition, dan XML slide yang tidak valid."""
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        root = etree.fromstring(slide.part.blob, parser=parser)
    except etree.LxmlError as error:
        return [f"{prefix} XML slide tidak valid: {error}"]
    violations: list[str] = []
    if root.find(".//" + qn("p:timing")) is not None:
        violations.append(f"{prefix} memuat p:timing")
    if root.find(".//" + qn("p:transition")) is not None:
        violations.append(f"{prefix} memuat p:transition")
    return violations


def _slide_violations(slide: Any, slide_ir: SlideIR, index: int) -> list[str]:
    """Periksa satu slide terhadap IR dan kontrak output."""
    prefix = f"slides[{index}] {slide_ir.slide_id!r}"
    violations: list[str] = []
    placeholders = [shape.name for shape in slide.shapes if shape.name.startswith("ph_")]
    if placeholders:
        violations.append(f"{prefix} menyisakan placeholder {sorted(placeholders)!r}")
    texts = _slide_texts(slide)
    expected_texts = _present_texts(slide_ir)
    for part in _layout_sample_parts().get(slide_ir.layout, ()):
        if part in texts and part not in expected_texts:
            violations.append(f"{prefix} memuat teks contoh {part!r}")
    violations.extend(_table_violations(slide, slide_ir, prefix))
    violations.extend(_picture_violations(slide, slide_ir, prefix))
    violations.extend(_notes_violations(slide, slide_ir, prefix))
    violations.extend(_xml_violations(slide, prefix))
    return violations


def verify_output(path: Path, deck: DeckIR) -> None:
    """Buka output dengan python-pptx dan lempar DECK-OUTPUT bila melanggar."""
    try:
        presentation = Presentation(str(path))
    except (OSError, PackageNotFoundError, ValueError, KeyError, zipfile.BadZipFile) as error:
        raise DeckError(
            DECK_OUTPUT, f"output tidak dapat dibuka: {error}", path=str(path)
        ) from error
    violations: list[str] = []
    if len(presentation.slides) != len(deck.slides):
        violations.append(
            f"jumlah slide {len(presentation.slides)} tidak sama dengan IR {len(deck.slides)}"
        )
    for index, (slide, slide_ir) in enumerate(zip(presentation.slides, deck.slides, strict=False)):
        violations.extend(_slide_violations(slide, slide_ir, index))
    if violations:
        raise DeckError(DECK_OUTPUT, "; ".join(violations), path=str(path))


__all__ = ["verify_output"]
