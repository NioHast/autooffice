"""Binder PPTX v2 yang mempertahankan format template dan geometri placeholder."""

import copy
import io
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from math import ceil
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from aspose.slides_foss import (
    BulletType,
    FillType,
    FontData,
    Images,
    LineStyle,
    NullableBool,
    Portion,
    Presentation,
    ShapeType,
    TableStylePreset,
    TextAlignment,
    TextAnchorType,
)
from aspose.slides_foss.charts import Chart, ChartType
from aspose.slides_foss.drawing import Color
from aspose.slides_foss.export import SaveFormat
from lxml import etree
from PIL import ImageFont
from pptx import Presentation as PptxPresentation

from autooffice.design.fonts import font_path
from autooffice.design.theme import Theme, resolve_theme
from autooffice.media.validate import ImageAssetError, image_dimensions

from ..errors import DECK_FIT, DECK_INPUT, DECK_TEMPLATE, DECK_UNSUPPORTED, DeckError
from ..model.ir import CardIR, ChartIR, TableIR
from ..template.contract import LAYOUT_NAMES
from ..template.spec import (
    LIST_ROWS,
    TOC_GROUP_ROWS,
    list_row_names,
    toc_group_row_names,
)
from . import capacity

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
EMU_PER_POINT = 12700
FONT_MEASURE_SIZE = 128
FIT_EPSILON_PT = 0.01


def _a(tag: str) -> str:
    """Tag DrawingML dengan namespace utama."""
    return f"{{{A_NS}}}{tag}"


@dataclass(frozen=True, slots=True)
class TableFit:
    """Hasil pengukuran tinggi tabel terhadap rect placeholder."""

    required_height_pt: float
    available_height_pt: float


@dataclass(frozen=True, slots=True)
class _Rect:
    """Rect shape dalam point."""

    left: float
    top: float
    width: float
    height: float


@dataclass(frozen=True, slots=True)
class _CellRole:
    """Peran satu sel tabel terhadap style header, emphasis, dan striping."""

    header: bool = False
    emphasis: bool = False
    striped: bool = False
    first_column: bool = False


@dataclass(frozen=True, slots=True)
class _NumberedRows:
    """Kontrak satu area baris bernomor untuk binder."""

    area_name: str
    limit: int
    row_names: tuple[tuple[str, str, str], ...]
    size_pt: float
    divider_emu: int
    start_number: int


@runtime_checkable
class TemplateBinder(Protocol):
    """Antarmuka minimal binder template PPTX."""

    def open(self, template: Path) -> None:
        """Buka template dan siapkan koleksi layout."""
        ...

    def clone_layout(self, layout: str) -> None:
        """Clone slide perwakilan satu layout sebagai slide aktif."""
        ...

    def fill_text(self, shape_name: str, text: str) -> None:
        """Isi teks satu shape tanpa mengubah format run."""
        ...

    def fill_bullets(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi paragraf berbutir dari prototipe paragraf pertama."""
        ...

    def fill_metric(self, shape_name: str, value: str, label: str) -> None:
        """Isi pasangan placeholder nilai dan label metric."""
        ...

    def fill_card(self, shape_name: str, card: CardIR, index: int) -> None:
        """Isi satu kartu dan sembunyikan shape opsional yang kosong."""
        ...

    def fill_toc_group(
        self,
        shape_name: str,
        items: Sequence[str],
        start_number: int,
    ) -> None:
        """Isi satu grup TOC bernomor dan rapikan baris yang tidak dipakai."""
        ...

    def fill_list_items(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi baris layout list bernomor dan hapus baris yang tidak dipakai."""
        ...

    def fill_cover_author(self, shape_name: str, author: str, role: str | None) -> None:
        """Isi blok penulis cover dengan nama dan peran multi-baris."""
        ...

    def fill_slide_number(self, number: int) -> None:
        """Isi nomor slide pada shape dekorasi."""
        ...

    def fill_code(self, shape_name: str, text: str) -> None:
        """Isi blok kode pada shape yang ada tanpa membuat shape baru."""
        ...

    def fill_quote(self, shape_name: str, text: str, source: str | None = None) -> None:
        """Isi kutipan dan sumbernya pada shape yang ada."""
        ...

    def replace_table(self, shape_name: str, table: TableIR) -> TableFit:
        """Ganti placeholder dengan tabel native pada rect yang sama."""
        ...

    def replace_chart(self, shape_name: str, chart: ChartIR) -> None:
        """Ganti placeholder dengan chart native pada rect yang sama."""
        ...

    def fill_legend(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi placeholder legend dengan item teks persis."""
        ...

    def replace_image(self, shape_name: str, path: Path, alt: str) -> None:
        """Ganti placeholder gambar dengan picture ber-alt."""
        ...

    def save(self, path: Path) -> None:
        """Simpan presentasi sebagai PPTX."""
        ...


@dataclass(frozen=True, slots=True)
class _TableStyle:
    """Gaya tabel yang diresolusi dari token theme."""

    family: str
    header_pt: float
    body_pt: float
    header_bold: bool
    body_bold: bool
    first_column_bold: bool
    header_fill: str
    header_color: str
    body_fill: str
    body_alt_fill: str
    body_color: str
    emphasis_fill: str
    emphasis_color: str
    border_color: str
    border_emu: int
    padding_left_pt: float
    padding_right_pt: float
    padding_top_pt: float
    padding_bottom_pt: float
    header_row_height_pt: float
    body_row_height_pt: float
    line_height: float


def _color(value: str) -> Color:
    """Ubah warna heksadesimal menjadi Color Aspose."""
    digits = value.lstrip("#")
    return Color(255, int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _geometry(shape: Any) -> _Rect:
    """Baca rect shape dalam point."""
    return _Rect(
        left=float(shape.x),
        top=float(shape.y),
        width=float(shape.width),
        height=float(shape.height),
    )


def _set_shape_rect(shape: Any, rect: _Rect) -> None:
    """Terapkan rect point ke shape Aspose."""
    shape.x = rect.left
    shape.y = rect.top
    shape.width = rect.width
    shape.height = rect.height


def _image_bytes(path: Path) -> tuple[bytes, int, int]:
    """Baca gambar PNG/JPEG yang valid dan kembalikan byte serta dimensinya."""
    try:
        width, height = image_dimensions(path)
    except ImageAssetError as error:
        raise DeckError(
            DECK_INPUT,
            f"gambar tidak valid: {error.reason}",
            path=str(path),
        ) from error
    try:
        data = path.read_bytes()
    except OSError as error:
        raise DeckError(
            DECK_INPUT,
            f"gambar tidak dapat dibaca: {error}",
            path=str(path),
        ) from error
    return data, width, height


def _contain_rect(
    rect: _Rect,
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    """Skala gambar agar muat penuh di rect tanpa crop dan tanpa stretch."""
    width = rect.width
    height = rect.height
    if image_width / image_height >= width / height:
        picture_width = width
        picture_height = width * image_height / image_width
    else:
        picture_height = height
        picture_width = height * image_width / image_height
    return (
        rect.left + (width - picture_width) / 2,
        rect.top,
        picture_width,
        picture_height,
    )


def _chart_type(chart: ChartIR) -> ChartType:
    """Pilih tipe chart Aspose dari kind dan orientation IR."""
    if chart.kind == "line":
        return ChartType.LINE_WITH_MARKERS
    if chart.kind == "donut":
        return ChartType.DOUGHNUT
    if chart.orientation == "horizontal":
        return ChartType.CLUSTERED_BAR
    return ChartType.CLUSTERED_COLUMN


def _data_point_adder(series: Any, kind: str) -> Any:
    """Pilih metode penambahan data point sesuai tipe chart."""
    if kind == "line":
        return series.data_points.add_data_point_for_line_series
    if kind == "donut":
        return series.data_points.add_data_point_for_doughnut_series
    return series.data_points.add_data_point_for_bar_series


def _hide_chart_legends(path: Path, hidden: set[tuple[int, str]]) -> None:
    """Tegakkan legend chart yang disembunyikan setelah seluruh part ditulis."""
    presentation = Presentation(str(path))
    try:
        for index, slide in enumerate(presentation.slides):
            names = {name for slide_index, name in hidden if slide_index == index}
            if not names:
                continue
            for shape in slide.shapes:
                if isinstance(shape, Chart) and shape.name in names:
                    shape.chart.has_legend = False
        presentation.save(str(path), SaveFormat.PPTX)
    finally:
        presentation.dispose()


def _write_speaker_notes(path: Path, notes: dict[int, str]) -> None:
    """Tulis speaker notes per slide setelah seluruh part PPTX disimpan."""
    presentation = PptxPresentation(str(path))
    for index, text in sorted(notes.items()):
        slide = presentation.slides[index]
        slide.notes_slide.notes_text_frame.text = text
    presentation.save(str(path))


def _text_frame(shape: Any, shape_name: str) -> Any:
    """Ambil text frame shape atau lempar error template."""
    text_frame = getattr(shape, "text_frame", None)
    if text_frame is None:
        raise DeckError(
            DECK_TEMPLATE,
            f"shape {shape_name!r} tidak memiliki text frame",
            path=shape_name,
        )
    return text_frame


def _txbody(text_frame: Any, shape_name: str) -> etree._Element:
    """Ambil elemen txBody dari text frame Aspose."""
    element = getattr(text_frame, "_txbody_element", None)
    if element is None:
        raise DeckError(
            DECK_TEMPLATE,
            f"shape {shape_name!r} tidak memiliki txBody",
            path=shape_name,
        )
    return element


def _vertical_text_inset_pt(text_frame: Any, shape_name: str) -> float:
    """Jumlah inset atas dan bawah ``a:bodyPr`` dalam point."""
    body = _txbody(text_frame, shape_name)
    body_properties = body.find(_a("bodyPr"))
    if body_properties is None:
        return 0.0
    inset = 0
    for attribute in ("tIns", "bIns"):
        raw = body_properties.get(attribute)
        if raw is None:
            continue
        try:
            inset += int(raw)
        except ValueError:
            continue
    return inset / EMU_PER_POINT


def _text_area_height_pt(shape: Any, text_frame: Any, shape_name: str) -> float:
    """Tinggi teks efektif setelah inset bodyPr, bukan tinggi shape mentah."""
    return max(0.0, _geometry(shape).height - _vertical_text_inset_pt(text_frame, shape_name))


def _paragraph_element(paragraph: Any, shape_name: str) -> etree._Element:
    """Ambil elemen a:p dari paragraph Aspose."""
    element = getattr(paragraph, "_p_element", None)
    if element is None:
        raise DeckError(
            DECK_TEMPLATE,
            f"shape {shape_name!r} memiliki paragraf tanpa elemen a:p",
            path=shape_name,
        )
    return element


def _run_properties(paragraph: etree._Element) -> etree._Element | None:
    """Salin rPr prototipe, atau turunkan dari endParaRPr."""
    first_run = paragraph.find(_a("r"))
    if first_run is not None:
        properties = first_run.find(_a("rPr"))
        if properties is not None:
            return copy.deepcopy(properties)
    end_properties = paragraph.find(_a("endParaRPr"))
    if end_properties is None:
        return None
    cloned = copy.deepcopy(end_properties)
    cloned.tag = _a("rPr")
    return cloned


def _set_element_text(paragraph: etree._Element, text: str) -> None:
    """Ganti isi a:t tanpa mengubah pPr atau rPr prototipe."""
    runs = paragraph.findall(_a("r"))
    if runs:
        first_run = runs[0]
        for extra in runs[1:]:
            paragraph.remove(extra)
    else:
        first_run = etree.Element(_a("r"))
        properties = _run_properties(paragraph)
        if properties is not None:
            first_run.append(properties)
        end_properties = paragraph.find(_a("endParaRPr"))
        if end_properties is not None:
            end_properties.addprevious(first_run)
        else:
            paragraph.append(first_run)

    text_element = first_run.find(_a("t"))
    if text_element is None:
        text_element = etree.SubElement(first_run, _a("t"))
    text_element.text = text
    if text != text.strip():
        text_element.set(f"{{{XML_NS}}}space", "preserve")


def _new_paragraph(prototype: etree._Element) -> etree._Element:
    """Clone prototipe paragraf dengan satu run kosong siap diisi."""
    paragraph = copy.deepcopy(prototype)
    _set_element_text(paragraph, "")
    return paragraph


def _lines(text: str) -> tuple[str, ...]:
    """Pisahkan teks menjadi paragraf tanpa mengubah baris kosong."""
    return tuple(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))


def _slot_path(shape_name: str, slide_index: int) -> str:
    """Path error yang menyebut slide dan slot komponen."""
    return f"slides[{slide_index}].{shape_name.removeprefix('ph_')}"


def _numbered_row_cleanup(shape_name: str) -> tuple[str | None, str | None]:
    """Nama divider dan surface yang ikut hilang saat placeholder baris dihapus."""
    for row in range(1, LIST_ROWS + 1):
        number, text, divider = list_row_names(row)
        if shape_name in {number, text}:
            return divider, None
    if not shape_name.startswith("ph_"):
        return None, None
    base = shape_name.removeprefix("ph_")
    for row in range(1, TOC_GROUP_ROWS + 1):
        for marker in ("_num", "_text"):
            suffix = f"{marker}{row}"
            if base.endswith(suffix):
                area_name = base[: -len(suffix)]
                return f"decor_{area_name}_div{row}", f"surface_{area_name}"
    return None, None


def _fit_error(
    shape_name: str,
    slide_index: int,
    required_pt: float,
    available_pt: float,
    detail: str,
) -> DeckError:
    """Bangun DECK-FIT yang menyebut slide, slot, dan angka kapasitas."""
    return DeckError(
        DECK_FIT,
        f"{detail}: butuh {required_pt:.1f} pt, tersedia {available_pt:.1f} pt",
        path=_slot_path(shape_name, slide_index),
    )


def _set_line_spacing(paragraph: Any, points: float) -> None:
    """Patok jarak baris paragraf pada nilai point dari token."""
    element = getattr(paragraph, "_p_element", None)
    if element is None:
        return
    properties = element.find(_a("pPr"))
    if properties is None:
        properties = etree.Element(_a("pPr"))
        element.insert(0, properties)
    for existing in properties.findall(_a("lnSpc")):
        properties.remove(existing)
    spacing = etree.Element(_a("lnSpc"))
    points_element = etree.SubElement(spacing, _a("spcPts"))
    points_element.set("val", str(round(points * 100)))
    properties.insert(0, spacing)


def _set_line_spacing_ratio(paragraph: Any, ratio: float) -> None:
    """Patok jarak baris paragraf pada rasio persen dari token."""
    element = getattr(paragraph, "_p_element", None)
    if element is None:
        return
    properties = element.find(_a("pPr"))
    if properties is None:
        properties = etree.Element(_a("pPr"))
        element.insert(0, properties)
    for existing in properties.findall(_a("lnSpc")):
        properties.remove(existing)
    spacing = etree.Element(_a("lnSpc"))
    percent = etree.SubElement(spacing, _a("spcPct"))
    percent.set("val", str(round(ratio * 100000)))
    properties.insert(0, spacing)


def _format_paragraphs(
    paragraphs: Sequence[Any],
    *,
    family: str,
    size_pt: float,
    line_height: float,
    italic: bool,
) -> None:
    """Terapkan font komponen, rata kiri, dan tanpa bullet pada paragraf."""
    for paragraph in paragraphs:
        paragraph.paragraph_format.alignment = TextAlignment.LEFT
        paragraph.paragraph_format.bullet.type = BulletType.NONE
        paragraph.paragraph_format.margin_left = 0.0
        paragraph.paragraph_format.margin_right = 0.0
        paragraph.paragraph_format.indent = 0.0
        paragraph.paragraph_format.space_before = 0.0
        paragraph.paragraph_format.space_after = 0.0
        _set_line_spacing(paragraph, size_pt * line_height)
        for portion in paragraph.portions:
            properties = portion.portion_format
            properties.font_height = size_pt
            properties.latin_font = FontData(family)
            properties.font_italic = NullableBool.TRUE if italic else NullableBool.FALSE
            properties.font_bold = NullableBool.FALSE


@lru_cache(maxsize=4)
def _measure_font(bold: bool) -> ImageFont.FreeTypeFont:
    """Muat font Liberation Sans untuk pengukuran tabel."""
    file_name = "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"
    return ImageFont.truetype(str(font_path(file_name)), FONT_MEASURE_SIZE)


def _text_width_pt(text: str, size_pt: float, *, bold: bool) -> float:
    """Ukur lebar teks dalam point memakai metrik Liberation Sans."""
    if not text:
        return 0.0
    return _measure_font(bold).getlength(text) * size_pt / FONT_MEASURE_SIZE


def _table_style(theme: Theme, size: str | None, path: str) -> _TableStyle:
    """Resolusi gaya tabel dari token theme dan varian ukuran."""
    resolved = "m" if size is None else size
    variant = theme.table.variants.get(resolved)
    if variant is None:
        choices = ", ".join(theme.table.variants)
        raise DeckError(
            DECK_UNSUPPORTED,
            f"ukuran tabel {resolved!r} tidak dikenal; pilihan: {choices}",
            path=f"{path}.size",
        )
    return _TableStyle(
        family=theme.typography.family,
        header_pt=theme.table.header_size_pt,
        body_pt=variant.size_pt,
        header_bold=theme.table.header_bold,
        body_bold=theme.typography.weights[0] >= 600,
        first_column_bold=theme.table.first_column_bold,
        header_fill=theme.table.header_fill,
        header_color=theme.colors.accent,
        body_fill=theme.table.body_fill,
        body_alt_fill=theme.table.body_alt_fill,
        body_color=theme.table.body_color,
        emphasis_fill=theme.colors.accent_soft,
        emphasis_color=theme.colors.ink,
        border_color=theme.colors.accent,
        border_emu=theme.table.border_emu,
        padding_left_pt=theme.table.padding_left_emu / EMU_PER_POINT,
        padding_right_pt=theme.table.padding_right_emu / EMU_PER_POINT,
        padding_top_pt=theme.table.padding_top_emu / EMU_PER_POINT,
        padding_bottom_pt=theme.table.padding_bottom_emu / EMU_PER_POINT,
        header_row_height_pt=theme.table.header_row_height_pt,
        body_row_height_pt=theme.table.body_row_height_pt,
        line_height=theme.typography.line_height,
    )


def _column_widths(
    table: TableIR,
    total_width_pt: float,
    style: _TableStyle,
) -> tuple[float, ...]:
    """Bagi lebar tabel proporsional terhadap lebar alami tiap kolom."""
    count = len(table.columns)
    if count == 0:
        return ()
    total = max(1, round(total_width_pt * EMU_PER_POINT))
    natural: list[int] = []
    for index in range(count):
        widths = [_text_width_pt(table.columns[index], style.header_pt, bold=style.header_bold)]
        for row in table.rows:
            if index < len(row):
                bold = (
                    style.body_bold
                    or (style.first_column_bold and index == 0)
                    or table.emphasis_column == index + 1
                )
                widths.append(_text_width_pt(row[index], style.body_pt, bold=bold))
        padding = style.padding_left_pt + style.padding_right_pt
        natural.append(max(1, round((max(widths, default=0.0) + padding) * 100)))
    weights = sum(natural)
    allocated = [max(1, total * weight // weights) for weight in natural]
    remainder = total - sum(allocated)
    position = 0
    while remainder > 0:
        allocated[position % count] += 1
        position += 1
        remainder -= 1
    return tuple(width / EMU_PER_POINT for width in allocated)


def _row_required_heights(
    table: TableIR,
    column_widths_pt: Sequence[float],
    style: _TableStyle,
) -> tuple[float, ...]:
    """Hitung tinggi minimum setiap baris dari token dan wrap sel."""
    heights = [_row_required_height_pt(table.columns, column_widths_pt, style, header=True)]
    for row in table.rows:
        heights.append(
            _row_required_height_pt(
                row,
                column_widths_pt,
                style,
                header=False,
                emphasis_column=table.emphasis_column,
            )
        )
    return tuple(heights)


def _wrapped_line_count(text: str, width_pt: float, size_pt: float, *, bold: bool) -> int:
    """Hitung jumlah baris hasil wrap teks pada lebar sel.

    Kata yang lebih lebar dari kolom dipecah menjadi beberapa baris visual
    sebanyak ``ceil(lebar kata / lebar kolom)``. Tanpa itu URL panjang tanpa
    spasi dihitung satu baris dan lolos dari pemeriksaan kapasitas tabel.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    line_count = 0
    for raw_line in normalized.split("\n"):
        if not raw_line:
            line_count += 1
            continue
        current = ""
        wrapped = 1
        for word in raw_line.split(" "):
            candidate = word if not current else f"{current} {word}"
            if _text_width_pt(candidate, size_pt, bold=bold) <= width_pt:
                current = candidate
                continue
            if current:
                wrapped += 1
            word_width = _text_width_pt(word, size_pt, bold=bold)
            if word_width > width_pt:
                wrapped += max(1, ceil(word_width / width_pt)) - 1
                current = ""
            else:
                current = word
        line_count += wrapped
    return max(1, line_count)


def _row_required_height_pt(
    values: Sequence[str],
    column_widths_pt: Sequence[float],
    style: _TableStyle,
    *,
    header: bool,
    emphasis_column: int | None = None,
) -> float:
    """Ukur tinggi satu baris; tinggi token menjadi batas bawah."""
    size_pt = style.header_pt if header else style.body_pt
    padding = style.padding_top_pt + style.padding_bottom_pt
    row_height = style.header_row_height_pt if header else style.body_row_height_pt
    for column_index, value in enumerate(values):
        if column_index >= len(column_widths_pt):
            continue
        emphasis = not header and emphasis_column == column_index + 1
        bold = (
            style.header_bold
            if header
            else style.body_bold or (style.first_column_bold and column_index == 0) or emphasis
        )
        available = max(
            1.0,
            column_widths_pt[column_index] - style.padding_left_pt - style.padding_right_pt,
        )
        lines = _wrapped_line_count(value, available, size_pt, bold=bold)
        measured = lines * size_pt * style.line_height + padding
        row_height = max(row_height, measured)
    return row_height


def _style_border(border: Any, color: Color, width_pt: float) -> None:
    """Terapkan garis tipis solid pada satu sisi sel."""
    border.fill_format.fill_type = FillType.SOLID
    border.fill_format.solid_fill_color.color = color
    border.style = LineStyle.SINGLE
    border.width = width_pt


def _clear_border(border: Any) -> None:
    """Hapus garis satu sisi sel."""
    border.fill_format.fill_type = FillType.NO_FILL
    border.width = 0.0


def _fill_cell(
    cell: Any,
    text: str,
    style: _TableStyle,
    role: _CellRole,
) -> None:
    """Isi satu sel native beserta font, warna, dan align dari token."""
    if role.header:
        fill = style.header_fill
    elif role.emphasis:
        fill = style.emphasis_fill
    elif role.striped:
        fill = style.body_alt_fill
    else:
        fill = style.body_fill
    text_color = (
        style.header_color
        if role.header
        else style.emphasis_color
        if role.emphasis
        else style.body_color
    )
    size_pt = style.header_pt if role.header else style.body_pt
    bold = (
        style.header_bold
        if role.header
        else style.body_bold or (style.first_column_bold and role.first_column) or role.emphasis
    )
    border_color = _color(style.border_color)

    cell.cell_format.fill_format.fill_type = FillType.SOLID
    cell.cell_format.fill_format.solid_fill_color.color = _color(fill)
    if role.header:
        _clear_border(cell.cell_format.border_left)
        _clear_border(cell.cell_format.border_top)
        _clear_border(cell.cell_format.border_right)
        _style_border(
            cell.cell_format.border_bottom,
            border_color,
            style.border_emu / EMU_PER_POINT,
        )
    else:
        _clear_border(cell.cell_format.border_left)
        _clear_border(cell.cell_format.border_top)
        _clear_border(cell.cell_format.border_right)
        _clear_border(cell.cell_format.border_bottom)
    cell.margin_left = style.padding_left_pt
    cell.margin_right = style.padding_right_pt
    cell.margin_top = style.padding_top_pt
    cell.margin_bottom = style.padding_bottom_pt
    cell.text_anchor_type = TextAnchorType.CENTER

    paragraph = cell.text_frame.paragraphs[0]
    paragraph.portions.clear()
    paragraph.portions.add(Portion())
    portion = paragraph.portions[0]
    portion.text = text
    properties = portion.portion_format
    properties.font_height = size_pt
    properties.font_bold = NullableBool.TRUE if bold else NullableBool.FALSE
    properties.latin_font = FontData(style.family)
    properties.fill_format.fill_type = FillType.SOLID
    properties.fill_format.solid_fill_color.color = _color(text_color)
    paragraph.paragraph_format.alignment = TextAlignment.LEFT
    paragraph.paragraph_format.space_before = 0.0
    paragraph.paragraph_format.space_after = 0.0


class AsposeBinder:
    """Binder Aspose.Slides FOSS untuk template deck v2."""

    def __init__(self, theme: Theme | str | None = None) -> None:
        if isinstance(theme, str):
            theme = resolve_theme(theme)
        self._theme = theme if theme is not None else resolve_theme("indigo")
        self._presentation: Presentation | None = None
        self._template_slides: list[Any] = []
        self._layout_sources: dict[str, Any] = {}
        self._current: Any = None
        self._slide_index = -1
        self._hidden_legends: set[tuple[int, str]] = set()
        self._notes: dict[int, str] = {}

    def __enter__(self) -> AsposeBinder:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def open(self, template: Path) -> None:
        """Buka template dan petakan slide perwakilan ke nama layout."""
        self.close()
        try:
            presentation = Presentation(str(template))
        except (
            OSError,
            ValueError,
            KeyError,
            RuntimeError,
            zipfile.BadZipFile,
            etree.LxmlError,
        ) as error:
            raise DeckError(
                DECK_TEMPLATE,
                f"template tidak dapat dibuka: {error}",
                path=str(template),
            ) from error
        slides = list(presentation.slides)
        if len(slides) != len(LAYOUT_NAMES):
            presentation.dispose()
            raise DeckError(
                DECK_TEMPLATE,
                f"template memuat {len(slides)} slide, wajib {len(LAYOUT_NAMES)} layout",
                path=str(template),
            )
        self._presentation = presentation
        self._template_slides = slides
        self._layout_sources = dict(zip(LAYOUT_NAMES, slides, strict=True))

    def clone_layout(self, layout: str) -> None:
        """Clone slide layout lalu jadikan slide aktif."""
        presentation = self._require_presentation()
        source = self._layout_sources.get(layout)
        if source is None:
            raise DeckError(DECK_TEMPLATE, f"layout {layout!r} tidak dikenal", path=layout)
        self._current = presentation.slides.add_clone(source)
        self._slide_index += 1

    def fill_text(self, shape_name: str, text: str) -> None:
        """Isi teks lewat portion pertama pada paragraf prototipe."""
        shape = self._shape(shape_name)
        text_frame = _text_frame(shape, shape_name)
        self._replace_paragraphs(text_frame, _lines(text), shape_name)

    def assert_single_line_title(self, shape_name: str, text: str, layout: str) -> None:
        """Pastikan judul muat satu baris memakai metrik dan font shape."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        paragraph = shape.text_frame.paragraphs[0]
        portion = paragraph.portions[0] if paragraph.portions else None
        size_pt = self._theme.typography.title_pt
        bold = True
        if portion is not None:
            size_pt = portion.portion_format.font_height or size_pt
            bold = portion.portion_format.font_bold == NullableBool.TRUE
        lines = _wrapped_line_count(text, rect.width, size_pt, bold=bold)
        if lines > 1:
            raise DeckError(
                DECK_FIT,
                f"judul layout {layout} maksimal satu baris; "
                "persingkat judul atau gunakan layout lain",
                path=f"slides[{self._slide_index}].title",
            )

    def assert_single_line_kicker(self, shape_name: str, text: str, layout: str) -> None:
        """Pastikan kicker muat satu baris agar tidak menabrak judul."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        paragraph = shape.text_frame.paragraphs[0]
        portion = paragraph.portions[0] if paragraph.portions else None
        size_pt = self._theme.typography.kicker_pt
        bold = True
        if portion is not None:
            size_pt = portion.portion_format.font_height or size_pt
            bold = portion.portion_format.font_bold == NullableBool.TRUE
        lines = _wrapped_line_count(text, rect.width, size_pt, bold=bold)
        if lines > 1:
            raise DeckError(
                DECK_FIT,
                f"kicker layout {layout} maksimal satu baris; persingkat kicker",
                path=f"slides[{self._slide_index}].kicker",
            )

    def fill_bullets(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi bullets memakai deepcopy paragraf pertama sebagai prototipe."""
        shape = self._shape(shape_name)
        text_frame = _text_frame(shape, shape_name)
        lines = tuple(
            item.replace("\r\n", " ").replace("\r", " ").replace("\n", " ") for item in items
        )
        self._replace_paragraphs(text_frame, lines or ("",), shape_name)

    def fill_metric(self, shape_name: str, value: str, label: str) -> None:
        """Isi placeholder nilai dan label metric."""
        base = shape_name.removesuffix("_value").removesuffix("_label")
        self.fill_text(f"{base}_value", value)
        self.fill_text(f"{base}_label", label)

    def fill_card(self, shape_name: str, card: CardIR, index: int) -> None:
        """Isi satu kartu; shape opsional dan bullets kosong dihapus."""
        values: dict[str, object] = {
            "kicker": card.kicker,
            "title": card.title,
            "body": card.body,
            "bullets": card.bullets or None,
            "metric": card.metric,
            "metric_label": card.metric_label,
            "source": card.source,
        }
        available = set(self.placeholder_names())
        for role, value in values.items():
            name = f"ph_{shape_name}_{role}"
            if value is None:
                if name in available:
                    self.remove_placeholder(name)
                continue
            if role == "title":
                assert isinstance(value, str)
                self._assert_card_title_fit(name, value, index)
                self.fill_text(name, value)
            elif role == "body":
                assert isinstance(value, str)
                self._assert_card_body_fit(name, value, index)
                self.fill_text(name, value)
            elif role == "bullets":
                assert isinstance(value, tuple)
                items = tuple(str(item) for item in value)
                self._assert_card_bullets_fit(name, items, index)
                self.fill_bullets(name, items)
            else:
                self.fill_text(name, str(value))

    def _assert_card_title_fit(self, shape_name: str, text: str, index: int) -> None:
        """Tolak judul kartu yang membungkus menjadi dua baris."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        size_pt = self._theme.cards.typography.title_pt
        lines = _wrapped_line_count(text, rect.width, size_pt, bold=True)
        required = lines * size_pt * self._theme.typography.title_line_height
        if lines > 1 or required > rect.height + FIT_EPSILON_PT:
            raise DeckError(
                DECK_FIT,
                f"judul kartu {shape_name.removeprefix('ph_')!r} maksimal satu baris "
                f"({lines} baris): butuh {required:.1f} pt, "
                f"tersedia {rect.height:.1f} pt; persingkat judul",
                path=f"slides[{self._slide_index}].cards[{index}].title",
            )

    def _assert_card_body_fit(self, shape_name: str, text: str, index: int) -> None:
        """Tolak body kartu yang melewati tinggi shape setelah wrap."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        size_pt = self._theme.cards.typography.body_pt
        line_height = self._theme.typography.line_height
        lines = _wrapped_line_count(text, rect.width, size_pt, bold=False)
        required = lines * size_pt * line_height
        if required > rect.height + FIT_EPSILON_PT:
            raise DeckError(
                DECK_FIT,
                f"body kartu {shape_name.removeprefix('ph_')!r} meluap setelah wrap "
                f"({lines} baris): butuh {required:.1f} pt, tersedia {rect.height:.1f} pt",
                path=f"slides[{self._slide_index}].cards[{index}].body",
            )

    def _assert_card_bullets_fit(
        self,
        shape_name: str,
        items: Sequence[str],
        index: int,
    ) -> None:
        """Tolak bullets kartu yang melewati tinggi shape setelah wrap."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        size_pt = self._theme.cards.typography.body_pt
        line_height = self._theme.typography.line_height
        indent_pt = self._theme.spacing.card_padding_emu / EMU_PER_POINT
        width = max(1.0, rect.width - indent_pt)
        lines = sum(_wrapped_line_count(item, width, size_pt, bold=False) for item in items)
        required = lines * size_pt * line_height
        if required > rect.height + FIT_EPSILON_PT:
            raise DeckError(
                DECK_FIT,
                f"bullets kartu {shape_name.removeprefix('ph_')!r} meluap setelah wrap "
                f"({lines} baris): butuh {required:.1f} pt, tersedia {rect.height:.1f} pt",
                path=f"slides[{self._slide_index}].cards[{index}].bullets",
            )

    def fill_toc_group(
        self,
        shape_name: str,
        items: Sequence[str],
        start_number: int,
    ) -> None:
        """Isi grup TOC bernomor dan distribusikan baris yang dipakai."""
        self._fill_numbered_rows(
            _NumberedRows(
                area_name=shape_name,
                limit=TOC_GROUP_ROWS,
                row_names=tuple(
                    toc_group_row_names(shape_name, row) for row in range(1, TOC_GROUP_ROWS + 1)
                ),
                size_pt=self._theme.toc.label_pt,
                divider_emu=self._theme.toc.divider_emu,
                start_number=start_number,
            ),
            items,
        )

    def fill_list_items(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi layout list bernomor dan distribusikan baris yang dipakai."""
        self._fill_numbered_rows(
            _NumberedRows(
                area_name=shape_name,
                limit=LIST_ROWS,
                row_names=tuple(list_row_names(row) for row in range(1, LIST_ROWS + 1)),
                size_pt=self._theme.list.text_pt,
                divider_emu=self._theme.list.divider_emu,
                start_number=1,
            ),
            items,
        )

    def _fill_numbered_rows(
        self,
        config: _NumberedRows,
        items: Sequence[str],
    ) -> None:
        """Isi baris bernomor, distribusikan vertikal, dan hapus baris kosong."""
        if not 1 <= len(items) <= config.limit:
            raise DeckError(
                DECK_UNSUPPORTED,
                f"area {config.area_name!r} menerima 1 sampai {config.limit} baris, "
                f"bukan {len(items)}",
                path=f"slides[{self._slide_index}].{config.area_name}",
            )
        rects = self._distribute_numbered_rows(
            config.row_names,
            len(items),
            config.divider_emu,
        )
        for index, (label, names, rects_for_row) in enumerate(
            zip(items, config.row_names, rects, strict=False)
        ):
            number, text, divider = (self._shape(name) for name in names)
            _set_shape_rect(number, rects_for_row[0])
            _set_shape_rect(text, rects_for_row[1])
            _set_shape_rect(divider, rects_for_row[2])
            divider.fill_format.fill_type = FillType.SOLID
            divider.fill_format.solid_fill_color.color = _color(self._theme.colors.border)
            divider.line_format.fill_format.fill_type = FillType.NO_FILL
            self.fill_text(names[0], str(config.start_number + index))
            self._assert_numbered_text_fit(
                names[1],
                label,
                config.size_pt,
                path=f"slides[{self._slide_index}].{config.area_name}[{index}]",
            )
            self.fill_text(names[1], label)
        for row in range(len(items) + 1, config.limit + 1):
            for name in config.row_names[row - 1]:
                self._remove_shape_if_present(name)

    def _distribute_numbered_rows(
        self,
        row_names: tuple[tuple[str, str, str], ...],
        used: int,
        divider_emu: int,
    ) -> tuple[tuple[_Rect, _Rect, _Rect], ...]:
        """Bagi tinggi total baris template secara merata untuk baris terpakai."""
        first_number = _geometry(self._shape(row_names[0][0]))
        first_text = _geometry(self._shape(row_names[0][1]))
        last_number = _geometry(self._shape(row_names[-1][0]))
        left = first_number.left
        top = first_number.top
        width = first_number.width + first_text.width
        height = last_number.top + last_number.height - top
        number_width = first_number.width
        divider_height = divider_emu / EMU_PER_POINT
        if width <= number_width or height <= divider_height * used:
            raise DeckError(
                DECK_TEMPLATE,
                f"area baris bernomor {row_names[0][0]!r} tidak cukup untuk {used} baris",
                path=row_names[0][0],
            )
        boundaries = [round(height * index / used) for index in range(used + 1)]
        rects: list[tuple[_Rect, _Rect, _Rect]] = []
        for index in range(used):
            row_top = top + boundaries[index]
            row_height = boundaries[index + 1] - boundaries[index]
            number = _Rect(left, row_top, number_width, row_height)
            text = _Rect(left + number_width, row_top, width - number_width, row_height)
            divider = _Rect(
                left,
                row_top + row_height - divider_height,
                width,
                divider_height,
            )
            rects.append((number, text, divider))
        return tuple(rects)

    def _assert_numbered_text_fit(
        self,
        shape_name: str,
        text: str,
        size_pt: float,
        *,
        path: str,
    ) -> None:
        """Tolak label baris bernomor yang melewati tiga baris atau tinggi baris."""
        rect = _geometry(self._shape(shape_name))
        lines = _wrapped_line_count(text, rect.width, size_pt, bold=False)
        line_height = self._theme.typography.line_height
        required = lines * size_pt * line_height
        if lines > 3 or required > rect.height:
            raise DeckError(
                DECK_FIT,
                f"baris bernomor {shape_name.removeprefix('ph_')!r} meluap setelah wrap "
                f"({lines} baris, maksimum 3): butuh {required:.1f} pt, "
                f"tersedia {rect.height:.1f} pt",
                path=path,
            )

    def fill_cover_author(self, shape_name: str, author: str, role: str | None) -> None:
        """Isi blok penulis cover: nama 20 pt dan peran multi-baris 14 pt."""
        shape = self._shape(shape_name)
        text_frame = _text_frame(shape, shape_name)
        paragraphs = list(text_frame.paragraphs)
        if not paragraphs:
            raise DeckError(
                DECK_TEMPLATE,
                f"shape {shape_name!r} tidak memiliki paragraf prototipe",
                path=shape_name,
            )
        prototype = copy.deepcopy(_paragraph_element(paragraphs[0], shape_name))
        role_lines = _lines(role) if role is not None and role.strip() else ()
        lines = (author, *role_lines)
        body = _txbody(text_frame, shape_name)
        for existing in body.findall(_a("p")):
            body.remove(existing)
        for _ in lines:
            body.append(_new_paragraph(prototype))
        typography = self._theme.typography
        color = _color(self._theme.colors.ink)
        for index, (paragraph, line) in enumerate(zip(text_frame.paragraphs, lines, strict=True)):
            paragraph.portions[0].text = line
            properties = paragraph.portions[0].portion_format
            properties.font_height = (
                typography.author_pt if index == 0 else typography.affiliation_pt
            )
            properties.font_bold = (
                NullableBool.TRUE
                if (index == 0 or index == 1 or index == len(lines) - 1)
                else NullableBool.FALSE
            )
            properties.latin_font = FontData(typography.family)
            properties.font_italic = NullableBool.FALSE
            properties.fill_format.fill_type = FillType.SOLID
            properties.fill_format.solid_fill_color.color = color
            paragraph.paragraph_format.alignment = TextAlignment.LEFT
            paragraph.paragraph_format.bullet.type = BulletType.NONE
            paragraph.paragraph_format.margin_left = 0.0
            paragraph.paragraph_format.margin_right = 0.0
            paragraph.paragraph_format.indent = 0.0
            paragraph.paragraph_format.space_before = 0.0
            paragraph.paragraph_format.space_after = (
                6.0 if index == 0 else 0.0 if index == len(lines) - 1 else 3.0
            )
            _set_line_spacing_ratio(paragraph, typography.author_line_height)

    def fill_slide_number(self, number: int) -> None:
        """Isi nomor slide pada shape dekorasi tanpa mengubah format."""
        shape = self._shape("decor_slide_number")
        text_frame = _text_frame(shape, "decor_slide_number")
        self._replace_paragraphs(text_frame, (f"{number:02d}",), "decor_slide_number")

    def fill_code(self, shape_name: str, text: str) -> None:
        """Isi blok kode pada shape area yang sudah ada tanpa shape baru."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        text_frame = _text_frame(shape, shape_name)
        lines = _lines(text)
        code = self._theme.code
        overlong = capacity.code_overlong_lines(lines, rect.width, code.size_pt)
        if overlong:
            index, width = overlong[0]
            limit = capacity.code_columns(rect.width, code.size_pt)
            raise _fit_error(
                shape_name,
                self._slide_index,
                capacity.code_line_width_pt(width, code.size_pt),
                rect.width,
                f"kode {shape_name.removeprefix('ph_')!r} baris {index + 1} memuat "
                f"{width} unit lebar, maksimum {limit} unit",
            )
        required = len(lines) * code.size_pt * code.line_height
        available = _text_area_height_pt(shape, text_frame, shape_name)
        if required > available:
            raise _fit_error(
                shape_name,
                self._slide_index,
                required,
                available,
                f"kode {shape_name.removeprefix('ph_')!r} memuat {len(lines)} baris "
                f"x {code.size_pt:.2f} pt x {code.line_height:.2f}",
            )
        text_frame.text_frame_format.wrap_text = NullableBool.FALSE
        self._replace_paragraphs(text_frame, lines, shape_name)
        _format_paragraphs(
            list(text_frame.paragraphs),
            family=code.family,
            size_pt=code.size_pt,
            line_height=code.line_height,
            italic=False,
        )

    def fill_quote(self, shape_name: str, text: str, source: str | None = None) -> None:
        """Isi kutipan dan sumber terpisah pada shape area yang sudah ada."""
        shape = self._shape(shape_name)
        rect = _geometry(shape)
        text_frame = _text_frame(shape, shape_name)
        quote = self._theme.quote
        line_height = self._theme.typography.line_height
        body_lines = _lines(text)
        source_lines = _lines(source) if source is not None else ()
        source_pt = self._theme.typography.caption_pt
        body_count = capacity.quote_line_count(body_lines, rect.width, quote.size_pt)
        source_count = capacity.quote_line_count(source_lines, rect.width, source_pt)
        required = body_count * quote.size_pt * line_height + source_count * source_pt * line_height
        available = _text_area_height_pt(shape, text_frame, shape_name)
        if required > available:
            raise _fit_error(
                shape_name,
                self._slide_index,
                required,
                available,
                f"kutipan {shape_name.removeprefix('ph_')!r} meluap setelah wrap "
                f"({body_count} baris isi dan {source_count} baris sumber)",
            )
        text_frame.text_frame_format.wrap_text = NullableBool.TRUE
        self._replace_paragraphs(text_frame, body_lines + source_lines, shape_name)
        paragraphs = list(text_frame.paragraphs)
        _format_paragraphs(
            paragraphs[: len(body_lines)],
            family=self._theme.typography.family,
            size_pt=quote.size_pt,
            line_height=line_height,
            italic=quote.italic,
        )
        _format_paragraphs(
            paragraphs[len(body_lines) :],
            family=self._theme.typography.family,
            size_pt=source_pt,
            line_height=line_height,
            italic=False,
        )

    def replace_table(self, shape_name: str, table: TableIR) -> TableFit:
        """Tambahkan tabel native pada rect placeholder lalu hapus placeholder."""
        placeholder = self._shape(shape_name)
        rect = _geometry(placeholder)
        style = _table_style(self._theme, table.size, shape_name.removeprefix("ph_"))
        column_widths = _column_widths(table, rect.width, style)
        required_heights = _row_required_heights(table, column_widths, style)
        required_height = sum(required_heights)
        if required_height > rect.height:
            raise _fit_error(
                shape_name,
                self._slide_index,
                required_height,
                rect.height,
                f"tabel {shape_name.removeprefix('ph_')!r} meluap ({len(table.rows) + 1} baris)",
            )
        row_heights = required_heights
        shapes = self._require_current().shapes
        native = shapes.add_table(
            rect.left,
            rect.top,
            list(column_widths),
            list(row_heights),
        )
        native.name = shape_name.removeprefix("ph_")
        native.style_preset = TableStylePreset.NO_STYLE_NO_GRID
        native.first_row = True
        native.horizontal_banding = False
        for column_index, value in enumerate(table.columns):
            _fill_cell(
                native.rows[0][column_index],
                value,
                style,
                _CellRole(header=True),
            )
        for row_index, row in enumerate(table.rows, start=1):
            for column_index, value in enumerate(row):
                if column_index >= len(table.columns):
                    continue
                _fill_cell(
                    native.rows[row_index][column_index],
                    value,
                    style,
                    _CellRole(
                        emphasis=table.emphasis_column == column_index + 1,
                        striped=row_index % 2 == 0,
                        first_column=column_index == 0,
                    ),
                )
        shapes.remove(placeholder)
        return TableFit(required_height_pt=required_height, available_height_pt=rect.height)

    def replace_chart(self, shape_name: str, chart: ChartIR) -> None:
        """Tambahkan chart native pada rect placeholder lalu hapus placeholder.

        Warna seri tidak ditetapkan secara eksplisit karena API FOSS belum
        menyediakan format warna per seri; chart memakai theme bawaan PowerPoint.
        """
        placeholder = self._shape(shape_name)
        rect = _geometry(placeholder)
        chart_type = _chart_type(chart)
        shapes = self._require_current().shapes
        native = shapes.add_chart(
            chart_type,
            rect.left,
            rect.top,
            rect.width,
            rect.height,
            False,
        )
        native.name = shape_name.removeprefix("ph_")
        data = native.chart_data
        workbook = data.chart_data_workbook
        for index, category in enumerate(chart.categories):
            data.categories.add(workbook.get_cell(0, index + 1, 0, category))
        for series_index, series in enumerate(chart.series):
            add_point = _data_point_adder(
                data.series.add(
                    workbook.get_cell(0, 0, series_index + 1, series.name),
                    chart_type,
                ),
                chart.kind,
            )
            for value_index, value in enumerate(series.values):
                workbook.get_cell(0, value_index + 1, series_index + 1, value)
                add_point(value)
        native.has_title = False
        native.has_legend = False
        native.alternative_text = chart.alt
        self._hidden_legends.add((self._slide_index, native.name))
        shapes.remove(placeholder)

    def fill_legend(self, shape_name: str, items: Sequence[str]) -> None:
        """Isi placeholder legend dengan item teks persis."""
        self.fill_text(shape_name, "\n".join(items))

    def replace_image(self, shape_name: str, path: Path, alt: str) -> None:
        """Ganti placeholder gambar dengan picture pada rect yang sama."""
        if not alt.strip():
            raise DeckError(DECK_INPUT, "alt gambar wajib non-kosong", path=str(path))
        data, image_width, image_height = _image_bytes(path)
        placeholder = self._shape(shape_name)
        rect = _geometry(placeholder)
        left, top, width, height = _contain_rect(rect, image_width, image_height)
        presentation = self._require_presentation()
        image = presentation.images.add_image(Images.from_stream(io.BytesIO(data)))
        shapes = self._require_current().shapes
        picture = shapes.add_picture_frame(
            ShapeType.RECTANGLE,
            left,
            top,
            width,
            height,
            image,
        )
        picture.name = shape_name.removeprefix("ph_")
        picture.alternative_text = alt
        shapes.remove(placeholder)

    def placeholder_names(self) -> tuple[str, ...]:
        """Nama shape placeholder yang masih ada pada slide aktif."""
        shapes = self._require_current().shapes
        return tuple(shape.name for shape in shapes if shape.name.startswith("ph_"))

    def remove_placeholder(self, shape_name: str) -> None:
        """Hapus satu placeholder dan surface pasangannya dari slide aktif."""
        placeholder = self._shape(shape_name)
        slide = self._require_current()
        slide.shapes.remove(placeholder)
        decor_name, numbered_surface = _numbered_row_cleanup(shape_name)
        if decor_name is not None:
            self._remove_shape_if_present(decor_name)
        if numbered_surface is not None:
            self._remove_shape_if_present(numbered_surface)
        base = shape_name.removeprefix("ph_")
        for suffix in ("_value", "_label", "_heading", "_text"):
            if base.endswith(suffix):
                base = base[: -len(suffix)]
        self._remove_shape_if_present(f"surface_{base}")
        if shape_name == "ph_subtitle":
            self._remove_shape_if_present("decor_cover_rule")

    def _remove_shape_if_present(self, shape_name: str) -> None:
        """Hapus shape bernama tertentu bila ada pada slide aktif."""
        slide = self._require_current()
        for shape in list(slide.shapes):
            if shape.name == shape_name:
                slide.shapes.remove(shape)

    def rename_placeholder(self, shape_name: str, new_name: str) -> None:
        """Ganti nama placeholder yang sudah terisi agar tidak memakai prefix internal."""
        placeholder = self._shape(shape_name)
        placeholder.name = new_name

    def add_notes(self, text: str) -> None:
        """Catat speaker notes untuk slide aktif; ditulis setelah PPTX disimpan."""
        if self._slide_index < 0:
            raise DeckError(
                DECK_TEMPLATE,
                "belum ada slide aktif untuk notes",
                path="notes",
            )
        self._notes[self._slide_index] = text

    def save(self, path: Path) -> None:
        """Simpan PPTX final tanpa slide template asli."""
        presentation = self._require_presentation()
        for template_slide in self._template_slides:
            presentation.slides.remove(template_slide)
        self._template_slides = []
        hidden_legends = set(self._hidden_legends)
        notes = dict(self._notes)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            presentation.save(str(path), SaveFormat.PPTX)
        finally:
            self.close()
        if hidden_legends:
            _hide_chart_legends(path, hidden_legends)
        if notes:
            _write_speaker_notes(path, notes)

    def close(self) -> None:
        """Lepas presentasi Aspose yang sedang terbuka."""
        if self._presentation is not None:
            self._presentation.dispose()
        self._presentation = None
        self._template_slides = []
        self._layout_sources = {}
        self._current = None
        self._slide_index = -1
        self._hidden_legends = set()
        self._notes = {}

    def _replace_paragraphs(
        self,
        text_frame: Any,
        lines: Sequence[str],
        shape_name: str,
    ) -> None:
        """Ganti seluruh paragraf dengan clone prototipe pertama."""
        paragraphs = list(text_frame.paragraphs)
        if not paragraphs:
            raise DeckError(
                DECK_TEMPLATE,
                f"shape {shape_name!r} tidak memiliki paragraf prototipe",
                path=shape_name,
            )
        prototype = copy.deepcopy(_paragraph_element(paragraphs[0], shape_name))
        body = _txbody(text_frame, shape_name)
        for existing in body.findall(_a("p")):
            body.remove(existing)
        for _ in lines:
            body.append(_new_paragraph(prototype))
        for paragraph, line in zip(list(text_frame.paragraphs), lines, strict=True):
            paragraph.portions[0].text = line

    def _shape(self, shape_name: str) -> Any:
        """Cari shape berdasarkan nama pada slide aktif."""
        for shape in self._require_current().shapes:
            if shape.name == shape_name:
                return shape
        raise DeckError(
            DECK_TEMPLATE,
            f"placeholder {shape_name!r} tidak ditemukan pada slide",
            path=shape_name,
        )

    def _require_presentation(self) -> Presentation:
        """Pastikan binder sudah membuka template."""
        if self._presentation is None:
            raise DeckError(DECK_TEMPLATE, "binder belum membuka template", path="$")
        return self._presentation

    def _require_current(self) -> Any:
        """Pastikan ada slide aktif hasil clone."""
        if self._current is None:
            raise DeckError(DECK_TEMPLATE, "belum ada layout yang di-clone", path="$")
        return self._current


__all__ = ["AsposeBinder", "TableFit", "TableIR", "TemplateBinder"]
