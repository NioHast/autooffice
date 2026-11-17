"""Stage ``toc``: field TOC native di dalam ``w:sdt`` dan verifikasi style TOC.

Stage ini menulis field TOC kosong; Word/LibreOffice mengisi entri dan nomor
halaman saat dokumen dibuka. Style ``TOC1``..``TOC3`` sudah dibekukan di
``reference.docx`` sumber dan hanya diverifikasi terhadap geometri final.
Tidak ada cache nomor halaman statis dan tidak ada TOC ganda: field lama
diganti.
"""

import re
import time
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from ..errors import StageError
from ..markdown.blocks import (
    MarkdownBlock,
    normalize_for_match,
    normalize_heading,
    parse_markdown_blocks,
)
from ..markdown.fences import masked_lines
from ..markdown.markers import marker_name
from ..package.fields import (
    FieldError,
    FieldKind,
    FieldScan,
    ensure_no_blank_page_after_toc,
    insert_toc,
    scan_fields_in_root,
)
from ..package.names import W_P, W_SDT, W_TBL, W
from ..package.package import DOCUMENT_PART, DocumentPackage
from ..package.page import PAGE_SIZES, page_size
from ..package.paragraphs import ParagraphError, document_body, paragraph_text
from ..package.sections import SectionError, iter_sections
from ..package.styles import StyleError, get_style_element
from ..package.styles import verify_toc_heading_style as _verify_toc_heading_style
from ..package.xml import tree_digest
from ..pipeline import BaseStage, StageName, StageResult, canonical_prefix

TOC_TITLE = "DAFTAR ISI"
TOC_ENTRY_STYLE_IDS = ("TOC1", "TOC2", "TOC3")
_HEADING_ATTRIBUTES_RE = re.compile(r"\s*\{[^{}]*\}\s*$")


@dataclass(frozen=True, slots=True)
class DocumentMarker:
    """Marker posisi blok daftar di body ``document.md``."""

    name: str
    line: int


def iter_document_markers(markdown_body: str) -> tuple[DocumentMarker, ...]:
    """Marker HTML kanonik yang berdiri sendiri di luar blok kode, urut dokumen."""

    masked = masked_lines(markdown_body)
    markers: list[DocumentMarker] = []
    for index, visible in enumerate(masked, start=1):
        if not visible.strip():
            continue
        name = marker_name(visible)
        if name is not None:
            markers.append(DocumentMarker(name=name, line=index))
    return tuple(markers)


def marker_source(ctx: object) -> str | None:
    """Body ``document.md`` dari konteks stage, atau ``None`` bila tidak ada."""

    document = getattr(ctx, "document", None)
    body = getattr(document, "body", None)
    return body if isinstance(body, str) else None


def _block_key(block: MarkdownBlock) -> str:
    if block.kind == "heading":
        return f"h:{normalize_heading(_HEADING_ATTRIBUTES_RE.sub('', block.text))}"
    return f"t:{normalize_for_match(block.text)}"


def _paragraph_key(paragraph: etree._Element, *, heading: bool) -> str:
    text = paragraph_text(paragraph)
    if heading:
        return f"h:{normalize_heading(_HEADING_ATTRIBUTES_RE.sub('', text))}"
    return f"t:{normalize_for_match(text)}"


def _top_level_paragraphs(
    body: etree._Element,
) -> list[tuple[etree._Element, list[etree._Element]]]:
    groups: list[tuple[etree._Element, list[etree._Element]]] = []
    for child in body:
        if not isinstance(child.tag, str):
            continue
        if child.tag == W_P:
            groups.append((child, [child]))
        elif child.tag == W_SDT:
            paragraphs = [item for item in child.iter(W_P)]
            if paragraphs:
                groups.append((child, paragraphs))
    return groups


@dataclass(frozen=True, slots=True)
class _MarkerAnchorIndex:
    """Peta sekali-bangun untuk lookup anchor marker tanpa memindai body ulang."""

    blocks: tuple[MarkdownBlock, ...]
    lines: tuple[int, ...]
    occurrences: tuple[int, ...]
    paragraph_hosts: dict[tuple[bool, str], tuple[etree._Element, ...]]
    table_ordinals: dict[int, int]
    tables: tuple[etree._Element, ...]


def _build_marker_anchor_index(
    package: DocumentPackage,
    markdown_body: str,
) -> _MarkerAnchorIndex:
    """Indeks blok Markdown dan child body sekali untuk semua marker.

    Pencarian per blok sebelumnya memindai seluruh body sehingga biayanya
    O(B x N). Peta ini membangun kunci paragraf, urutan tabel, dan urutan
    kemunculan blok sekali (O(B + N)); lookup satu marker memakai pencarian
    biner pada baris blok lalu dictionary. Stage ``toc`` dan ``lists`` memakai
    peta yang sama agar semantik pencocokan tetap satu.
    """

    try:
        body = document_body(package)
    except ParagraphError as exc:
        raise TocError(str(exc), code="TOC-MARKER") from exc
    try:
        blocks = tuple(parse_markdown_blocks(markdown_body, path=Path("document.md")))
    except Exception as exc:  # pragma: no cover - parse_markdown_blocks tidak melempar
        raise TocError(f"marker daftar tidak dapat dibaca: {exc}", code="TOC-MARKER") from exc

    key_lines: dict[str, list[int]] = {}
    occurrences: list[int] = []
    for block in blocks:
        key = _block_key(block)
        lines = key_lines.setdefault(key, [])
        occurrences.append(bisect_left(lines, block.line))
        lines.append(block.line)

    hosts: dict[tuple[bool, str], list[etree._Element]] = {}
    for host, paragraphs in _top_level_paragraphs(body):
        for paragraph in paragraphs:
            for heading in (False, True):
                key = _paragraph_key(paragraph, heading=heading)
                hosts.setdefault((heading, key), []).append(host)

    tables = tuple(child for child in body if isinstance(child.tag, str) and child.tag == W_TBL)
    table_ordinals: dict[int, int] = {}
    ordinal = 0
    for block in blocks:
        if block.kind != "table":
            continue
        table_ordinals[id(block)] = ordinal
        ordinal += 1

    return _MarkerAnchorIndex(
        blocks=blocks,
        lines=tuple(block.line for block in blocks),
        occurrences=tuple(occurrences),
        paragraph_hosts={key: tuple(value) for key, value in hosts.items()},
        table_ordinals=table_ordinals,
        tables=tables,
    )


def _indexed_marker_target(
    index: _MarkerAnchorIndex,
    marker: DocumentMarker,
) -> tuple[MarkdownBlock, etree._Element] | None:
    """Blok pertama setelah marker dan anchor-nya, dari indeks sekali-bangun."""

    start = bisect_right(index.lines, marker.line)
    for offset in range(start, len(index.blocks)):
        block = index.blocks[offset]
        if block.kind == "table":
            ordinal = index.table_ordinals.get(id(block))
            if ordinal is not None and ordinal < len(index.tables):
                return block, index.tables[ordinal]
            continue
        heading = block.kind == "heading"
        hosts = index.paragraph_hosts.get((heading, _block_key(block)), ())
        occurrence = index.occurrences[offset]
        if occurrence < len(hosts):
            return block, hosts[occurrence]
    if start >= len(index.blocks):
        return None
    return index.blocks[start], None


def _indexed_marker_anchor(
    index: _MarkerAnchorIndex,
    marker: DocumentMarker,
) -> etree._Element | None:
    """Anchor satu marker dari indeks, setara ``marker_anchor`` tanpa pindai body."""

    target = _indexed_marker_target(index, marker)
    return None if target is None else target[1]


def marker_target(
    package: DocumentPackage,
    marker: DocumentMarker,
    markdown_body: str,
) -> tuple[MarkdownBlock, etree._Element] | None:
    """Blok pertama setelah marker dan child body yang menjadi anchor-nya.

    Tabel dicocokkan berdasarkan urutan tabel Markdown. Bila tabel sudah tidak
    ada di DOCX, blok berikutnya dipakai sebagai anchor agar posisi hasil build
    ulang tetap sama. Elemen kedua ``None`` bila tidak ada anchor yang cocok.
    """

    return _indexed_marker_target(
        _build_marker_anchor_index(package, markdown_body),
        marker,
    )


def marker_anchor(
    package: DocumentPackage,
    marker: DocumentMarker,
    markdown_body: str,
) -> etree._Element | None:
    """Anchor child body untuk posisi marker, atau ``None``."""

    target = marker_target(package, marker, markdown_body)
    return None if target is None else target[1]


class TocError(FieldError):
    """Style TOC atau penyisipan field TOC gagal."""

    default_code = "TOC"


def _twips(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def tab_position(
    package: DocumentPackage, *, fallback: tuple[int, int, int, int] | None = None
) -> int:
    """Posisi tab kanan TOC dari geometri section pertama.

    Lebar konten dihitung dari ``w:pgSz/@w:w`` dikurangi ``w:pgMar/@w:left``,
    ``@w:right``, dan ``@w:gutter``. ``w:gutter`` opsional dan dihitung 0 bila
    tidak ada. ``fallback`` berisi ``(width, left_margin, right_margin, _)``
    dalam twip dan hanya dipakai bila geometri section tidak lengkap. Tidak ada
    angka bawaan: geometri tidak lengkap tanpa fallback eksplisit menimbulkan
    ``TocError`` berkode ``TOC-TAB``, begitu pula posisi tab <= 1000 twip.
    """

    try:
        sections = iter_sections(package)
    except SectionError as exc:
        sections = ()
        section_error: SectionError | None = exc
    else:
        section_error = None

    if sections:
        sect_pr = sections[0].sect_pr
        pg_sz = sect_pr.find(W + "pgSz")
        pg_mar = sect_pr.find(W + "pgMar")
        width = _twips(pg_sz.get(W + "w")) if pg_sz is not None else None
        left = _twips(pg_mar.get(W + "left")) if pg_mar is not None else None
        right = _twips(pg_mar.get(W + "right")) if pg_mar is not None else None
        gutter = _twips(pg_mar.get(W + "gutter")) if pg_mar is not None else None
        if width is not None and left is not None and right is not None:
            position = width - left - right - (gutter or 0)
            if position <= 1000:
                raise TocError(
                    f"posisi tab TOC tidak valid: {position} twip",
                    code="TOC-TAB",
                )
            return position

    if fallback is not None:
        width, left, right, _unused = fallback
        position = width - left - right
        if position <= 1000:
            raise TocError(
                f"posisi tab TOC dari fallback tidak valid: {position} twip",
                code="TOC-TAB",
            )
        return position

    message = "geometri section pertama tidak lengkap untuk posisi tab TOC"
    if section_error is not None:
        raise TocError(message, code="TOC-TAB") from section_error
    raise TocError(message, code="TOC-TAB")


def _style_tabs(style: etree._Element) -> tuple[tuple[str | None, str | None, str | None], ...]:
    """Kembalikan ``(val, leader, pos)`` untuk setiap ``w:tab`` di ``w:pPr``."""

    ppr = style.find(W + "pPr")
    if ppr is None:
        return ()
    tabs = ppr.find(W + "tabs")
    if tabs is None:
        return ()
    return tuple(
        (tab.get(W + "val"), tab.get(W + "leader"), tab.get(W + "pos"))
        for tab in tabs.findall(W + "tab")
    )


def verify_toc_styles(package: DocumentPackage, *, tab_pos: int | None = None) -> None:
    """Pastikan ``TOC1``..``TOC3`` memuat tab kanan berleader dot pada posisi.

    Nilai sudah dibekukan di ``reference.docx`` sumber; stage ini hanya
    memeriksa. ``tab_pos`` ``None`` memakai geometri section pertama. Style
    yang hilang atau tab yang tidak cocok melempar :class:`TocError` berkode
    ``TOC-STYLE``.
    """

    position = tab_pos if tab_pos is not None else tab_position(package)
    for style_id in TOC_ENTRY_STYLE_IDS:
        try:
            style = get_style_element(package, style_id)
        except StyleError as exc:
            raise TocError(
                f"style '{style_id}' wajib ada di word/styles.xml dengan tab kanan "
                f"pada {position} twip",
                code="TOC-STYLE",
                key=style_id,
            ) from exc
        tabs = _style_tabs(style)
        matching = [tab for tab in tabs if tab[0] == "right" and tab[2] == str(position)]
        if not matching:
            actual = (
                ", ".join(f"{value}/{leader}/{pos}" for value, leader, pos in tabs) or "tidak ada"
            )
            raise TocError(
                f"style '{style_id}' tidak memiliki tab kanan pada {position} twip; "
                f"tab aktual: {actual}",
                code="TOC-STYLE",
                key=style_id,
            )
        if matching[0][1] != "dot":
            raise TocError(
                f"style '{style_id}' tab kanan pada {position} twip memakai leader "
                f"{matching[0][1]!r}, seharusnya 'dot'",
                code="TOC-STYLE",
                key=style_id,
            )


def verify_toc_heading_style(package: DocumentPackage, *, style_id: str) -> None:
    """Pastikan style paragraf judul TOC valid dan bukan style heading.

    Validasi bersama ada di :func:`autooffice.docx.package.styles.verify_toc_heading_style`;
    pelanggaran dipetakan ke :class:`TocError` berkode ``TOC-STYLE`` agar build
    gagal alih-alih membiarkan Word memakai style default.
    """

    try:
        _verify_toc_heading_style(package, style_id=style_id)
    except StyleError as exc:
        raise TocError(str(exc), code="TOC-STYLE", key=style_id) from exc


def _document_hash(package: object) -> str:
    return tree_digest(package.xml(DOCUMENT_PART))  # type: ignore[attr-defined]


def _toc_field_metrics(package: object) -> tuple[int, int]:
    """Kembalikan ``(jumlah TOC valid, jumlah field malformed)``."""

    scan: FieldScan = scan_fields_in_root(package.xml(DOCUMENT_PART))  # type: ignore[attr-defined]
    valid = sum(1 for field in scan.fields if field.kind is FieldKind.TOC)
    return valid, scan.malformed


def format_tab_fallback(ctx: object) -> tuple[int, int, int, int] | None:
    """Geometri halaman dari ``ctx.format.page`` dalam twip, atau ``None``.

    Nilai kembali ``(width, left_margin, right_margin, 0)``; ``None`` bila
    format tidak tersedia, ukuran halaman tidak dikenal, atau margin tidak
    ada. Dipakai stage ``toc`` dan ``lists`` sebagai fallback saat geometri
    package tidak lengkap.
    """

    page = getattr(getattr(ctx, "format", None), "page", None)
    if page is None:
        return None
    size = str(getattr(page, "size", "A4"))
    if size not in PAGE_SIZES:
        return None
    width, _height = page_size(size, str(getattr(page, "orientation", "portrait")))
    margins = getattr(page, "margins", None)
    if margins is None:
        return None
    return (
        width,
        int(getattr(margins, "left", 0)),
        int(getattr(margins, "right", 0)),
        0,
    )


class TocStage(BaseStage):
    """Tulis field TOC native dan verifikasi style TOC yang dibekukan."""

    name = StageName.TOC
    order = 130
    requires = canonical_prefix(StageName.TOC)
    mutates = frozenset({DOCUMENT_PART})
    idempotent = True

    def enabled(self, ctx: object) -> bool:
        if getattr(ctx, "dry_run", False):
            return False
        structure = getattr(ctx, "structure", None)
        return bool(getattr(structure, "toc", False))

    def run(self, ctx: object) -> StageResult:
        """Tulis field TOC native, verifikasi style TOC, jaga halaman setelahnya.

        Mengembalikan ``StageResult`` berisi jumlah field TOC. Melempar
        ``StageError`` bila package belum tersedia, style TOC tidak sesuai, atau
        ``FieldError`` terjadi saat menyisipkan field.
        """

        started = time.monotonic()
        if not self.enabled(ctx):
            return StageResult(
                stage=self.name.value,
                status="skipped",
                changed=False,
                duration_ms=int((time.monotonic() - started) * 1000),
                warnings=("structure.toc bernilai false; field TOC tidak ditulis.",),
            )
        package = getattr(ctx, "package", None)
        if package is None:
            raise StageError(
                self.name.value,
                "package DOCX belum tersedia; stage toc membutuhkan hasil Pandoc.",
                code="STAGE-PACKAGE",
            )
        before_document = _document_hash(package)
        toc_heading = getattr(getattr(ctx, "format", None), "toc_heading", None)
        heading_style = str(getattr(toc_heading, "heading_style", "") or "TOCHeading")
        body_source = marker_source(ctx)
        marker = (
            next(
                (item for item in iter_document_markers(body_source) if item.name == "daftar-isi"),
                None,
            )
            if body_source is not None
            else None
        )
        toc_fields = 0
        toc_malformed = 0
        changed = False
        try:
            position = tab_position(package, fallback=format_tab_fallback(ctx))
            verify_toc_styles(package, tab_pos=position)
            verify_toc_heading_style(package, style_id=heading_style)
            before = (
                marker_anchor(package, marker, body_source)
                if marker is not None and body_source is not None
                else None
            )
            insert_toc(package, title=TOC_TITLE, heading_style=heading_style, before=before)
            ensure_no_blank_page_after_toc(package)
            toc_fields, toc_malformed = _toc_field_metrics(package)
            changed = _document_hash(package) != before_document
        except FieldError as exc:
            raise StageError(
                self.name.value,
                str(exc),
                cause=exc,
                code=exc.code,
            ) from exc
        warnings: tuple[str, ...] = ()
        if toc_malformed:
            warnings = (f"{toc_malformed} field malformed dilewati saat pemindaian TOC.",)
        return StageResult(
            stage=self.name.value,
            status="ok",
            changed=changed,
            duration_ms=int((time.monotonic() - started) * 1000),
            warnings=warnings,
            metrics={
                "toc_fields": toc_fields,
                "toc_fields_malformed": toc_malformed,
                "toc_styles": len(TOC_ENTRY_STYLE_IDS),
                "tab_pos": position,
            },
        )


__all__ = [
    "TOC_ENTRY_STYLE_IDS",
    "TOC_TITLE",
    "DocumentMarker",
    "TocError",
    "TocStage",
    "format_tab_fallback",
    "iter_document_markers",
    "marker_anchor",
    "marker_source",
    "marker_target",
    "tab_position",
    "verify_toc_heading_style",
    "verify_toc_styles",
]
