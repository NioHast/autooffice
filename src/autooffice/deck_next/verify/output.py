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
from ..math.verify import verify_math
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


def _cell_text(cell: Any) -> str:
    """Gabungkan teks seluruh paragraf satu sel a:tc tanpa mengubah isinya."""
    paragraphs = list(cell.iter(qn("a:p")))
    if not paragraphs:
        return "".join(element.text or "" for element in cell.iter(qn("a:t")))
    return "\n".join(
        "".join(element.text or "" for element in paragraph.iter(qn("a:t")))
        for paragraph in paragraphs
    )


def _table_structure_violations(
    table: Any,
    block: Any,
    prefix: str,
) -> list[str]:
    """Periksa jumlah baris, header firstRow, dan jumlah kolom per baris."""
    rows_value = block.payload.get("rows")
    columns_value = block.payload.get("columns")
    data_rows = len(rows_value) if isinstance(rows_value, (list, tuple)) else 0
    expected_rows = 1 + data_rows
    expected_columns = len(columns_value) if isinstance(columns_value, (list, tuple)) else 0
    rows = table.findall(qn("a:tr"))
    violations: list[str] = []
    if len(rows) != expected_rows:
        violations.append(
            f"{prefix} tabel {block.slot!r} memuat {len(rows)} baris, wajib {expected_rows}"
        )
    table_properties = table.find(qn("a:tblPr"))
    if table_properties is None or table_properties.get("firstRow") != "1":
        violations.append(f'{prefix} tabel {block.slot!r} tidak memakai a:tblPr firstRow="1"')
    for row_index, row in enumerate(rows):
        cells = row.findall(qn("a:tc"))
        if len(cells) != expected_columns:
            violations.append(
                f"{prefix} tabel {block.slot!r} baris[{row_index}] memuat "
                f"{len(cells)} kolom, wajib {expected_columns}"
            )
    return violations


def _table_header_violations(
    rows: list[Any],
    columns_value: object,
    block: Any,
    prefix: str,
) -> list[str]:
    """Bandingkan teks header native dengan kolom IR."""
    if not rows or not isinstance(columns_value, (list, tuple)):
        return []
    violations: list[str] = []
    header_cells = rows[0].findall(qn("a:tc"))
    for column_index, expected in enumerate(columns_value):
        if column_index >= len(header_cells):
            continue
        actual = _cell_text(header_cells[column_index])
        if actual != str(expected):
            violations.append(
                f"{prefix} tabel {block.slot!r} header[{column_index}] {actual!r} "
                f"tidak sama dengan columns {expected!r}"
            )
    return violations


def _table_data_violations(
    rows: list[Any],
    rows_value: object,
    block: Any,
    prefix: str,
) -> list[str]:
    """Bandingkan teks sel data native dengan baris IR."""
    if not isinstance(rows_value, (list, tuple)):
        return []
    violations: list[str] = []
    for row_index, expected_row in enumerate(rows_value, start=1):
        if row_index >= len(rows):
            continue
        data_cells = rows[row_index].findall(qn("a:tc"))
        for column_index, expected in enumerate(expected_row):
            if column_index >= len(data_cells):
                continue
            actual = _cell_text(data_cells[column_index])
            if actual != str(expected):
                violations.append(
                    f"{prefix} tabel {block.slot!r} baris[{row_index}]"
                    f"[{column_index}] {actual!r} tidak sama dengan IR {expected!r}"
                )
    return violations


def _table_merge_violations(table: Any, block: Any, prefix: str) -> list[str]:
    """Laporkan atribut merged cell yang tidak dipakai template."""
    merged: set[str] = set()
    for cell in table.iter(qn("a:tc")):
        for attribute in ("gridSpan", "rowSpan", "hMerge", "vMerge"):
            if cell.get(attribute) is not None:
                merged.add(attribute)
    if not merged:
        return []
    return [f"{prefix} tabel {block.slot!r} memuat merged cell {sorted(merged)!r}"]


def _table_block_violations(table: Any, block: Any, prefix: str) -> list[str]:
    """Periksa satu tabel native terhadap blok table IR."""
    rows = table.findall(qn("a:tr"))
    rows_value = block.payload.get("rows")
    columns_value = block.payload.get("columns")
    violations = _table_structure_violations(table, block, prefix)
    violations.extend(_table_header_violations(rows, columns_value, block, prefix))
    violations.extend(_table_data_violations(rows, rows_value, block, prefix))
    violations.extend(_table_merge_violations(table, block, prefix))
    return violations


def _table_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa header, isi, jumlah baris/kolom, dan larangan merged cell."""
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
        violations.extend(_table_block_violations(frame[1], block, prefix))
    return violations


def _picture_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa picture diagram atau gambar dan kesamaan descr dengan alt IR."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind in {"diagram", "image"}]
    pictures = [shape for shape in slide.shapes if shape.shape_type == MSO_SHAPE_TYPE.PICTURE]
    if len(pictures) != len(blocks):
        violations.append(f"{prefix} memuat {len(pictures)} picture, wajib {len(blocks)}")
    for block in blocks:
        picture = next((shape for shape in pictures if shape.name == block.slot), None)
        if picture is None:
            violations.append(f"{prefix} picture {block.slot!r} tidak ditemukan")
            continue
        alt = block.payload.get("alt")
        if not isinstance(alt, str):
            violations.append(f"{prefix} {block.kind} {block.slot!r} tidak memiliki alt teks")
            continue
        description = picture._element.nvPicPr.cNvPr.get("descr", "")
        if description != alt:
            violations.append(
                f"{prefix} picture {block.slot!r} descr {description!r} "
                f"tidak sama dengan alt {alt!r}"
            )
    return violations


def _chart_plot_violations(
    plot: Any,
    block: Any,
    chart_ir: Any,
    prefix: str,
) -> list[str]:
    """Periksa kategori, jumlah seri, nama, dan nilai native chart."""
    violations: list[str] = []
    categories = tuple(str(item) for item in plot.categories)
    if categories != chart_ir.categories:
        violations.append(
            f"{prefix} chart {block.slot!r} memuat {len(categories)} kategori, "
            f"wajib {len(chart_ir.categories)}"
        )
    native_series = tuple(plot.series)
    if len(native_series) != len(chart_ir.series):
        violations.append(
            f"{prefix} chart {block.slot!r} memuat {len(native_series)} seri, "
            f"wajib {len(chart_ir.series)}"
        )
    for index, (actual, expected) in enumerate(zip(native_series, chart_ir.series, strict=False)):
        if actual.name != expected.name:
            violations.append(
                f"{prefix} chart {block.slot!r} seri[{index}] name "
                f"{actual.name!r} tidak sama dengan IR {expected.name!r}"
            )
        values = tuple(float(value) for value in actual.values)
        if values != expected.values:
            violations.append(
                f"{prefix} chart {block.slot!r} seri[{index}] nilai "
                f"{values!r} tidak sama dengan IR {expected.values!r}"
            )
    return violations


def _chart_content_violations(
    chart: Any,
    block: Any,
    chart_ir: Any,
    prefix: str,
) -> list[str]:
    """Periksa title, unit, dan isi plot chart native."""
    violations: list[str] = []
    title = chart.chart_title.text_frame.text if chart.has_title else ""
    if title != chart_ir.title:
        violations.append(
            f"{prefix} chart {block.slot!r} title {title!r} tidak sama dengan IR {chart_ir.title!r}"
        )
    if chart_ir.unit is not None and chart_ir.kind != "donut":
        value_axis = chart.value_axis
        unit = value_axis.axis_title.text_frame.text if value_axis.has_title else ""
        if unit != chart_ir.unit:
            violations.append(
                f"{prefix} chart {block.slot!r} unit {unit!r} "
                f"tidak sama dengan IR {chart_ir.unit!r}"
            )
    plots = chart.plots
    if not plots:
        violations.append(f"{prefix} chart {block.slot!r} tidak memiliki plot")
    else:
        violations.extend(_chart_plot_violations(plots[0], block, chart_ir, prefix))
    return violations


def _chart_legend_violations(
    slide: Any,
    block: Any,
    chart_ir: Any,
    prefix: str,
) -> list[str]:
    """Periksa keberadaan dan teks legend chart."""
    legend = next(
        (item for item in slide.shapes if item.name in {"legend", "ph_legend"}),
        None,
    )
    if chart_ir.legend:
        expected_text = "\n".join(chart_ir.legend)
        if legend is None:
            return [f"{prefix} chart {block.slot!r} kehilangan legend"]
        if not legend.has_text_frame or legend.text_frame.text != expected_text:
            actual_text = legend.text_frame.text if legend.has_text_frame else ""
            return [
                f"{prefix} chart {block.slot!r} legend {actual_text!r} "
                f"tidak sama dengan IR {expected_text!r}"
            ]
        return []
    if legend is not None:
        return [f"{prefix} chart {block.slot!r} tidak memakai legend tetapi shape legend ada"]
    return []


def _chart_shape_violations(
    slide: Any,
    shape: Any,
    block: Any,
    chart_ir: Any,
    prefix: str,
) -> list[str]:
    """Periksa satu chart native beserta legend pada slide."""
    violations: list[str] = []
    description = shape._element.nvGraphicFramePr.cNvPr.get("descr", "")
    if description != chart_ir.alt:
        violations.append(
            f"{prefix} chart {block.slot!r} descr {description!r} "
            f"tidak sama dengan alt {chart_ir.alt!r}"
        )
    try:
        violations.extend(_chart_content_violations(shape.chart, block, chart_ir, prefix))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        violations.append(f"{prefix} chart {block.slot!r} tidak dapat dibaca: {error}")
        return violations
    violations.extend(_chart_legend_violations(slide, block, chart_ir, prefix))
    return violations


def _chart_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa chart native, data, alt, dan legend terhadap IR."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind == "chart"]
    chart_shapes = [shape for shape in slide.shapes if shape.has_chart]
    if len(chart_shapes) != len(blocks):
        violations.append(f"{prefix} memuat {len(chart_shapes)} chart native, wajib {len(blocks)}")
    for block in blocks:
        chart_ir = block.chart
        if chart_ir is None:
            violations.append(f"{prefix} chart {block.slot!r} tidak memiliki data IR")
            continue
        shape = next((item for item in chart_shapes if item.name == block.slot), None)
        if shape is None:
            violations.append(f"{prefix} chart {block.slot!r} tidak ditemukan sebagai chart native")
            continue
        violations.extend(_chart_shape_violations(slide, shape, block, chart_ir, prefix))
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
    violations.extend(_chart_violations(slide, slide_ir, prefix))
    violations.extend(_notes_violations(slide, slide_ir, prefix))
    violations.extend(_xml_violations(slide, prefix))
    return violations


def _chart_part_violations(path: Path, deck: DeckIR) -> list[str]:
    """Periksa jumlah part chart native dan workbook tertanam pada paket."""
    expected = sum(1 for slide in deck.slides for block in slide.blocks if block.kind == "chart")
    try:
        with zipfile.ZipFile(path) as archive:
            names = tuple(archive.namelist())
    except (OSError, zipfile.BadZipFile) as error:
        return [f"paket PPTX tidak dapat dibaca untuk chart: {error}"]
    chart_parts = tuple(
        name for name in names if name.startswith("ppt/charts/chart") and name.endswith(".xml")
    )
    embeddings = tuple(
        name
        for name in names
        if name.startswith("ppt/embeddings/") and name.lower().endswith(".xlsx")
    )
    violations: list[str] = []
    if len(chart_parts) != expected:
        violations.append(f"paket memuat {len(chart_parts)} part chart, wajib {expected}")
    if len(embeddings) != expected:
        violations.append(f"paket memuat {len(embeddings)} workbook tertanam, wajib {expected}")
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
    violations.extend(_chart_part_violations(path, deck))
    violations.extend(verify_math(path, deck))
    if violations:
        raise DeckError(DECK_OUTPUT, "; ".join(violations), path=str(path))


__all__ = ["verify_output"]
