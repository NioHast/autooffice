"""Stage ``captions``: caption wajib, nomor bab, gambar, dan tabel.

Orkestrasi memakai helper domain ``autooffice.docx.package.captions`` dan
``autooffice.docx.package.tables``. Stage hanya memutasi ``word/document.xml`` pada
``DocumentPackage`` yang diberikan pipeline.
"""

import time
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from ..errors import DocgenError, StageError
from ..markdown.blocks import parse_markdown_blocks
from ..markdown.fences import masked_lines
from ..markdown.markers import (
    TABLE_NO_CAPTION_MARKER_NAMES,
    TABLE_TRANSPARENT_MARKER_NAMES,
    marker_name,
)
from ..package.captions import (
    CaptionError,
    CaptionFontSpec,
    CaptionKind,
    CaptionReport,
    CaptionSpec,
    CaptionSpecs,
    FigureLayoutSpec,
    ensure_caption,
    find_caption,
    format_images,
    front_matter_elements,
    image_alt_text,
    iter_image_paragraphs,
    renumber_captions,
    table_caption_text,
)
from ..package.package import DOCUMENT_PART
from ..package.tables import (
    CodeSpec,
    TableError,
    format_tables,
    iter_tables,
    table_spec_from_style,
    table_style_from_format,
)
from ..package.xml import tree_digest
from ..pipeline import BaseStage, StageName, StageResult, canonical_prefix
from .code import code_spec_from_format

if TYPE_CHECKING:  # pragma: no cover - hanya anotasi
    from lxml import etree

    from ..package.package import DocumentPackage


TRANSPARENT_TABLE_MARKER = "<!-- tabel-transparan -->"


def _marker_table_indexes(
    markdown: str,
    marker_names: frozenset[str],
) -> tuple[int, ...]:
    """Nomor urut 1-based tabel yang didahului salah satu ``marker_names``.

    Marker harus berupa baris penuh dan menjadi baris non-kosong terdekat
    sebelum tabel. Baris di dalam fenced/indented code diabaikan memakai aturan
    :func:`masked_lines` yang sama dengan pipeline.
    """

    source_lines = markdown.splitlines()
    lines = masked_lines(markdown)
    indexes: list[int] = []
    table_index = 0
    for block in parse_markdown_blocks(markdown, "<markdown>"):
        if block.kind != "table":
            continue
        table_index += 1
        position = block.line - 2
        while position >= 0 and not source_lines[position].strip():
            position -= 1
        if position >= 0 and marker_name(lines[position]) in marker_names:
            indexes.append(table_index)
    return tuple(indexes)


def layout_table_indexes(markdown: str) -> tuple[int, ...]:
    """Nomor urut 1-based tabel transparan tanpa border."""

    return _marker_table_indexes(markdown, TABLE_TRANSPARENT_MARKER_NAMES)


def no_caption_table_indexes(markdown: str) -> tuple[int, ...]:
    """Nomor urut 1-based tabel tanpa caption yang tetap bergaya data."""

    return _marker_table_indexes(markdown, TABLE_NO_CAPTION_MARKER_NAMES)


def _markdown_text(ctx: object) -> str | None:
    """Markdown materialized untuk Pandoc, atau body dokumen sebagai fallback."""

    artifacts = getattr(ctx, "artifacts", None)
    if artifacts is not None:
        try:
            keys = tuple(artifacts.keys())
        except AttributeError, TypeError:
            keys = ()
        if "markdown" in keys:
            path = Path(artifacts.get("markdown"))
            if path.is_file():
                return path.read_text(encoding="utf-8-sig")
    document = getattr(ctx, "document", None)
    body = getattr(document, "body", None)
    return body if isinstance(body, str) else None


def _caption_font(font: object | None, *, alignment: str) -> CaptionFontSpec:
    if font is None:
        return CaptionFontSpec()
    return CaptionFontSpec(
        family=str(getattr(font, "family", "Times New Roman")),
        size_half_points=int(getattr(font, "size_half_points", 20)),
        bold=bool(getattr(font, "bold", False)),
        italic=bool(getattr(font, "italic", False)),
        color=str(getattr(font, "color", "000000")),
        space_before=int(getattr(font, "space_before", 0)),
        space_after=int(getattr(font, "space_after", 0)),
        line_spacing=float(getattr(font, "line_spacing", 1.0)),
    )


def _caption_separator(style: object | None, default: str = " ") -> str:
    """Separator dari config; string kosong dihormati apa adanya."""

    value = getattr(style, "separator", None) if style is not None else None
    return default if value is None else str(value)


def _caption_specs_from_format(
    format_value: object | None,
) -> tuple[CaptionSpecs, FigureLayoutSpec]:
    """Terjemahkan ``format.captions``/``format.figures`` ke spec DOCX."""

    captions = getattr(format_value, "captions", None)
    figures = getattr(format_value, "figures", None)

    figure_style = getattr(captions, "figure", None)
    table_style = getattr(captions, "table", None)
    figure_font = getattr(figure_style, "font", None)
    table_font = getattr(table_style, "font", None)

    figure_alignment = str(getattr(figures, "caption_alignment", "center") or "center")
    table_alignment = str(getattr(table_font, "alignment", "left") or "left")

    figure = CaptionSpec(
        label=str(getattr(figure_style, "label", "Gambar") or "Gambar"),
        separator=_caption_separator(figure_style),
        alignment=figure_alignment,
        keep_next=bool(getattr(figure_style, "keep_next", False)),
        font=_caption_font(figure_font, alignment=figure_alignment),
    )
    table = CaptionSpec(
        label=str(getattr(table_style, "label", "Tabel") or "Tabel"),
        separator=_caption_separator(table_style),
        alignment=table_alignment,
        keep_next=bool(getattr(table_style, "keep_next", True)),
        font=_caption_font(table_font, alignment=table_alignment),
    )

    layout = FigureLayoutSpec(
        caption_alignment=str(getattr(figures, "caption_alignment", "center") or "center"),
        image_alignment=str(getattr(figures, "image_alignment", "center") or "center"),
        space_before=int(getattr(figures, "space_before", 0)),
        space_after=int(getattr(figures, "space_after", 0)),
        first_line_indent=int(getattr(figures, "first_line_indent", 0)),
    )
    return CaptionSpecs(figure=figure, table=table), layout


def _missing_table(index: int) -> str:
    return f"Tabel #{index}: tidak memiliki caption; tambahkan ': Judul tabel' pada Markdown."


def _missing_image(index: int) -> str:
    return (
        f"Gambar #{index}: tidak memiliki alt text/caption; tambahkan "
        "![deskripsi gambar](path) pada Markdown."
    )


def _ensure_table_captions(
    package: DocumentPackage,
    report: CaptionReport,
    specs: CaptionSpecs,
    code_spec: CodeSpec | None = None,
    skip_tables: Collection[int] = (),
    skip_elements: Collection[etree._Element] = (),
) -> None:
    """Pastikan caption tabel pada body.

    ``position`` menghitung seluruh tabel data non-kode, termasuk tabel front
    matter, sehingga indeks marker dari Markdown (yang juga dihitung
    ``format_tables`` atas seluruh DOCX) memakai basis yang sama. ``index``
    hanya menghitung tabel body untuk pesan nomor tabel yang hilang.

    Basis ini mengasumsikan urutan tabel Markdown sama dengan urutan tabel data
    DOCX non-kode. Tabel front matter yang disisipkan di luar Markdown dapat
    menggeser pemetaan marker; batasan itu disengaja agar stage tidak menebak
    asal tabel.
    """

    position = 0
    index = 0
    skip_indexes = frozenset(skip_tables)
    detect_styles = (code_spec or CodeSpec()).detect_styles
    for info in iter_tables(package, detect_styles=detect_styles):
        if info.is_code:
            continue
        position += 1
        if info.element in skip_elements:
            continue
        index += 1
        if position in skip_indexes:
            continue
        element = info.element
        source = table_caption_text(element)
        existing = find_caption(package, kind=CaptionKind.TABLE, anchor=element, specs=specs)

        if existing is not None and existing.text.strip():
            ensure_caption(
                package,
                kind=CaptionKind.TABLE,
                anchor=element,
                text=source,
                specs=specs,
            )
            continue
        if not source:
            report.missing_captions.append(_missing_table(index))
            continue

        try:
            ensure_caption(
                package,
                kind=CaptionKind.TABLE,
                anchor=element,
                text=source,
                specs=specs,
            )
        except CaptionError:
            report.missing_captions.append(_missing_table(index))
            continue
        report.created_table_captions += 1


def _ensure_image_captions(
    package: DocumentPackage,
    report: CaptionReport,
    specs: CaptionSpecs,
    skip_elements: Collection[etree._Element] = (),
) -> None:
    index = 0
    for paragraph in iter_image_paragraphs(package):
        if paragraph in skip_elements:
            continue
        index += 1
        alt_text = image_alt_text(paragraph)
        existing = find_caption(package, kind=CaptionKind.FIGURE, anchor=paragraph, specs=specs)

        if existing is not None and existing.text.strip():
            ensure_caption(
                package,
                kind=CaptionKind.FIGURE,
                anchor=paragraph,
                text=alt_text,
                specs=specs,
            )
            continue
        if not alt_text:
            report.missing_captions.append(_missing_image(index))
            continue

        try:
            ensure_caption(
                package,
                kind=CaptionKind.FIGURE,
                anchor=paragraph,
                text=alt_text,
                specs=specs,
            )
        except CaptionError:
            report.missing_captions.append(_missing_image(index))
            continue
        report.created_image_captions += 1


def _ensure_captions(
    package: DocumentPackage,
    report: CaptionReport,
    specs: CaptionSpecs,
    code_spec: CodeSpec | None = None,
    skip_tables: Collection[int] = (),
    skip_elements: Collection[etree._Element] = (),
) -> None:
    """Buat caption dari sumber Pandoc dan catat objek tanpa caption."""

    _ensure_table_captions(package, report, specs, code_spec, skip_tables, skip_elements)
    _ensure_image_captions(package, report, specs, skip_elements)


def _merge_renumber(report: CaptionReport, numbered: CaptionReport) -> None:
    report.heading1_count = numbered.heading1_count
    report.chapter_headings = numbered.chapter_headings
    report.image_captions = numbered.image_captions
    report.table_captions = numbered.table_captions
    report.skipped_no_chapter = numbered.skipped_no_chapter
    report.skipped_field = numbered.skipped_field


def _add_warnings(report: CaptionReport) -> None:
    if report.chapter_headings == 0:
        if report.heading1_count == 0:
            report.warnings.append("Tidak ada paragraf Heading1; penomoran caption dilewati.")
        else:
            report.warnings.append(
                "Tidak ada Heading1 bernomor; penomoran caption per bab dilewati."
            )
    elif report.skipped_no_chapter:
        report.warnings.append(
            f"{report.skipped_no_chapter} caption sebelum bab pertama "
            "dilewati (belum ada nomor bab)."
        )

    if report.skipped_field:
        report.warnings.append(
            f"{report.skipped_field} caption dilewati karena prefix nomornya "
            "memuat field; field dibiarkan utuh."
        )


def _missing_message(report: CaptionReport) -> str:
    lines = "\n".join(f"  - {item}" for item in report.missing_captions)
    return (
        "tabel/gambar berikut tidak memiliki caption:\n"
        f"{lines}\n"
        "Tambahkan ': Judul tabel' pada tabel dan alt text pada gambar di "
        "Markdown, lalu build ulang."
    )


def apply_captions(
    package: DocumentPackage,
    *,
    caption_specs: CaptionSpecs | None = None,
    figure_spec: FigureLayoutSpec | None = None,
    code_spec: CodeSpec | None = None,
    require_captions: bool = True,
    path: str | Path | None = None,
    body_titles: Sequence[str] = (),
    has_back_matter: bool = True,
    markdown: str | None = None,
    table_style: str = "scientific",
) -> CaptionReport:
    """Format tabel/gambar, pastikan caption, lalu beri nomor per bab.

    ``markdown`` adalah sumber yang sama dengan input Pandoc. Tabel yang
    didahului ``<!-- tabel-transparan -->`` tidak diberi caption otomatis dan
    memakai border ``nil``. Tabel yang didahului
    ``<!-- tabel-tanpa-caption -->`` juga tidak diberi caption, tetapi tetap
    memakai border gaya data.
    """

    root = package.xml(DOCUMENT_PART)
    before = tree_digest(root)

    specs = caption_specs or CaptionSpecs()
    layout = figure_spec or FigureLayoutSpec()
    report = CaptionReport()
    layout_tables = layout_table_indexes(markdown) if markdown else ()
    no_caption_tables = no_caption_table_indexes(markdown) if markdown else ()
    skip_caption_tables = frozenset((*layout_tables, *no_caption_tables))
    front_matter = front_matter_elements(
        package,
        body_titles=body_titles,
        has_back_matter=has_back_matter,
    )

    report.tables = format_tables(
        package,
        spec=table_spec_from_style(table_style),
        code_spec=code_spec,
        layout_tables=layout_tables,
    )
    report.image_paragraphs, report.images_clamped = format_images(package, spec=layout)

    _ensure_captions(
        package,
        report,
        specs,
        code_spec,
        skip_caption_tables,
        front_matter,
    )
    _merge_renumber(
        report,
        renumber_captions(
            package,
            spec=specs,
            body_titles=body_titles,
            has_back_matter=has_back_matter,
            front_matter=front_matter,
        ),
    )
    _add_warnings(report)

    report.changed = tree_digest(root) != before
    if report.changed:
        package.set_xml(DOCUMENT_PART, root)

    if require_captions and report.missing_captions:
        raise CaptionError(
            _missing_message(report),
            code="CAPTION-MISSING",
            missing=report.missing_captions,
            path=path,
        )
    return report


def _document_path(ctx: object) -> Path | None:
    document = getattr(ctx, "document", None)
    path = getattr(document, "path", None)
    return Path(path) if path is not None else None


def _body_titles(ctx: object) -> tuple[str, ...]:
    structure = getattr(ctx, "structure", None)
    return tuple(str(chapter.title) for chapter in getattr(structure, "body", ()) or ())


def _has_back_matter(ctx: object) -> bool:
    structure = getattr(ctx, "structure", None)
    return bool(getattr(structure, "back_matter", ()))


def _apply_from_context(
    package: DocumentPackage,
    ctx: object,
) -> CaptionReport:
    format_value = getattr(ctx, "format", None)
    caption_specs, figure_spec = _caption_specs_from_format(format_value)
    code_spec = code_spec_from_format(format_value)
    try:
        return apply_captions(
            package,
            caption_specs=caption_specs,
            figure_spec=figure_spec,
            code_spec=code_spec,
            path=_document_path(ctx),
            body_titles=_body_titles(ctx),
            has_back_matter=_has_back_matter(ctx),
            markdown=_markdown_text(ctx),
            table_style=table_style_from_format(format_value),
        )
    except DocgenError:
        raise
    except Exception as exc:  # pragma: no cover - pengaman kontrak
        raise StageError(
            "captions",
            f"stage caption gagal: {exc}",
            cause=exc,
            path=_document_path(ctx),
            code="CAPTION-STAGE",
        ) from exc


def _stage_metrics(report: CaptionReport) -> dict[str, int]:
    return {
        "image_captions": report.image_captions,
        "table_captions": report.table_captions,
        "created_image_captions": report.created_image_captions,
        "created_table_captions": report.created_table_captions,
        "images_clamped": report.images_clamped,
        "tables": report.tables,
        "missing_captions": len(report.missing_captions),
    }


class CaptionsStage(BaseStage):
    """Stage publik ``captions``."""

    name = StageName.CAPTIONS
    order = 70
    requires = canonical_prefix(StageName.CAPTIONS)
    mutates = frozenset({"word/document.xml"})
    idempotent = True

    def run(self, ctx: object) -> StageResult:
        started = time.monotonic()
        package = getattr(ctx, "package", None)
        if package is None:
            raise TableError(
                "stage captions membutuhkan package DOCX dari stage pandoc",
                code="TABLE-NO-PACKAGE",
                path=_document_path(ctx),
            )

        report = _apply_from_context(package, ctx)
        return StageResult(
            stage=self.name.value,
            status="ok",
            changed=report.changed,
            duration_ms=int((time.monotonic() - started) * 1000),
            metrics=_stage_metrics(report),
            warnings=tuple(report.warnings),
        )


__all__ = [
    "TRANSPARENT_TABLE_MARKER",
    "CaptionsStage",
    "apply_captions",
    "layout_table_indexes",
    "no_caption_table_indexes",
]
