"""Helper caption DOCX: teks, field, nomor bab, anchor, dan gambar.

Semua operasi berjalan pada elemen ``word/document.xml`` yang diberikan
``DocumentPackage``. Stage ``captions`` memakai modul ini untuk
memastikan caption wajib, memberi nomor ``Gambar bab.n``/``Tabel bab.n``,
memindahkan caption ke sisi yang benar, dan menormalkan paragraf gambar.
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from functools import cache
from typing import TYPE_CHECKING

from lxml import etree

from . import DocxError, names
from .fields import field_text_ranges
from .heading_numbering import ChapterRole, classify_chapters, iter_chapter_headings
from .layout import is_chapter_heading
from .paragraphs import (
    ParagraphError,
    document_body,
    int_attribute,
    paragraph_style_id,
    remove_direct_children,
)
from .runs import make_run
from .tables import is_code_table
from .xml import (
    PPR_ORDER,
    RPR_ORDER,
    ensure_ppr,
    ensure_rpr,
    get_or_add,
    qn,
)

if TYPE_CHECKING:  # pragma: no cover - hanya anotasi
    from .package import DocumentPackage


class CaptionError(DocxError):
    """Caption hilang, anchor tidak valid, atau konflik nomor."""

    default_code = "CAPTION"

    def __init__(
        self,
        message: str,
        *,
        missing: Sequence[str] = (),
        **kwargs: object,
    ) -> None:
        super().__init__(message, **kwargs)  # type: ignore[arg-type]
        self.missing = tuple(missing)


class CaptionKind(Enum):
    FIGURE = "figure"
    TABLE = "table"


@dataclass(frozen=True)
class CaptionPrefix:
    """Prefix caption yang terbaca dari teks paragraf.

    ``label`` dan ``number`` bernilai ``None`` bila teks bukan prefix caption.
    ``separator`` adalah spasi antara nomor dan judul yang sudah dinormalisasi
    menjadi satu spasi atau string kosong. ``end`` adalah indeks akhir prefix
    pada teks asli.
    """

    label: str | None
    number: str | None
    separator: str
    end: int


@dataclass(frozen=True)
class Caption:
    kind: CaptionKind
    paragraph: etree._Element
    anchor: etree._Element
    number: str
    text: str


@dataclass(frozen=True)
class CaptionFontSpec:
    family: str = "Times New Roman"
    size_half_points: int = 20
    bold: bool = False
    italic: bool = False
    color: str = "000000"
    space_before: int = 0
    space_after: int = 0
    line_spacing: float = 1.0


@dataclass(frozen=True)
class CaptionSpec:
    label: str
    separator: str = " "
    alignment: str = "left"
    keep_next: bool = False
    font: CaptionFontSpec = field(default_factory=CaptionFontSpec)


FIGURE_CAPTION_SPEC = CaptionSpec(
    label="Gambar",
    alignment="center",
    keep_next=False,
)
TABLE_CAPTION_SPEC = CaptionSpec(
    label="Tabel",
    alignment="left",
    keep_next=True,
)


@dataclass(frozen=True)
class CaptionSpecs:
    figure: CaptionSpec = FIGURE_CAPTION_SPEC
    table: CaptionSpec = TABLE_CAPTION_SPEC

    def for_kind(self, kind: CaptionKind) -> CaptionSpec:
        return self.figure if kind is CaptionKind.FIGURE else self.table


@dataclass(frozen=True)
class FigureLayoutSpec:
    caption_alignment: str = "center"
    image_alignment: str = "center"
    space_before: int = 0
    space_after: int = 0
    first_line_indent: int = 0


@dataclass
class CaptionReport:
    heading1_count: int = 0
    chapter_headings: int = 0
    image_captions: int = 0
    table_captions: int = 0
    created_image_captions: int = 0
    created_table_captions: int = 0
    skipped_no_chapter: int = 0
    skipped_field: int = 0
    image_paragraphs: int = 0
    images_clamped: int = 0
    tables: int = 0
    missing_captions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    changed: bool = False


EMU_PER_CM = 360_000
MAX_IMAGE_WIDTH_EMU = 14 * EMU_PER_CM

W_P = names.W_P
W_PPR = names.W_PPR
W_PSTYLE = names.W_PSTYLE
W_VAL = names.W_VAL
W_T = names.W_T
W_TAB = names.W_TAB
W_PTAB = names.W_PTAB
W_BR = names.W_BR
W_CR = names.W_CR
W_NO_BREAK_HYPHEN = names.W_NO_BREAK_HYPHEN
W_INSTR_TEXT = names.W_INSTRTEXT
W_FLD_CHAR = names.W_FLDCHAR
W_FLD_SIMPLE = names.W_FLDSIMPLE
W_DEL = names.W_DEL
W_MOVE_FROM = names.W_MOVEFROM
W_DEL_TEXT = names.W_DELTEXT
W_DRAWING = names.W_DRAWING
W_PICT = names.W_PICT
W_OBJECT = names.W_OBJECT
W_TXBX_CONTENT = names.W_TXBXCONTENT
W_SECTPR = names.W_SECTPR
W_TBL = names.W_TBL
W_R = names.W_R
W_SPACING = qn("w:spacing")
W_JC = qn("w:jc")
W_BEFORE = qn("w:before")
W_AFTER = qn("w:after")
W_BEFORE_LINES = qn("w:beforeLines")
W_AFTER_LINES = qn("w:afterLines")
W_BEFORE_AUTO = qn("w:beforeAutospacing")
W_AFTER_AUTO = qn("w:afterAutospacing")
W_LINE = qn("w:line")
W_LINE_RULE = qn("w:lineRule")
W_KEEP_NEXT = qn("w:keepNext")
W_IND = qn("w:ind")
W_FIRST_LINE = qn("w:firstLine")
W_B = qn("w:b")
W_BCS = qn("w:bCs")
W_I = qn("w:i")
W_ICS = qn("w:iCs")
W_RFONTS = qn("w:rFonts")
W_SZ = qn("w:sz")
W_SZCS = qn("w:szCs")
W_COLOR = qn("w:color")
W_ASCII = qn("w:ascii")
W_HANSI = qn("w:hAnsi")
W_CS = qn("w:cs")
W_EAST_ASIA = qn("w:eastAsia")
W_TBL_CAPTION = qn("w:tblCaption")
WP_INLINE = qn("wp:inline")
WP_ANCHOR = qn("wp:anchor")
WP_EXTENT = qn("wp:extent")
WP_DOCPR = qn("wp:docPr")
PIC_PIC = qn("pic:pic")
PIC_SPPR = qn("pic:spPr")
A_XFRM = qn("a:xfrm")
A_EXT = qn("a:ext")
XML_SPACE = names.XML + "space"

TEXT_NODE_SKIP_TAGS = frozenset(
    {
        W_PPR,
        W_P,
        W_TXBX_CONTENT,
        W_DRAWING,
        W_PICT,
        W_OBJECT,
        W_INSTR_TEXT,
        W_FLD_CHAR,
        W_DEL,
        W_MOVE_FROM,
        W_DEL_TEXT,
    }
)

NON_VISUAL_BODY_TAGS = frozenset(
    {
        names.W_BOOKMARK_START,
        names.W_BOOKMARK_END,
        qn("w:proofErr"),
        qn("w:commentRangeStart"),
        qn("w:commentRangeEnd"),
        qn("w:permStart"),
        qn("w:permEnd"),
    }
)

COVER_STYLE_PREFIX = "cover"


# ---------------------------------------------------------------------------
# Utilitas teks dan XML
# ---------------------------------------------------------------------------


def _body(package: DocumentPackage) -> etree._Element:
    try:
        return document_body(package)
    except ParagraphError as exc:
        raise CaptionError(str(exc), code="CAPTION-NO-BODY") from exc


def _set_text(node: etree._Element, text: str) -> None:
    node.text = text
    if text != text.strip():
        node.set(XML_SPACE, "preserve")


def _caption_text_nodes(paragraph: etree._Element) -> list[etree._Element]:
    """Node ``w:t`` milik paragraf ini, tanpa field/paragraf bersarang."""

    nodes: list[etree._Element] = []

    def walk(element: etree._Element) -> None:
        for child in element:
            tag = child.tag
            if tag == W_T:
                nodes.append(child)
            elif tag in TEXT_NODE_SKIP_TAGS:
                continue
            else:
                walk(child)

    walk(paragraph)
    return nodes


def _caption_text(paragraph: etree._Element) -> str:
    return "".join(node.text or "" for node in _caption_text_nodes(paragraph))


def _prefix_overlaps_field(
    match_end: int,
    ranges: Sequence[tuple[int, int]],
) -> bool:
    for start, end in ranges:
        if end <= start:
            continue
        if start < match_end and end > 0:
            return True
        if match_end == 0 and start == 0 and end > 0:
            return True
    return False


def caption_separator_pattern(separator: str) -> str:
    r"""Pola regex separator caption; setiap run whitespace menjadi ``\s+``."""

    parts: list[str] = []
    pending_space = False
    for char in separator:
        if char.isspace():
            pending_space = True
            continue
        if pending_space:
            parts.append(r"\s+")
            pending_space = False
        parts.append(re.escape(char))
    if pending_space:
        parts.append(r"\s+")
    return "".join(parts)


def _specs(specs: CaptionSpecs | None) -> CaptionSpecs:
    return CaptionSpecs() if specs is None else specs


_CAPTION_LABEL_BOUNDARY = r"(?![A-Za-z0-9_])"
_CAPTION_LABEL_DIGIT_BOUNDARY = r"(?![A-Za-z_])"
_CAPTION_NUMBER = r"(?P<number>(?>\d+(?:\.\d+)*))"
_CAPTION_NUMBER_TAIL = (
    _CAPTION_NUMBER + _CAPTION_LABEL_BOUNDARY + r"[.,:;!?)\]]*" + r"(?P<after>\s*)"
)


def _label_alternation(specs: CaptionSpecs) -> str:
    r"""Alternasi label dengan batas token eksplisit, bukan ``\b``.

    Label yang diikuti huruf, angka, atau underscore bukan label caption agar
    ``Gambar2`` tidak dibaca sebagai ``Gambar``.
    """

    labels = sorted(
        dict.fromkeys((specs.figure.label, specs.table.label)),
        key=len,
        reverse=True,
    )
    return "|".join(f"{re.escape(label)}{_CAPTION_LABEL_BOUNDARY}" for label in labels)


def caption_label_re(specs: CaptionSpecs | None = None) -> re.Pattern[str]:
    """Regex label caption di awal teks dengan batas token eksplisit."""

    return re.compile(
        rf"^\s*(?P<label>{_label_alternation(_specs(specs))})[ \t]*",
        re.IGNORECASE,
    )


@cache
def _compile_caption_prefix_pattern(
    labels: tuple[str, ...],
    separator: str,
    *,
    allow_digits: bool,
    suffix: str = "",
    label_boundary: str | None = None,
) -> re.Pattern[str]:
    """Pola tunggal prefix caption: label, separator, nomor, tanda baca, spasi.

    Aturan batas nomor dan konsumsi tanda baca hanya didefinisikan di sini.
    Pemanggil memilih label dan separator yang dikenal; jalur lain tidak
    menyalin aturan batas tersebut. ``suffix`` dipakai khusus label yang
    ditolak agar bentuk seperti ``Table2`` tetap terdeteksi, sedangkan
    ``label_boundary`` mengganti batas label default untuk kasus itu.
    """

    ordered = sorted(dict.fromkeys(labels), key=lambda value: (-len(value), value.casefold()))
    boundary = (
        label_boundary
        if label_boundary is not None
        else (_CAPTION_LABEL_DIGIT_BOUNDARY if allow_digits else _CAPTION_LABEL_BOUNDARY)
    )
    alternation = "|".join(f"{re.escape(value)}{boundary}{suffix}" for value in ordered)
    return re.compile(
        rf"^\s*(?P<label>{alternation})(?P<separator>{separator}){_CAPTION_NUMBER_TAIL}",
        re.IGNORECASE,
    )


def caption_prefix_re(specs: CaptionSpecs | None = None) -> re.Pattern[str]:
    """Regex ``label + separator + nomor`` dari ``CaptionSpec`` aktif."""

    resolved = _specs(specs)
    separators = dict.fromkeys(
        (
            caption_separator_pattern(resolved.figure.separator),
            caption_separator_pattern(resolved.table.separator),
        )
    )
    allow_digits = "" in (resolved.figure.separator, resolved.table.separator)
    return _compile_caption_prefix_pattern(
        (resolved.figure.label, resolved.table.label),
        "|".join(f"(?:{pattern})" for pattern in separators),
        allow_digits=allow_digits,
    )


# Label Inggris ini sengaja tidak didukung. Daftar hanya dipakai untuk
# mendeteksi prefix yang harus gagal keras; tidak dipakai untuk membaca nomor
# atau menulis caption. Jangan menambah label lama lain ke sini: label yang
# tidak dikenal harus tetap diperlakukan sebagai judul kecuali memang bentuk
# prefix yang sudah dihapus dukungannya.
_REJECTED_CAPTION_PREFIX_LABELS: tuple[str, ...] = ("Table", "Figure")


def _known_caption_labels(specs: CaptionSpecs | None = None) -> tuple[str, ...]:
    """Label yang dikenal untuk membaca prefix lama, terpanjang lebih dulu.

    Hanya label spec aktif dan label default pipeline (``FIGURE_CAPTION_SPEC``/
    ``TABLE_CAPTION_SPEC``). Tidak ada daftar label lama yang dipelihara.
    """

    resolved = _specs(specs)
    labels = dict.fromkeys(
        label
        for label in (
            resolved.figure.label,
            resolved.table.label,
            FIGURE_CAPTION_SPEC.label,
            TABLE_CAPTION_SPEC.label,
        )
        if label
    )
    return tuple(sorted(labels, key=lambda label: (-len(label), label.casefold())))


@cache
def _known_caption_label_pattern(labels: tuple[str, ...]) -> re.Pattern[str]:
    """Pola label-only untuk label dikenal, tanpa label yang ditolak."""

    alternation = "|".join(f"{re.escape(label)}{_CAPTION_LABEL_BOUNDARY}" for label in labels)
    return re.compile(rf"^\s*(?P<label>{alternation})[ \t]*", re.IGNORECASE)


def _is_known_prefix_label(prefix: CaptionPrefix, specs: CaptionSpecs) -> bool:
    """True bila label prefix termasuk label yang dikenal."""

    if prefix.label is None:
        return False
    known = frozenset(value.casefold() for value in _known_caption_labels(specs))
    return prefix.label.casefold() in known


def historical_caption_prefix_re(
    specs: CaptionSpecs | None = None,
) -> re.Pattern[str]:
    """Regex prefix lama: label dikenal + separator apa pun + nomor.

    Separator boleh kosong, spasi, atau tanda baca apa pun. Hanya label yang
    dikenal (spec aktif dan label default pipeline) yang dianggap prefix agar
    judul biasa yang memuat angka tidak terpotong. Label historis lain tidak
    dibaca sebagai prefix dan tidak ditulis ulang.
    """

    return _compile_caption_prefix_pattern(
        _known_caption_labels(specs),
        r"[\W_]*",
        allow_digits=True,
    )


def parse_caption_prefix(
    text: str,
    specs: CaptionSpecs | None = None,
) -> CaptionPrefix:
    """Baca prefix caption dengan satu aturan untuk seluruh jalur.

    Label dicocokkan dari gabungan label spec aktif, label default pipeline,
    dan label yang ditolak, terpanjang lebih dulu. Nomor tidak dianggap prefix
    bila karakter tepat setelahnya huruf, angka, atau underscore. Tanda baca
    apa pun setelah nomor dikonsumsi sebagai separator, lalu spasi
    dinormalisasi menjadi satu.
    """

    resolved = _specs(specs)
    separators = dict.fromkeys(
        (
            caption_separator_pattern(resolved.figure.separator),
            caption_separator_pattern(resolved.table.separator),
            r"[\W_]*",
        )
    )
    allow_digits = "" in (resolved.figure.separator, resolved.table.separator)
    known_labels = _known_caption_labels(resolved)
    pattern = _compile_caption_prefix_pattern(
        known_labels,
        "|".join(f"(?:{value})" for value in separators),
        allow_digits=allow_digits,
    )
    match = pattern.match(text)
    if match is None and not allow_digits:
        fallback = _compile_caption_prefix_pattern(
            known_labels,
            r"[\W_]*",
            allow_digits=True,
        )
        match = fallback.match(text)
    if match is None:
        rejected = _compile_caption_prefix_pattern(
            _REJECTED_CAPTION_PREFIX_LABELS,
            r"[\W_]*",
            allow_digits=True,
            suffix=r"[A-Za-z0-9_]*",
            label_boundary="",
        )
        match = rejected.match(text)
    if match is None:
        return CaptionPrefix(label=None, number=None, separator="", end=0)
    return CaptionPrefix(
        label=match.group("label"),
        number=match.group("number"),
        separator=" " if match.group("after") else "",
        end=match.end(),
    )


def _rejected_caption_prefix(
    text: str,
    specs: CaptionSpecs,
) -> tuple[str, str] | None:
    """Kembalikan ``(prefix, label)`` untuk label Inggris yang ditolak."""

    known = frozenset(value.casefold() for value in _known_caption_labels(specs))
    prefix = parse_caption_prefix(text, specs)
    if prefix.label is None or prefix.number is None:
        return None
    if prefix.label.casefold() in known:
        return None
    return text[: prefix.end].strip(), prefix.label


def caption_kind_from_text(
    text: str,
    specs: CaptionSpecs | None = None,
) -> CaptionKind | None:
    """Jenis caption dari label di awal ``text``, atau ``None``."""

    resolved = _specs(specs)
    match = caption_label_re(resolved).match(text)
    if match is None:
        return None
    matched = match.group("label").casefold()
    for kind in CaptionKind:
        if resolved.for_kind(kind).label.casefold() == matched:
            return kind
    return None


def caption_specs_from_format(format_value: object | None) -> CaptionSpecs:
    """Bangun ``CaptionSpecs`` dari ``format.captions`` (duck typed)."""

    captions = getattr(format_value, "captions", None)

    def spec(kind: CaptionKind) -> CaptionSpec:
        default = FIGURE_CAPTION_SPEC if kind is CaptionKind.FIGURE else TABLE_CAPTION_SPEC
        style = getattr(captions, kind.value, None)
        label = getattr(style, "label", None) if style is not None else None
        separator = getattr(style, "separator", None) if style is not None else None
        return CaptionSpec(
            label=str(label or default.label),
            separator=default.separator if separator is None else str(separator),
        )

    return CaptionSpecs(figure=spec(CaptionKind.FIGURE), table=spec(CaptionKind.TABLE))


def _prefix_end(text: str, specs: CaptionSpecs | None = None) -> int:
    resolved = _specs(specs)
    prefix = parse_caption_prefix(text, resolved)
    if prefix.number is not None and _is_known_prefix_label(prefix, resolved):
        return prefix.end
    match = _known_caption_label_pattern(_known_caption_labels(resolved)).match(text)
    return match.end() if match is not None else 0


def _caption_parts(
    text: str,
    specs: CaptionSpecs | None = None,
) -> tuple[str, str]:
    """Pisahkan caption menjadi ``(nomor, judul)`` tanpa prefix label."""

    resolved = _specs(specs)
    prefix = parse_caption_prefix(text, resolved)
    if prefix.number is not None and _is_known_prefix_label(prefix, resolved):
        return prefix.number, text[prefix.end :].strip()

    match = _known_caption_label_pattern(_known_caption_labels(resolved)).match(text)
    if match is not None:
        return "", text[match.end() :].strip()
    return "", text.strip()


def _replace_caption_prefix(
    paragraph: etree._Element,
    text: str,
    match_end: int,
    new_prefix: str,
) -> bool:
    """Hapus prefix lama dan sisipkan prefix baru tanpa merusak run/rPr."""

    nodes = _caption_text_nodes(paragraph)
    if not nodes:
        return False

    match_end = min(max(match_end, 0), len(text))
    offset = 0
    for node in nodes:
        node_text = node.text or ""
        start = offset
        end = start + len(node_text)
        if end <= match_end:
            if node_text:
                _set_text(node, "")
        elif start < match_end:
            _set_text(node, node_text[match_end - start :])
        else:
            break
        offset = end

    remaining = "".join(node.text or "" for node in nodes)
    insertion = new_prefix + (" " if remaining else "")
    first_text = nodes[0].text or ""
    _set_text(nodes[0], insertion + first_text)
    return True


def _caption_kind(
    style_id: str | None,
    text: str,
    specs: CaptionSpecs | None = None,
) -> CaptionKind | None:
    normalized = names.normalize_style_id(style_id)
    if normalized == "imagecaption":
        return CaptionKind.FIGURE
    if normalized == "tablecaption":
        return CaptionKind.TABLE
    if normalized == "caption":
        return caption_kind_from_text(text, specs)
    return None


def caption_style(kind: CaptionKind) -> str:
    """Nama style paragraf caption untuk jenis tertentu."""

    return "ImageCaption" if kind is CaptionKind.FIGURE else "TableCaption"


def is_caption_paragraph(
    paragraph: etree._Element,
    kind: CaptionKind | None = None,
    *,
    specs: CaptionSpecs | None = None,
) -> bool:
    """True bila paragraf adalah caption (opsional untuk jenis tertentu)."""

    if paragraph is None or paragraph.tag != W_P:
        return False
    style_id = paragraph_style_id(paragraph)
    if not names.is_caption_style(style_id):
        return False
    if kind is None:
        return True
    normalized = names.normalize_style_id(style_id)
    if normalized == names.normalize_style_id(caption_style(kind)):
        return True
    if normalized != "caption":
        return False
    return _caption_kind(style_id, _caption_text(paragraph), specs) is kind


def _caption_from(
    kind: CaptionKind,
    paragraph: etree._Element,
    anchor: etree._Element,
    specs: CaptionSpecs | None = None,
) -> Caption:
    number, title = _caption_parts(_caption_text(paragraph), specs)
    return Caption(
        kind=kind,
        paragraph=paragraph,
        anchor=anchor,
        number=number,
        text=title,
    )


# ---------------------------------------------------------------------------
# Format paragraf caption dan gambar
# ---------------------------------------------------------------------------


def _format_run(run: etree._Element, font: CaptionFontSpec) -> None:
    properties = ensure_rpr(run)

    fonts = get_or_add(properties, W_RFONTS, RPR_ORDER)
    for attribute in (W_ASCII, W_HANSI, W_CS, W_EAST_ASIA):
        fonts.set(attribute, font.family)

    for tag, enabled in (
        (W_B, font.bold),
        (W_BCS, font.bold),
        (W_I, font.italic),
        (W_ICS, font.italic),
    ):
        attribute = get_or_add(properties, tag, RPR_ORDER)
        attribute.set(W_VAL, "1" if enabled else "0")

    color = get_or_add(properties, W_COLOR, RPR_ORDER)
    color.set(W_VAL, font.color)

    for tag in (W_SZ, W_SZCS):
        size = get_or_add(properties, tag, RPR_ORDER)
        size.set(W_VAL, str(font.size_half_points))


def format_caption_paragraph(
    paragraph: etree._Element,
    kind: CaptionKind,
    spec: CaptionSpec | None = None,
) -> None:
    """Terapkan format caption final langsung pada paragraf dan run."""

    caption_spec = spec or (
        FIGURE_CAPTION_SPEC if kind is CaptionKind.FIGURE else TABLE_CAPTION_SPEC
    )
    font = caption_spec.font

    properties = ensure_ppr(paragraph)

    spacing = get_or_add(properties, W_SPACING, PPR_ORDER)
    spacing.set(W_BEFORE, str(font.space_before))
    spacing.set(W_AFTER, str(font.space_after))
    spacing.set(W_LINE, str(max(1, round(font.line_spacing * 240))))
    spacing.set(W_LINE_RULE, "auto")
    for attribute in (
        W_BEFORE_LINES,
        W_AFTER_LINES,
        W_BEFORE_AUTO,
        W_AFTER_AUTO,
    ):
        if spacing.get(attribute) is not None:
            spacing.set(attribute, "0")

    justification = get_or_add(properties, W_JC, PPR_ORDER)
    justification.set(W_VAL, caption_spec.alignment)

    if caption_spec.keep_next:
        keep_next = get_or_add(properties, W_KEEP_NEXT, PPR_ORDER)
        keep_next.attrib.pop(W_VAL, None)
    else:
        remove_direct_children(properties, W_KEEP_NEXT)

    for run in paragraph.iter(W_R):
        _format_run(run, font)


def _set_image_paragraph_properties(
    paragraph: etree._Element,
    spec: FigureLayoutSpec,
) -> None:
    properties = ensure_ppr(paragraph)

    spacing = get_or_add(properties, W_SPACING, PPR_ORDER)
    spacing.set(W_BEFORE, str(spec.space_before))
    spacing.set(W_AFTER, str(spec.space_after))
    for attribute in (
        W_BEFORE_LINES,
        W_AFTER_LINES,
        W_BEFORE_AUTO,
        W_AFTER_AUTO,
    ):
        if spacing.get(attribute) is not None:
            spacing.set(attribute, "0")

    justification = get_or_add(properties, W_JC, PPR_ORDER)
    justification.set(W_VAL, spec.image_alignment)

    indentation = get_or_add(properties, W_IND, PPR_ORDER)
    indentation.set(W_FIRST_LINE, str(spec.first_line_indent))


def _scale_extent(element: etree._Element, ratio: float) -> None:
    cx = int_attribute(element, "cx")
    cy = int_attribute(element, "cy")
    if cx is not None and cx > 0:
        element.set("cx", str(max(1, round(cx * ratio))))
    if cy is not None and cy > 0:
        element.set("cy", str(max(1, round(cy * ratio))))


def _clamp_container(container: etree._Element) -> bool:
    extent = container.find(WP_EXTENT)
    if extent is None:
        return False

    cx = int_attribute(extent, "cx")
    cy = int_attribute(extent, "cy")
    if cx is None or cx <= MAX_IMAGE_WIDTH_EMU:
        return False

    ratio = MAX_IMAGE_WIDTH_EMU / cx
    extent.set("cx", str(MAX_IMAGE_WIDTH_EMU))
    if cy is not None and cy > 0:
        extent.set("cy", str(max(1, round(cy * ratio))))

    for picture in container.findall(f".//{PIC_PIC}"):
        transform_extent = picture.find(f"{PIC_SPPR}/{A_XFRM}/{A_EXT}")
        if transform_extent is not None:
            _scale_extent(transform_extent, ratio)
    return True


def format_images(
    package: DocumentPackage,
    *,
    spec: FigureLayoutSpec | None = None,
) -> tuple[int, int]:
    """Rapikan paragraf gambar dan clamp lebar; kembalikan ``(jumlah, clamp)``."""

    layout = spec or FigureLayoutSpec()
    image_paragraphs = 0
    images_clamped = 0

    for paragraph in _body(package).iter(W_P):
        drawings = list(paragraph.iter(W_DRAWING))
        if not drawings:
            continue

        image_paragraphs += 1
        _set_image_paragraph_properties(paragraph, layout)

        for drawing in drawings:
            containers = list(drawing.findall(WP_INLINE))
            containers.extend(drawing.findall(WP_ANCHOR))
            for container in containers:
                if _clamp_container(container):
                    images_clamped += 1

    return image_paragraphs, images_clamped


def _style_is_cover(style_id: str | None) -> bool:
    return names.normalize_style_id(style_id).startswith(COVER_STYLE_PREFIX)


def front_matter_elements(
    package: DocumentPackage,
    *,
    body_titles: Sequence[str] = (),
    has_back_matter: bool = True,
) -> frozenset[etree._Element]:
    """Elemen sebelum heading bab body pertama.

    Stage caption memakai himpunan ini agar tabel/gambar front matter tidak
    diwajibkan caption, sama seperti validasi Markdown yang dimulai dari
    ``document.body_start``.

    Tanpa heading bab body (mis. dokumen tanpa Heading 1), tidak ada boundary
    yang dapat dipakai: himpunan kosong dan seluruh body tetap diperlakukan
    sebagai body. Ini mempertahankan perilaku lama dan memastikan tabel tanpa
    heading tidak lolos validasi caption secara diam-diam.
    """

    headings = iter_chapter_headings(
        package,
        body_titles=body_titles,
        has_back_matter=has_back_matter,
    )
    if not headings:
        return frozenset()

    boundary = headings[0].paragraph
    elements: set[etree._Element] = set()
    for element in _body(package).iter():
        if element is boundary:
            break
        elements.add(element)
    return frozenset(elements)


def _in_table(element: etree._Element) -> bool:
    return any(ancestor.tag == W_TBL for ancestor in element.iterancestors())


def iter_image_paragraphs(
    package: DocumentPackage,
) -> tuple[etree._Element, ...]:
    """Paragraf body bergambar yang wajib memiliki caption (kecuali cover).

    Gambar di dalam sel tabel sengaja dilewati: caption tabel menjadi konteks
    sel tersebut, dan alt text gambar dekoratif di sel tidak diwajibkan.
    """

    paragraphs: list[etree._Element] = []
    for paragraph in _body(package).iter(W_P):
        if not list(paragraph.iter(W_DRAWING)):
            continue
        if _in_table(paragraph):
            continue
        if _style_is_cover(paragraph_style_id(paragraph)):
            continue
        paragraphs.append(paragraph)
    return tuple(paragraphs)


def image_alt_text(paragraph: etree._Element) -> str:
    """Ambil alt text ``wp:docPr`` pertama yang tidak kosong."""

    for drawing in paragraph.iter(W_DRAWING):
        for doc_pr in drawing.iter(WP_DOCPR):
            for attribute in ("descr", "title"):
                value: str | None = doc_pr.get(attribute)
                if value and value.strip():
                    return value.strip()
    return ""


# ---------------------------------------------------------------------------
# Caption wajib
# ---------------------------------------------------------------------------


def _is_empty_layout_paragraph(paragraph: etree._Element) -> bool:
    """Paragraf kosong murni yang boleh dihapus untuk menutup jarak caption."""

    if paragraph.tag != W_P:
        return False
    if names.is_caption_style(paragraph_style_id(paragraph)):
        # Placeholder caption kosong harus diisi, bukan dihapus.
        return False
    if paragraph.find(f".//{W_SECTPR}") is not None:
        return False
    for tag in NON_VISUAL_BODY_TAGS:
        if paragraph.find(f".//{tag}") is not None:
            return False
    for tag in (
        W_DRAWING,
        W_PICT,
        W_OBJECT,
        W_FLD_SIMPLE,
        W_FLD_CHAR,
        W_INSTR_TEXT,
    ):
        if paragraph.find(f".//{tag}") is not None:
            return False
    for run in paragraph.iter(W_R):
        for child in run.iter():
            if child.tag in (W_TAB, W_PTAB, W_BR, W_CR, W_NO_BREAK_HYPHEN):
                return False
    return not _caption_text(paragraph).strip()


def _previous_meaningful_sibling(
    element: etree._Element,
) -> tuple[etree._Element | None, list[etree._Element]]:
    empties: list[etree._Element] = []
    sibling = element.getprevious()
    while sibling is not None:
        if sibling.tag in NON_VISUAL_BODY_TAGS:
            sibling = sibling.getprevious()
            continue
        if _is_empty_layout_paragraph(sibling):
            empties.append(sibling)
            sibling = sibling.getprevious()
            continue
        break
    return sibling, empties


def _next_meaningful_sibling(
    element: etree._Element,
) -> tuple[etree._Element | None, list[etree._Element]]:
    empties: list[etree._Element] = []
    sibling = element.getnext()
    while sibling is not None:
        if sibling.tag in NON_VISUAL_BODY_TAGS:
            sibling = sibling.getnext()
            continue
        if _is_empty_layout_paragraph(sibling):
            empties.append(sibling)
            sibling = sibling.getnext()
            continue
        break
    return sibling, empties


def _remove_elements(elements: Sequence[etree._Element]) -> None:
    for element in elements:
        parent = element.getparent()
        if parent is not None:
            parent.remove(element)


def table_caption_text(table: etree._Element) -> str:
    """Caption sumber Pandoc dari ``w:tblCaption``, atau string kosong."""

    table_properties = table.find(names.W_TBLPR)
    if table_properties is None:
        return ""
    caption = table_properties.find(W_TBL_CAPTION)
    if caption is None:
        return ""
    return (caption.get(W_VAL) or "").strip()


def _table_caption_candidate(
    table: etree._Element,
    specs: CaptionSpecs | None = None,
) -> tuple[etree._Element, list[etree._Element], str] | None:
    before, before_empties = _previous_meaningful_sibling(table)
    if is_caption_paragraph(before, CaptionKind.TABLE, specs=specs):
        assert before is not None
        return before, before_empties, "above"

    after, after_empties = _next_meaningful_sibling(table)
    if is_caption_paragraph(after, CaptionKind.TABLE, specs=specs):
        assert after is not None
        following, _ = _next_meaningful_sibling(after)
        # Caption yang langsung diikuti tabel lain lebih mungkin milik tabel
        # berikutnya, bukan caption bawah tabel ini.
        if following is None or following.tag != W_TBL:
            return after, after_empties, "below"
    return None


def _figure_caption_candidate(
    paragraph: etree._Element,
    specs: CaptionSpecs | None = None,
) -> tuple[etree._Element, list[etree._Element], str] | None:
    after, after_empties = _next_meaningful_sibling(paragraph)
    if is_caption_paragraph(after, CaptionKind.FIGURE, specs=specs):
        assert after is not None
        return after, after_empties, "below"

    before, before_empties = _previous_meaningful_sibling(paragraph)
    if is_caption_paragraph(before, CaptionKind.FIGURE, specs=specs):
        assert before is not None
        previous_object, _ = _previous_meaningful_sibling(before)
        belongs_to_previous_image = (
            previous_object is not None
            and previous_object.tag == W_P
            and bool(list(previous_object.iter(W_DRAWING)))
        )
        if not belongs_to_previous_image:
            return before, before_empties, "above"
    return None


def _fill_empty_caption(paragraph: etree._Element, text: str) -> bool:
    """Isi caption kosong tanpa menyentuh field/bookmark yang sudah ada."""

    if _caption_text(paragraph).strip():
        return False
    nodes = _caption_text_nodes(paragraph)
    if nodes:
        _set_text(nodes[0], text)
        for node in nodes[1:]:
            _set_text(node, "")
        return True

    make_run(paragraph, text=text)
    return True


def _make_caption_paragraph(kind: CaptionKind, text: str) -> etree._Element:
    paragraph = etree.Element(W_P)

    properties = etree.Element(W_PPR)
    style = etree.Element(W_PSTYLE)
    style.set(W_VAL, caption_style(kind))
    properties.append(style)
    paragraph.append(properties)

    make_run(paragraph, text=text)
    return paragraph


def find_caption(
    package: DocumentPackage,
    *,
    kind: CaptionKind,
    anchor: etree._Element,
    specs: CaptionSpecs | None = None,
) -> Caption | None:
    """Cari caption yang sudah menempel pada anchor, tanpa membuat baru."""

    if kind is CaptionKind.TABLE:
        candidate = _table_caption_candidate(anchor, specs)
    else:
        candidate = _figure_caption_candidate(anchor, specs)
    if candidate is None:
        return None
    paragraph, _, _ = candidate
    return _caption_from(kind, paragraph, anchor, specs)


def _caption_candidate(
    kind: CaptionKind,
    anchor: etree._Element,
    specs: CaptionSpecs | None = None,
) -> tuple[etree._Element, list[etree._Element], str] | None:
    if kind is CaptionKind.TABLE:
        if anchor.tag != W_TBL:
            raise CaptionError(
                "anchor caption tabel harus elemen w:tbl",
                code="CAPTION-ANCHOR",
            )
        if is_code_table(anchor):
            raise CaptionError(
                "tabel kode tidak boleh diberi caption tabel data",
                code="CAPTION-CODE-TABLE",
            )
        return _table_caption_candidate(anchor, specs)
    if anchor.tag != W_P:
        raise CaptionError(
            "anchor caption gambar harus paragraf bergambar",
            code="CAPTION-ANCHOR",
        )
    return _figure_caption_candidate(anchor, specs)


def _move_caption(
    kind: CaptionKind,
    anchor: etree._Element,
    paragraph: etree._Element,
    side: str,
) -> None:
    move = (kind is CaptionKind.TABLE and side == "below") or (
        kind is CaptionKind.FIGURE and side == "above"
    )
    if not move:
        return
    parent = paragraph.getparent()
    if parent is not None:
        parent.remove(paragraph)
    if kind is CaptionKind.TABLE:
        anchor.addprevious(paragraph)
    else:
        anchor.addnext(paragraph)


def ensure_caption(
    package: DocumentPackage,
    *,
    kind: CaptionKind,
    anchor: etree._Element,
    text: str,
    specs: CaptionSpecs | None = None,
) -> Caption:
    """Pastikan anchor memiliki caption; pakai teks sumber bila masih kosong."""

    source = (text or "").strip()
    candidate = _caption_candidate(kind, anchor, specs)

    if candidate is not None:
        paragraph, empties, side = candidate
        if not _caption_text(paragraph).strip() and source:
            _fill_empty_caption(paragraph, source)
        if not _caption_text(paragraph).strip():
            raise CaptionError(
                "caption kosong dan tidak ada teks sumber",
                code="CAPTION-MISSING",
            )
        _remove_elements(empties)
        _move_caption(kind, anchor, paragraph, side)
        return _caption_from(kind, paragraph, anchor, specs)

    if not source:
        raise CaptionError(
            "tidak ada caption dan tidak ada teks sumber",
            code="CAPTION-MISSING",
        )

    paragraph = _make_caption_paragraph(kind, source)
    if kind is CaptionKind.TABLE:
        anchor.addprevious(paragraph)
    else:
        anchor.addnext(paragraph)
    return _caption_from(kind, paragraph, anchor, specs)


# ---------------------------------------------------------------------------
# Nomor dan iterasi caption
# ---------------------------------------------------------------------------


def _anchor_for_caption(
    kind: CaptionKind,
    caption: etree._Element,
) -> etree._Element | None:
    """Temukan tabel/gambar yang menjadi anchor paragraf caption."""

    if kind is CaptionKind.TABLE:
        after, _ = _next_meaningful_sibling(caption)
        if after is not None and after.tag == W_TBL:
            return after
        before, _ = _previous_meaningful_sibling(caption)
        if before is not None and before.tag == W_TBL:
            return before
        return None

    before, _ = _previous_meaningful_sibling(caption)
    if before is not None and before.tag == W_P and bool(list(before.iter(W_DRAWING))):
        return before
    after, _ = _next_meaningful_sibling(caption)
    if after is not None and after.tag == W_P and bool(list(after.iter(W_DRAWING))):
        return after
    return None


def iter_captions(
    package: DocumentPackage,
    specs: CaptionSpecs | None = None,
) -> tuple[Caption, ...]:
    """Iterasi caption body beserta anchor dan nomor yang terbaca."""

    captions: list[Caption] = []
    for paragraph in _body(package).iter(W_P):
        text = _caption_text(paragraph)
        kind = _caption_kind(paragraph_style_id(paragraph), text, specs)
        if kind is None or not text.strip():
            continue
        anchor = _anchor_for_caption(kind, paragraph)
        if anchor is None:
            continue
        captions.append(_caption_from(kind, paragraph, anchor, specs))
    return tuple(captions)


def set_caption(
    package: DocumentPackage,
    caption: Caption,
    *,
    text: str,
    number: str,
    spec: CaptionSpecs | None = None,
) -> None:
    """Tulis ulang caption menjadi ``label nomor judul``."""

    specs = spec or CaptionSpecs()
    caption_spec = specs.for_kind(caption.kind)
    label = caption_spec.label
    separator = caption_spec.separator
    prefix = f"{label}{separator}{number}" if number else label
    desired = f"{prefix} {text}".strip()

    paragraph = caption.paragraph
    current = _caption_text(paragraph)
    match_end = _prefix_end(current, specs)
    if _prefix_overlaps_field(match_end, field_text_ranges(paragraph)):
        raise CaptionError(
            "caption memuat field pada prefix; field dibiarkan utuh",
            code="CAPTION-FIELD",
        )

    if current.strip() == desired:
        return

    nodes = _caption_text_nodes(paragraph)
    if not nodes:
        make_run(paragraph, text=desired)
        return
    _set_text(nodes[0], desired)
    for node in nodes[1:]:
        _set_text(node, "")


def _heading_chapter(
    paragraph: etree._Element,
    report: CaptionReport,
    counters: dict[CaptionKind, int],
    roles: Mapping[etree._Element, ChapterRole],
) -> int | None:
    report.heading1_count += 1
    if roles.get(paragraph) != "body":
        return None
    report.chapter_headings += 1
    chapter = report.chapter_headings
    counters[CaptionKind.FIGURE] = 0
    counters[CaptionKind.TABLE] = 0
    return chapter


def _raise_rejected_caption_prefix(
    text: str,
    specs: CaptionSpecs,
) -> None:
    """Gagal keras bila caption memakai label Inggris yang tidak didukung."""

    rejected = _rejected_caption_prefix(text, specs)
    if rejected is None:
        return
    prefix, label = rejected
    known = ", ".join(_known_caption_labels(specs))
    raise CaptionError(
        f"prefix caption tidak dikenal: '{prefix}' (label '{label}'); label yang dikenal: {known}",
        code="CAPTION-PREFIX-UNKNOWN",
    )


def _number_caption(
    paragraph: etree._Element,
    style_id: str | None,
    *,
    current_chapter: int | None,
    counters: dict[CaptionKind, int],
    specs: CaptionSpecs,
    report: CaptionReport,
) -> None:
    text = _caption_text(paragraph)
    kind = _caption_kind(style_id, text, specs)
    if kind is None or not text.strip():
        return

    caption_spec = specs.for_kind(kind)
    format_caption_paragraph(paragraph, kind, caption_spec)

    if current_chapter is None:
        report.skipped_no_chapter += 1
        return

    counters[kind] += 1
    number = f"{current_chapter}.{counters[kind]}"
    prefix = f"{caption_spec.label}{caption_spec.separator}{number}"
    match_end = _prefix_end(text, specs)
    if _prefix_overlaps_field(match_end, field_text_ranges(paragraph)):
        report.skipped_field += 1
        return
    if not _replace_caption_prefix(paragraph, text, match_end, prefix):
        return

    if kind is CaptionKind.FIGURE:
        report.image_captions += 1
    else:
        report.table_captions += 1


def renumber_captions(
    package: DocumentPackage,
    *,
    spec: CaptionSpecs | None = None,
    body_titles: Sequence[str] = (),
    has_back_matter: bool = True,
    front_matter: Collection[etree._Element] | None = None,
) -> CaptionReport:
    """Beri nomor caption per bab.

    Caption di front matter tidak divalidasi dan tidak diberi nomor. Seluruh
    caption body, termasuk dokumen tanpa Heading 1, diperiksa prefix Inggris
    yang ditolak.
    """

    specs = spec or CaptionSpecs()
    report = CaptionReport()
    current_chapter: int | None = None
    counters = {CaptionKind.FIGURE: 0, CaptionKind.TABLE: 0}
    roles = classify_chapters(
        package,
        body_titles=body_titles,
        has_back_matter=has_back_matter,
    )
    skip_front_matter = (
        front_matter
        if front_matter is not None
        else front_matter_elements(
            package,
            body_titles=body_titles,
            has_back_matter=has_back_matter,
        )
    )

    for paragraph in _body(package).iter(W_P):
        style_id = paragraph_style_id(paragraph)
        if is_chapter_heading(style_id):
            chapter = _heading_chapter(paragraph, report, counters, roles)
            if chapter is not None:
                current_chapter = chapter
            continue

        if names.is_caption_style(style_id) and paragraph not in skip_front_matter:
            _raise_rejected_caption_prefix(_caption_text(paragraph), specs)

        _number_caption(
            paragraph,
            style_id,
            current_chapter=current_chapter,
            counters=counters,
            specs=specs,
            report=report,
        )

    return report


__all__ = [
    "FIGURE_CAPTION_SPEC",
    "MAX_IMAGE_WIDTH_EMU",
    "TABLE_CAPTION_SPEC",
    "Caption",
    "CaptionError",
    "CaptionFontSpec",
    "CaptionKind",
    "CaptionPrefix",
    "CaptionReport",
    "CaptionSpec",
    "CaptionSpecs",
    "FigureLayoutSpec",
    "caption_kind_from_text",
    "caption_label_re",
    "caption_prefix_re",
    "caption_separator_pattern",
    "caption_specs_from_format",
    "caption_style",
    "ensure_caption",
    "find_caption",
    "format_caption_paragraph",
    "format_images",
    "front_matter_elements",
    "historical_caption_prefix_re",
    "image_alt_text",
    "is_caption_paragraph",
    "iter_captions",
    "iter_image_paragraphs",
    "parse_caption_prefix",
    "renumber_captions",
    "set_caption",
    "table_caption_text",
]
