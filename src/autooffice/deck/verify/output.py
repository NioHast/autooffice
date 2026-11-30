"""Verifikasi struktural hasil PPTX deck v2."""

import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Never

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError
from pptx.oxml.ns import qn

from ...design.theme import Theme, resolve_theme
from ..errors import DECK_OUTPUT, DeckError
from ..math.verify import verify_math
from ..model.ir import DeckIR, SlideIR
from ..template.spec import SlotSpec, default_spec


@dataclass(frozen=True, slots=True)
class _ChartContext:
    """Layout dan theme yang dipakai verifikasi satu chart."""

    slide_ir: SlideIR
    theme: Theme


def _fail(message: str, path: str) -> Never:
    """Lempar error verifikasi output."""
    raise DeckError(DECK_OUTPUT, message, path=path)


def _mapping(value: object, path: str) -> Mapping[str, object]:
    """Validasi mapping spec internal."""
    if not isinstance(value, Mapping):
        _fail(f"{path} wajib berupa mapping", "output")
    return value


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


def _slot_sample_texts(slot: SlotSpec) -> tuple[str, ...]:
    """Teks contoh satu slot sesuai kind-nya di loader spec."""
    texts = [slot.sample]
    if slot.kind == "metric" and slot.sample_label is not None:
        texts.append(slot.sample_label)
    if slot.kind == "matrix" and slot.sample_text is not None:
        texts.append(slot.sample_text)
    if slot.kind == "card":
        texts.extend(
            sample
            for sample in (
                slot.sample_kicker,
                slot.sample_body,
                slot.sample_metric,
                slot.sample_metric_label,
                slot.sample_source,
            )
            if sample is not None
        )
    return tuple(texts)


@lru_cache(maxsize=1)
def _layout_sample_parts() -> dict[str, tuple[str, ...]]:
    """Petakan layout ke seluruh teks contoh area dari spec loader."""
    spec = default_spec()
    result: dict[str, tuple[str, ...]] = {}
    for layout in spec.layouts:
        parts: list[str] = []
        for area in layout.areas:
            slot = spec.slots[area.name]
            for part in _sample_parts(_slot_sample_texts(slot)):
                if part not in parts:
                    parts.append(part)
        result[layout.layout_id] = tuple(parts)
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
    """Teks yang memang berasal dari blok dan kartu present, bukan template."""
    texts: set[str] = set()
    for block in slide_ir.blocks:
        texts.update(_payload_texts(block.payload))
    for card in slide_ir.cards:
        texts.update(
            _payload_texts(
                {
                    "kicker": card.kicker,
                    "title": card.title,
                    "body": card.body,
                    "metric": card.metric,
                    "metric_label": card.metric_label,
                    "source": card.source,
                }
            )
        )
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


def _table_font_violations(
    shape: Any,
    block: Any,
    theme: Theme,
    prefix: str,
) -> list[str]:
    """Periksa ukuran font sel terhadap varian tabel yang diminta."""
    size_value = block.payload.get("size", "m")
    if not isinstance(size_value, str):
        return [f"{prefix} tabel {block.slot!r} size wajib berupa teks"]
    variant = theme.table.variants.get(size_value)
    if variant is None:
        return [f"{prefix} tabel {block.slot!r} size {size_value!r} tidak dikenal"]
    expected = round(variant.size_pt, 2)
    violations: list[str] = []
    for row_index, row in enumerate(shape.table.rows):
        expected = round(
            theme.table.header_size_pt if row_index == 0 else variant.size_pt,
            2,
        )
        for column_index, cell in enumerate(row.cells):
            if not cell.text.strip():
                continue
            sizes = tuple(
                None if run.font.size is None else round(run.font.size.pt, 2)
                for paragraph in cell.text_frame.paragraphs
                for run in paragraph.runs
            )
            if not sizes or any(size != expected for size in sizes):
                violations.append(
                    f"{prefix} tabel {block.slot!r} sel[{row_index}][{column_index}] "
                    f"ukuran font {sizes!r} tidak sama dengan token {expected:.2f} pt"
                )
    return violations


def _table_violations(
    slide: Any,
    slide_ir: SlideIR,
    prefix: str,
    theme: Theme | None = None,
) -> list[str]:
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
        if theme is not None:
            violations.extend(_table_font_violations(frame[0], block, theme, prefix))
    return violations


def _normalized_lines(text: str) -> tuple[str, ...]:
    """Pecah teks menjadi baris dengan normalisasi akhir baris."""
    return tuple(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))


@dataclass(frozen=True, slots=True)
class _ParagraphExpectation:
    """Format paragraf komponen yang wajib dihasilkan binder."""

    size_pt: float
    family: str
    italic: bool
    spacing_pt: float


def _paragraph_spacing_pt(paragraph: Any) -> float | None:
    """Baca jarak baris spcPts satu paragraf dalam point."""
    properties = paragraph._p.pPr
    if properties is None:
        return None
    spacing = properties.find(qn("a:lnSpc"))
    if spacing is None:
        return None
    points = spacing.find(qn("a:spcPts"))
    if points is None:
        return None
    value = points.get("val")
    if value is None:
        return None
    try:
        return int(value) / 100
    except ValueError:
        return None


def _paragraph_format_violations(
    paragraph: Any,
    expected: _ParagraphExpectation,
    prefix: str,
    label: str,
) -> list[str]:
    """Bandingkan ukuran, family, italic, dan jarak baris satu paragraf."""
    if not paragraph.text:
        return []
    runs = tuple(paragraph.runs)
    sizes = tuple(None if run.font.size is None else round(run.font.size.pt, 2) for run in runs)
    expected_size = round(expected.size_pt, 2)
    violations: list[str] = []
    if not sizes or any(size != expected_size for size in sizes):
        violations.append(
            f"{prefix} {label} ukuran font {sizes!r} tidak sama dengan token {expected_size:.2f} pt"
        )
    names = tuple(run.font.name for run in runs)
    if any(name != expected.family for name in names):
        violations.append(
            f"{prefix} {label} family font {names!r} tidak sama dengan token {expected.family!r}"
        )
    italics = tuple(run.font.italic for run in runs)
    if any(italic != expected.italic for italic in italics):
        violations.append(
            f"{prefix} {label} italic {italics!r} tidak sama dengan token {expected.italic!r}"
        )
    spacing = _paragraph_spacing_pt(paragraph)
    expected_spacing = round(expected.spacing_pt, 2)
    if spacing is None or round(spacing, 2) != expected_spacing:
        violations.append(
            f"{prefix} {label} line spacing {spacing!r} tidak sama dengan token "
            f"{expected_spacing:.2f} pt"
        )
    return violations


def _component_text_violations(
    actual: tuple[str, ...],
    expected: tuple[str, ...],
    prefix: str,
    label: str,
) -> list[str]:
    """Laporkan teks komponen yang tidak sama dengan baris IR."""
    if actual == expected:
        return []
    return [f"{prefix} {label} {actual!r} tidak sama dengan IR {expected!r}"]


def _quote_expectations(
    block: Any,
    actual: tuple[str, ...],
    theme: Theme,
    prefix: str,
) -> tuple[list[_ParagraphExpectation], list[str]]:
    """Bangun format per paragraf dan pelanggaran source kutipan."""
    body = _normalized_lines(str(block.payload.get("text", "")))
    violations = _component_text_violations(
        actual[: len(body)],
        body,
        prefix,
        f"quote {block.slot!r}",
    )
    family = theme.typography.family
    line_height = theme.typography.line_height
    body_format = _ParagraphExpectation(
        size_pt=theme.quote.size_pt,
        family=family,
        italic=theme.quote.italic,
        spacing_pt=theme.quote.size_pt * line_height,
    )
    expectations = [body_format] * min(len(actual), len(body))
    if "source" not in block.payload:
        if len(actual) != len(body):
            violations.append(
                f"{prefix} quote {block.slot!r} memuat paragraf tambahan {actual[len(body) :]!r}"
            )
        return expectations, violations
    source = block.payload["source"]
    if not isinstance(source, str):
        violations.append(f"{prefix} quote {block.slot!r} source wajib berupa teks")
        return expectations, violations
    expected_source = _normalized_lines(source)
    actual_source = actual[len(body) :]
    violations.extend(
        _component_text_violations(
            actual_source,
            expected_source,
            prefix,
            f"quote {block.slot!r} source",
        )
    )
    source_format = _ParagraphExpectation(
        size_pt=theme.typography.caption_pt,
        family=family,
        italic=False,
        spacing_pt=theme.typography.caption_pt * line_height,
    )
    expectations.extend([source_format] * len(actual_source))
    return expectations, violations


def _component_violations(
    slide: Any,
    slide_ir: SlideIR,
    theme: Theme,
    prefix: str,
) -> list[str]:
    """Periksa teks, source, dan format blok code serta quote."""
    violations: list[str] = []
    for block in slide_ir.blocks:
        if block.kind not in {"code", "quote"}:
            continue
        shape = next((item for item in slide.shapes if item.name == block.slot), None)
        if shape is None or not shape.has_text_frame:
            violations.append(
                f"{prefix} {block.kind} {block.slot!r} tidak ditemukan sebagai shape teks"
            )
            continue
        text = block.payload.get("text")
        if not isinstance(text, str):
            violations.append(f"{prefix} {block.kind} {block.slot!r} tidak memiliki teks")
            continue
        paragraphs = tuple(shape.text_frame.paragraphs)
        actual = tuple(paragraph.text for paragraph in paragraphs)
        expectations: list[_ParagraphExpectation]
        if block.kind == "code":
            expected = _normalized_lines(text)
            violations.extend(
                _component_text_violations(actual, expected, prefix, f"code {block.slot!r}")
            )
            expectations = [
                _ParagraphExpectation(
                    size_pt=theme.code.size_pt,
                    family=theme.code.family,
                    italic=False,
                    spacing_pt=theme.code.size_pt * theme.code.line_height,
                )
            ] * len(actual)
            if shape.text_frame.word_wrap is not False:
                violations.append(f"{prefix} code {block.slot!r} word wrap wajib nonaktif")
        else:
            expectations, quote_violations = _quote_expectations(block, actual, theme, prefix)
            violations.extend(quote_violations)
            if shape.text_frame.word_wrap is not True:
                violations.append(f"{prefix} quote {block.slot!r} word wrap wajib aktif")
        for index, (paragraph, expectation) in enumerate(
            zip(paragraphs, expectations, strict=False)
        ):
            violations.extend(
                _paragraph_format_violations(
                    paragraph,
                    expectation,
                    prefix,
                    f"{block.kind} {block.slot!r} paragraf[{index}]",
                )
            )
    return violations


_CARD_FIELDS: tuple[str, ...] = (
    "kicker",
    "title",
    "body",
    "metric",
    "metric_label",
    "source",
)
_CARD_COUNT = 3


def _card_field_violations(
    shapes: Mapping[str, Any],
    card: Any,
    index: int,
    prefix: str,
) -> list[str]:
    """Bandingkan setiap shape teks kartu dengan payload CardIR."""
    violations: list[str] = []
    for field in _CARD_FIELDS:
        name = f"card{index}_{field}"
        shape = shapes.get(name)
        value = getattr(card, field)
        if value is None:
            if shape is not None:
                violations.append(f"{prefix} kartu[{index - 1}] {field} ada tanpa payload")
            continue
        if shape is None or not shape.has_text_frame:
            violations.append(f"{prefix} kartu[{index - 1}] kehilangan teks {field}")
            continue
        if shape.text_frame.text != value:
            violations.append(
                f"{prefix} kartu[{index - 1}] {name} {shape.text_frame.text!r} "
                f"tidak sama dengan payload {value!r}"
            )
    return violations


def _card_shape_names(shapes: Mapping[str, Any], suffix: str) -> list[str]:
    """Nama shape kartu berakhiran tertentu, diurutkan."""
    return sorted(
        name for name in shapes if name.startswith("card") and name.endswith(f"_{suffix}")
    )


def _card_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa tiga surface, tiga judul, dan teks kartu cards-3."""
    if slide_ir.layout != "cards-3":
        if slide_ir.cards:
            return [f"{prefix} memuat kartu pada layout {slide_ir.layout!r}"]
        return []
    violations: list[str] = []
    if len(slide_ir.cards) != _CARD_COUNT:
        violations.append(f"{prefix} memuat {len(slide_ir.cards)} kartu, wajib {_CARD_COUNT}")
    shapes = {shape.name: shape for shape in slide.shapes}
    surfaces = sorted(name for name in shapes if name.startswith("surface_card"))
    expected_surfaces = [f"surface_card{index}" for index in range(1, _CARD_COUNT + 1)]
    if surfaces != expected_surfaces:
        violations.append(
            f"{prefix} surface kartu {surfaces!r} tidak sama dengan {expected_surfaces!r}"
        )
    titles = _card_shape_names(shapes, "title")
    expected_titles = [f"card{index}_title" for index in range(1, _CARD_COUNT + 1)]
    if titles != expected_titles:
        violations.append(f"{prefix} judul kartu {titles!r} tidak sama dengan {expected_titles!r}")
    for index, card in enumerate(slide_ir.cards, start=1):
        violations.extend(_card_field_violations(shapes, card, index, prefix))
    return violations


def _picture_violations(slide: Any, slide_ir: SlideIR, prefix: str) -> list[str]:
    """Periksa picture gambar dan kesamaan descr dengan alt IR."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind == "image"]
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
    """Periksa title/axis native mati dan isi plot chart."""
    violations: list[str] = []
    if chart.has_title:
        title = chart.chart_title.text_frame.text if chart.has_title else ""
        violations.append(
            f"{prefix} chart {block.slot!r} title native wajib mati; ditemukan {title!r}"
        )
    if chart.has_legend:
        violations.append(f"{prefix} chart {block.slot!r} legend native wajib mati")
    if chart_ir.kind != "donut":
        for label, axis in (
            ("value", getattr(chart, "value_axis", None)),
            ("category", getattr(chart, "category_axis", None)),
        ):
            if axis is not None and axis.has_title:
                violations.append(f"{prefix} chart {block.slot!r} axis title {label} wajib mati")
    plots = chart.plots
    if not plots:
        violations.append(f"{prefix} chart {block.slot!r} tidak memiliki plot")
    else:
        violations.extend(_chart_plot_violations(plots[0], block, chart_ir, prefix))
    return violations


def _unit_text_violations(shape: Any, block: Any, prefix: str) -> list[str]:
    """Periksa teks unit sama dengan payload."""
    chart_ir = block.chart
    if not shape.has_text_frame or shape.text_frame.text != chart_ir.unit:
        actual = shape.text_frame.text if shape.has_text_frame else ""
        return [
            f"{prefix} chart {block.slot!r} unit {actual!r} tidak sama dengan IR {chart_ir.unit!r}"
        ]
    return []


def _unit_style_violations(shape: Any, block: Any, theme: Theme, prefix: str) -> list[str]:
    """Periksa run unit memakai caption 10 pt dan warna muted."""
    if not shape.has_text_frame:
        return []
    paragraphs = shape.text_frame.paragraphs
    runs = paragraphs[0].runs if paragraphs else ()
    run = runs[0] if runs else None
    if run is None:
        return [f"{prefix} chart {block.slot!r} unit tidak memiliki run teks"]
    violations: list[str] = []
    size = run.font.size
    expected_pt = theme.typography.caption_pt
    if size is None or abs(size.pt - expected_pt) > 0.01:
        actual_pt = None if size is None else size.pt
        violations.append(
            f"{prefix} chart {block.slot!r} unit memakai {actual_pt} pt, wajib {expected_pt} pt"
        )
    try:
        actual_color = str(run.font.color.rgb).upper()
    except AttributeError, TypeError:
        actual_color = ""
    expected_color = theme.colors.muted.lstrip("#").upper()
    if actual_color != expected_color:
        violations.append(
            f"{prefix} chart {block.slot!r} unit berwarna {actual_color}, "
            f"wajib muted {expected_color}"
        )
    return violations


def _unit_rect_violations(
    slide: Any,
    shape: Any,
    chart_shape: Any,
    block: Any,
    prefix: str,
) -> list[str]:
    """Periksa unit berada di bawah plot dan tidak menimpa note."""
    violations: list[str] = []
    if shape.top < chart_shape.top + chart_shape.height:
        violations.append(f"{prefix} chart {block.slot!r} unit menimpa plot")
    note = next((item for item in slide.shapes if item.name in {"note", "ph_note"}), None)
    if note is not None and shape.top + shape.height > note.top:
        violations.append(f"{prefix} chart {block.slot!r} unit menimpa note")
    return violations


def _unit_violations(
    slide: Any,
    chart_shape: Any,
    block: Any,
    theme: Theme,
    prefix: str,
) -> list[str]:
    """Periksa teks, gaya, dan posisi unit terpisah di bawah plot chart."""
    chart_ir = block.chart
    if chart_ir is None:
        return [f"{prefix} chart {block.slot!r} tidak memiliki data IR"]
    shape = next(
        (item for item in slide.shapes if item.name in {"unit", "ph_unit"}),
        None,
    )
    if chart_ir.unit is None:
        if shape is not None:
            return [f"{prefix} chart {block.slot!r} tidak memakai unit tetapi shape unit ada"]
        return []
    if shape is None:
        return [f"{prefix} chart {block.slot!r} kehilangan teks unit"]
    violations = _unit_text_violations(shape, block, prefix)
    violations.extend(_unit_style_violations(shape, block, theme, prefix))
    violations.extend(_unit_rect_violations(slide, shape, chart_shape, block, prefix))
    return violations


def _chart_legend_violations(
    slide: Any,
    slide_ir: SlideIR,
    block: Any,
    chart_ir: Any,
    prefix: str,
) -> list[str]:
    """Periksa legend teks pada layout yang menyediakan area legend."""
    violations: list[str] = []
    legend = next(
        (item for item in slide.shapes if item.name in {"legend", "ph_legend"}),
        None,
    )
    if slide_ir.layout != "chart":
        if legend is not None:
            violations.append(
                f"{prefix} chart {block.slot!r} berada di layout tanpa area legend "
                "tetapi shape legend ada"
            )
        return violations
    expected_text = "\n".join(chart_ir.legend_items)
    if legend is None:
        return [
            *violations,
            f"{prefix} chart {block.slot!r} kehilangan legend",
        ]
    if not legend.has_text_frame or legend.text_frame.text != expected_text:
        actual_text = legend.text_frame.text if legend.has_text_frame else ""
        violations.append(
            f"{prefix} chart {block.slot!r} legend {actual_text!r} "
            f"tidak sama dengan IR {expected_text!r}"
        )
    return violations


def _chart_shape_violations(
    slide: Any,
    context: _ChartContext,
    shape: Any,
    block: Any,
    prefix: str,
) -> list[str]:
    """Periksa satu chart native beserta unit dan legend pada slide."""
    chart_ir = block.chart
    if chart_ir is None:
        return [f"{prefix} chart {block.slot!r} tidak memiliki data IR"]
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
    violations.extend(_unit_violations(slide, shape, block, context.theme, prefix))
    violations.extend(_chart_legend_violations(slide, context.slide_ir, block, chart_ir, prefix))
    return violations


def _chart_violations(
    slide: Any,
    slide_ir: SlideIR,
    theme: Theme,
    prefix: str,
) -> list[str]:
    """Periksa chart native, data, alt, unit, dan legend terhadap IR."""
    violations: list[str] = []
    blocks = [block for block in slide_ir.blocks if block.kind == "chart"]
    chart_shapes = [shape for shape in slide.shapes if shape.has_chart]
    if len(chart_shapes) != len(blocks):
        violations.append(f"{prefix} memuat {len(chart_shapes)} chart native, wajib {len(blocks)}")
    context = _ChartContext(slide_ir=slide_ir, theme=theme)
    for block in blocks:
        chart_ir = block.chart
        if chart_ir is None:
            violations.append(f"{prefix} chart {block.slot!r} tidak memiliki data IR")
            continue
        shape = next((item for item in chart_shapes if item.name == block.slot), None)
        if shape is None:
            violations.append(f"{prefix} chart {block.slot!r} tidak ditemukan sebagai chart native")
            continue
        violations.extend(_chart_shape_violations(slide, context, shape, block, prefix))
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


def _slide_violations(
    slide: Any,
    slide_ir: SlideIR,
    index: int,
    theme: Theme,
) -> list[str]:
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
    violations.extend(_card_violations(slide, slide_ir, prefix))
    violations.extend(_table_violations(slide, slide_ir, prefix, theme))
    violations.extend(_picture_violations(slide, slide_ir, prefix))
    violations.extend(_chart_violations(slide, slide_ir, theme, prefix))
    violations.extend(_component_violations(slide, slide_ir, theme, prefix))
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
    theme = resolve_theme(deck.theme_name)
    for index, (slide, slide_ir) in enumerate(zip(presentation.slides, deck.slides, strict=False)):
        violations.extend(_slide_violations(slide, slide_ir, index, theme))
    violations.extend(_chart_part_violations(path, deck))
    violations.extend(verify_math(path, deck))
    if violations:
        raise DeckError(DECK_OUTPUT, "; ".join(violations), path=str(path))


__all__ = ["verify_output"]
