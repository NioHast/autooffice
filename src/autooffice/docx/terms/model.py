"""Model paragraf, penanda, style, dan pencocokan istilah.

Modul ini bergantung pada :mod:`autooffice.docx.terms.glossary` dan helper DOCX
kanonis. Modul ini tidak boleh mengimpor ``apply`` atau ``verify`` agar arah
dependensi tetap satu arah.

Referensi: https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing?view=openxml-3.0.1
"""

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from lxml import etree

from ..markdown.fences import find_marker_spans, inline_code_text, masked_lines
from ..package import DOCUMENT_PART, names, paragraphs
from ..package.fields import FieldMarkerKind, field_marker_kind, iter_field_markers
from ..package.names import (
    STYLE_BIBLIOGRAPHY,
    STYLE_FOREIGN_TERM,
    STYLE_REVIEW_TERM,
    STYLE_TOC_HEADING,
    W_BODY,
    W_BR,
    W_CR,
    W_HYPERLINK,
    W_INSTRTEXT,
    W_NO_BREAK_HYPHEN,
    W_R,
    W_RPR,
    W_RSTYLE,
    W_T,
    W_TAB,
    W_TC,
    W_VAL,
    W,
)
from ..package.tables import is_code_paragraph
from ..package.xml import is_on, iter_paragraphs, qn
from .glossary import Glossary, GlossaryEntry, TermsError

W_BASEDON = W + "basedOn"
W_FOOTNOTE = qn("w:footnote")
W_I = W + "i"
W_ID = qn("w:id")
W_LANG = W + "lang"
W_STYLE = W + "style"
W_STYLE_ID = W + "styleId"
W_SOFT_HYPHEN = qn("w:softHyphen")

_PROTECTED_URL_RE = re.compile(
    r"(?i)\b(?:https?://|ftp://|mailto:|www\.)[^\s<>\"']+"
    r"|\bdoi:\s*10\.\d{4,9}/\S+"
    r"|\b10\.\d{4,9}/\S+"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
)
_YEAR_RE = re.compile(r"(?<!\d)(?:1[89]\d{2}|20\d{2})[a-z]?(?!\d)", re.IGNORECASE)
_CITATION_WORD_RE = re.compile(r"(?i)\b(?:et\s+al|dkk|ibid|op\.?\s*cit|n\.d)\.?")
_BRACKET_CITATION_RE = re.compile(r"\[\s*\d+(?:\s*[,;\u2013-]\s*\d+)*\s*\]")
_MARKER_SPAN_RE = re.compile(r"\{\{\?[^\n]*?\?\}\}")
_WORD_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*")

FOREIGN_TERM_STYLE = STYLE_FOREIGN_TERM
REVIEW_TERM_STYLE = STYLE_REVIEW_TERM
BIBLIOGRAPHY_STYLE = STYLE_BIBLIOGRAPHY
FOOTNOTES_PART = "word/footnotes.xml"
BARRIER = "\ufffc"
MARKER_PREFIX = "{{?"
MARKER_SUFFIX = "?}}"


class MarkerError(TermsError):
    """Penanda ``{{?…?}}`` kosong atau rusak."""

    default_code = "TERMS-MARKER"


@dataclass(frozen=True)
class TermMatch:
    start: int
    end: int
    entry: GlossaryEntry


def match_terms(text: str, glossary: Glossary) -> tuple[TermMatch, ...]:
    """Pilih match terpanjang yang tidak bertumpang tindih."""

    candidates: list[TermMatch] = []
    for entry in glossary.entries.values():
        for match in entry.pattern.finditer(text):
            candidates.append(TermMatch(match.start(), match.end(), entry))

    candidates.sort(
        key=lambda item: (
            -(item.end - item.start),
            item.start,
            item.entry.term.casefold(),
        )
    )

    occupied = bytearray(len(text))
    selected: list[TermMatch] = []
    for candidate in candidates:
        if any(occupied[candidate.start : candidate.end]):
            continue
        occupied[candidate.start : candidate.end] = b"\x01" * (candidate.end - candidate.start)
        selected.append(candidate)

    selected.sort(key=lambda item: item.start)
    return tuple(selected)


def _is_uppercase_abbreviation(content: str) -> bool:
    tokens = _WORD_TOKEN_RE.findall(content)
    return bool(tokens) and all(token.isupper() for token in tokens)


def _is_protected_parenthetical(content: str) -> bool:
    stripped = content.strip()
    if not stripped:
        return False
    if _YEAR_RE.search(stripped):
        return True
    if _CITATION_WORD_RE.search(stripped):
        return True
    if _PROTECTED_URL_RE.search(stripped):
        return True
    return _is_uppercase_abbreviation(stripped)


def _parenthetical_spans(text: str) -> list[tuple[int, int]]:
    stack: list[int] = []
    spans: list[tuple[int, int]] = []
    for index, character in enumerate(text):
        if character == "(":
            stack.append(index)
        elif character == ")" and stack:
            start = stack.pop()
            if _is_protected_parenthetical(text[start + 1 : index]):
                spans.append((start, index + 1))
    return spans


def protected_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Rentang teks yang tidak boleh diberi style istilah.

    Rentang mencakup URL, surel, sitasi dalam kurung, sitasi numerik dalam
    kurung siku, singkatan dalam kurung, dan penanda ``{{?…?}}``.
    """

    spans: list[tuple[int, int]] = []
    spans.extend((match.start(), match.end()) for match in _PROTECTED_URL_RE.finditer(text))
    spans.extend((match.start(), match.end()) for match in _BRACKET_CITATION_RE.finditer(text))
    spans.extend((match.start(), match.end()) for match in _MARKER_SPAN_RE.finditer(text))
    spans.extend(_parenthetical_spans(text))
    return tuple(spans)


def _overlaps(first: tuple[int, int], second: tuple[int, int]) -> bool:
    return first[0] < second[1] and second[0] < first[1]


def match_prose_terms(text: str, glossary: Glossary) -> tuple[TermMatch, ...]:
    """Match istilah yang berada di luar rentang terlindungi."""

    protected = protected_spans(text)
    return tuple(
        match
        for match in match_terms(text, glossary)
        if not any(_overlaps((match.start, match.end), span) for span in protected)
    )


# ---------------------------------------------------------------------------
# Penanda
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Marker:
    start: int
    end: int
    content: str

    @property
    def content_start(self) -> int:
        return self.start + len(MARKER_PREFIX)

    @property
    def content_end(self) -> int:
        return self.end - len(MARKER_SUFFIX)

    @property
    def raw(self) -> str:
        return f"{MARKER_PREFIX}{self.content}{MARKER_SUFFIX}"


def iter_markers(text: str) -> Iterator[Marker]:
    """Satu-satunya parser penanda ``{{?…?}}``."""

    spans = find_marker_spans(text)
    markers: list[Marker] = []

    for start, end in spans:
        content = text[start + len(MARKER_PREFIX) : end - len(MARKER_SUFFIX)]
        if not content.strip():
            raise MarkerError("Penanda {{?…?}} kosong tidak diperbolehkan.")
        markers.append(Marker(start, end, content))

    def inside_valid(position: int) -> bool:
        return any(start <= position < end for start, end in spans)

    position = 0
    while True:
        start = text.find(MARKER_PREFIX, position)
        if start == -1:
            break
        if inside_valid(start):
            position = start + 1
            continue
        if text.startswith("{{??}}", start):
            raise MarkerError("Penanda {{??}} kosong tidak diperbolehkan.")
        snippet = text[start : start + 40].splitlines()[0]
        raise MarkerError(
            f"Penanda tidak valid atau tidak ditutup: {snippet!r}. "
            "Gunakan {{?…?}}; isi marker tidak boleh memuat newline."
        )

    for match in re.finditer(r"\?\?\}\}", text):
        if not inside_valid(match.start()):
            raise MarkerError("Penanda '??}}' kosong tidak diperbolehkan. Gunakan {{?istilah?}}.")

    yield from markers


def unique_terms(terms: Sequence[str]) -> list[str]:
    """Deduplikasi casefold dengan urutan kemunculan pertama."""

    result: list[str] = []
    seen: set[str] = set()
    for term in terms:
        text = term.strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def write_review_file(path: str | Path, terms: Sequence[str]) -> Path:
    """Tulis daftar review deterministik (UTF-8, LF, tanpa timestamp)."""

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    unique = unique_terms(terms)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        if unique:
            handle.write("\n".join(unique) + "\n")
    return output


def collect_markdown_terms(text: str) -> tuple[str, ...]:
    """Validasi penanda Markdown di luar kode dan kembalikan istilahnya.

    ``masked_lines`` menyamarkan blok kode dan inline code di luar marker,
    tetapi mempertahankan code span di dalam marker yang valid.
    """

    masked = "\n".join(masked_lines(text, preserve_marker_code=True))
    return tuple(
        unique_terms([inline_code_text(marker.content) for marker in iter_markers(masked)])
    )


def marker_review_text(model: ParagraphModel, marker: Marker) -> str:
    """Teks review penanda dengan isi inline code dikembalikan sebagai teks."""

    pieces: list[str] = []
    for position in range(marker.content_start, marker.content_end):
        code_text = model.code_texts.get(position)
        if code_text is not None:
            pieces.append(code_text)
            continue
        value = model.text[position]
        if value != BARRIER:
            pieces.append(value)
    return "".join(pieces).strip()


# ---------------------------------------------------------------------------
# Model paragraf
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TextChar:
    run: etree._Element
    text_node: etree._Element
    offset: int


@dataclass
class ParagraphModel:
    element: etree._Element
    text: str
    chars: list[TextChar | None]
    ignored_texts: list[str] = field(default_factory=list)
    code_texts: dict[int, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ParagraphEntry:
    """Satu paragraf target beserta posisi dan statusnya di package."""

    part: str
    number: int
    paragraph: etree._Element
    relations: Mapping[str, object]
    skipped: bool
    code: bool
    non_body: bool

    @property
    def label(self) -> str:
        if self.part == DOCUMENT_PART:
            return f"Paragraf {self.number}"
        footnote_id = _footnote_id(self.paragraph)
        if footnote_id is None:
            return f"Catatan kaki {self.number}"
        return f"Catatan kaki {footnote_id}"


def _footnote_id(paragraph: etree._Element) -> str | None:
    """Nilai ``w:id`` milik elemen ``w:footnote`` induk paragraf."""

    parent = paragraph.getparent()
    while parent is not None:
        if parent.tag == W_FOOTNOTE:
            return cast("str | None", parent.get(W_ID))
        parent = parent.getparent()
    return None


def _relation_index(
    package: object,
    part: str = DOCUMENT_PART,
) -> dict[str, object]:
    relationships = getattr(package, "relationships", None)
    if not callable(relationships):
        return {}
    return {relationship.rel_id: relationship for relationship in relationships(part)}


def _is_external_hyperlink(
    element: etree._Element,
    relations: Mapping[str, object],
) -> bool:
    rel_id = element.get(qn("r:id"))
    if not rel_id:
        return False
    relation = relations.get(rel_id)
    if relation is None:
        return True
    return getattr(relation, "target_mode", None) == "External"


def _text_of_ignored(element: etree._Element) -> str:
    pieces: list[str] = []
    for node in element.iter():
        if node.tag == W_T or node.tag == W_INSTRTEXT:
            pieces.append(node.text or "")
        elif node.tag == W_TAB:
            pieces.append("\t")
        elif node.tag in (W_BR, W_CR):
            pieces.append("\n")
    return "".join(pieces)


def _is_inline_code_run(
    run: etree._Element,
    detect_styles: Sequence[str] | None,
) -> bool:
    """True bila run memakai style karakter kode, minimal ``VerbatimChar``."""

    rpr = run.find(W_RPR)
    if rpr is None:
        return False
    rstyle = rpr.find(W_RSTYLE)
    if rstyle is None:
        return False
    style_id = rstyle.get(W_VAL)
    if names.is_code_style(style_id):
        return True
    if detect_styles is None:
        return False
    normalized = names.normalize_style_id(style_id)
    return any(normalized == names.normalize_style_id(name) for name in detect_styles)


def build_paragraph_model(
    paragraph: etree._Element,
    relations: Mapping[str, object],
    *,
    detect_styles: Sequence[str] | None = None,
) -> ParagraphModel:
    """Ambil teks paragraf beserta peta balik ke setiap ``w:t``.

    Run dengan style karakter kode menjadi barrier yang tidak dapat dicocokkan
    atau diubah oleh transformasi istilah.
    """

    parts: list[str] = []
    chars: list[TextChar | None] = []
    ignored_texts: list[str] = []
    code_texts: dict[int, str] = {}
    field_text: list[str] = []
    field_depth = 0
    marker_elements = tuple(iter_field_markers(paragraph))
    markers = {id(marker): field_marker_kind(marker) for marker in marker_elements}
    marker_ids = set(markers)

    def append_barrier(code_text: str | None = None) -> None:
        if code_text is not None:
            code_texts[len(parts)] = code_text
        parts.append(BARRIER)
        chars.append(None)

    def append_unmapped(text: str) -> None:
        parts.append(text)
        chars.extend([None] * len(text))

    def flush_field_text() -> None:
        if field_text:
            ignored_texts.append("".join(field_text))
            field_text.clear()

    def walk(element: etree._Element, current_run: etree._Element | None = None) -> None:
        """Telusuri paragraf dan isi ``parts``/``chars`` beserta peta baliknya.

        Teks field dan hyperlink eksternal dicatat terpisah sebagai barrier;
        karakter di dalam ``w:t`` memetakan ke run dan offset aslinya.
        """

        nonlocal field_depth

        for child in element:
            tag = child.tag
            if tag == W_RPR:
                continue

            if id(child) in marker_ids:
                marker_kind = markers[id(child)]
                if marker_kind is FieldMarkerKind.BEGIN:
                    if field_depth == 0:
                        append_barrier()
                    field_depth += 1
                elif marker_kind is FieldMarkerKind.END and field_depth > 0:
                    field_depth -= 1
                    if field_depth == 0:
                        flush_field_text()
                elif marker_kind is FieldMarkerKind.INSTRUCTION:
                    text = child.text or ""
                    if field_depth > 0:
                        field_text.append(text)
                    else:
                        ignored_texts.append(text)
                        append_barrier()
                elif marker_kind is FieldMarkerKind.SIMPLE:
                    text = _text_of_ignored(child)
                    if field_depth > 0:
                        field_text.append(text)
                    else:
                        ignored_texts.append(text)
                    append_barrier()
                continue

            if tag == W_HYPERLINK and _is_external_hyperlink(child, relations):
                text = _text_of_ignored(child)
                if field_depth > 0:
                    field_text.append(text)
                else:
                    ignored_texts.append(text)
                append_barrier()
                continue

            if tag == W_T:
                text = child.text or ""
                if field_depth > 0:
                    field_text.append(text)
                    append_barrier()
                    continue
                if current_run is None:
                    append_barrier()
                    continue
                for offset, character in enumerate(text):
                    parts.append(character)
                    chars.append(TextChar(current_run, child, offset))
                continue

            if tag == W_TAB:
                if field_depth > 0:
                    field_text.append("\t")
                append_unmapped("\t")
                continue
            if tag in (W_BR, W_CR):
                if field_depth > 0:
                    field_text.append("\n")
                append_unmapped("\n")
                continue
            if tag in (W_NO_BREAK_HYPHEN, W_SOFT_HYPHEN):
                append_barrier()
                continue

            if tag == W_R:
                if _is_inline_code_run(child, detect_styles):
                    append_barrier(_text_of_ignored(child))
                    continue
                walk(child, child)
                continue

            walk(child, current_run)

    walk(paragraph)
    flush_field_text()
    return ParagraphModel(
        element=paragraph,
        text="".join(parts),
        chars=chars,
        ignored_texts=ignored_texts,
        code_texts=code_texts,
    )


def iter_ignored_markers(model: ParagraphModel) -> Iterator[Marker]:
    for ignored_text in model.ignored_texts:
        yield from iter_markers(ignored_text)


def _is_table_cell(paragraph: etree._Element) -> bool:
    parent = paragraph.getparent()
    while parent is not None:
        if parent.tag == W_TC:
            return True
        if parent.tag == W_BODY:
            return False
        parent = parent.getparent()
    return False


def _is_non_body_paragraph(paragraph: etree._Element, style_id: str | None) -> bool:
    """True untuk heading, caption, sampul, TOC, dan isi sel tabel."""

    if names.is_heading_style(style_id):
        return True
    if names.is_caption_style(style_id):
        return True
    if names.is_cover_style(style_id):
        return True
    normalized = names.normalize_style_id(style_id)
    if normalized == names.normalize_style_id(STYLE_TOC_HEADING) or normalized.startswith("toc"):
        return True
    return _is_table_cell(paragraph)


def _target_parts(package: object) -> tuple[str, ...]:
    """Part yang memuat paragraf istilah: body dan catatan kaki."""

    parts = [DOCUMENT_PART]
    has_part = getattr(package, "has_part", None)
    if callable(has_part) and has_part(FOOTNOTES_PART):
        parts.append(FOOTNOTES_PART)
    return tuple(parts)


def _iter_all_paragraphs(
    package: object,
    *,
    detect_styles: Sequence[str] | None = None,
) -> Iterator[ParagraphEntry]:
    """Iterasi paragraf body dan catatan kaki beserta statusnya.

    Setiap part memakai nomor paragraf sendiri. Pemanggil tetap menerima
    paragraf kode agar nomor paragraf yang dipakai pesan error menunjuk posisi
    asli di part tersebut.
    """

    for part in _target_parts(package):
        root = package.xml(part)  # type: ignore[attr-defined]
        relations = _relation_index(package, part)
        for number, paragraph in enumerate(iter_paragraphs(root), start=1):
            style_id = paragraphs.paragraph_style_id(paragraph)
            skipped = style_id == BIBLIOGRAPHY_STYLE
            code = is_code_paragraph(paragraph, detect_styles)
            non_body = _is_non_body_paragraph(paragraph, style_id)
            yield ParagraphEntry(
                part=part,
                number=number,
                paragraph=paragraph,
                relations=relations,
                skipped=skipped,
                code=code,
                non_body=non_body,
            )


def iter_document_paragraphs(
    package: object,
    *,
    detect_styles: Sequence[str] | None = None,
) -> Iterator[tuple[etree._Element, Mapping[str, object]]]:
    """Paragraf prosa yang dapat diproses; kode dan non-body dilewati."""

    for entry in _iter_all_paragraphs(package, detect_styles=detect_styles):
        if entry.skipped or entry.code or entry.non_body:
            continue
        yield entry.paragraph, entry.relations


# ---------------------------------------------------------------------------
# Resolver style terpadu (dipakai terms dan audit)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StyleResolution:
    """Nilai efektif satu style setelah rantai ``w:basedOn``."""

    italic: bool | None = None
    lang: str | None = None
    bold: bool | None = None
    style_id: str | None = None


class StyleResolver:
    """Resolve italic/lang efektif dari direct formatting dan style chain."""

    def __init__(self, package: object) -> None:
        root = package.xml("word/styles.xml")  # type: ignore[attr-defined]
        self.styles = {
            style.get(W_STYLE_ID): style for style in root.findall(W_STYLE) if style.get(W_STYLE_ID)
        }

    def _chain(self, style_id: str | None) -> Iterator[etree._Element]:
        seen: set[str] = set()
        current = style_id
        while current and current not in seen:
            seen.add(current)
            style = self.styles.get(current)
            if style is None:
                return
            yield style
            based_on = style.find(W_BASEDON)
            current = based_on.get(W_VAL) if based_on is not None else None

    def resolve(self, style_id: str | None) -> StyleResolution:
        italic: bool | None = None
        lang: str | None = None
        bold: bool | None = None
        for style in self._chain(style_id):
            rpr = style.find(W_RPR)
            if rpr is None:
                continue
            if italic is None:
                node = rpr.find(W_I)
                if node is not None:
                    italic = is_on(node)
            if lang is None:
                node = rpr.find(W_LANG)
                if node is not None and node.get(W_VAL):
                    lang = node.get(W_VAL)
            if bold is None:
                node = rpr.find(W + "b")
                if node is not None:
                    bold = is_on(node)
            if italic is not None and lang is not None and bold is not None:
                break
        if italic is None and style_id == FOREIGN_TERM_STYLE:
            italic = True
        return StyleResolution(
            italic=italic,
            lang=lang,
            bold=bold,
            style_id=style_id,
        )

    @staticmethod
    def _direct_rpr(run: etree._Element) -> etree._Element | None:
        return run.find(W_RPR)

    def effective_italic(
        self,
        run: etree._Element,
        paragraph: etree._Element | None = None,
    ) -> bool:
        rpr = self._direct_rpr(run)
        if rpr is not None:
            italic = rpr.find(W_I)
            if italic is not None:
                return is_on(italic)
        resolution = self.resolve(direct_style_id(run))
        if resolution.italic is not None:
            return resolution.italic
        if paragraph is not None:
            styled = self.resolve(paragraphs.paragraph_style_id(paragraph))
            if styled.italic is not None:
                return styled.italic
        return False

    def effective_lang(
        self,
        run: etree._Element,
        paragraph: etree._Element | None = None,
    ) -> str | None:
        rpr = self._direct_rpr(run)
        if rpr is not None:
            lang = rpr.find(W_LANG)
            if lang is not None and lang.get(W_VAL):
                return cast("str | None", lang.get(W_VAL))
        resolution = self.resolve(direct_style_id(run))
        if resolution.lang is not None:
            return resolution.lang
        if paragraph is not None:
            return self.resolve(paragraphs.paragraph_style_id(paragraph)).lang
        return None

    def effective(
        self,
        run: etree._Element,
        paragraph: etree._Element | None = None,
    ) -> bool:
        """Kompatibilitas audit: italic efektif sebagai boolean."""

        return self.effective_italic(run, paragraph)


def resolve_style(package: object, style_id: str) -> StyleResolution:
    """API kontrak untuk audit dan tes."""

    return StyleResolver(package).resolve(style_id)


def direct_style_id(run: etree._Element) -> str | None:
    rpr = run.find(W_RPR)
    if rpr is None:
        return None
    rstyle = rpr.find(W_RSTYLE)
    if rstyle is None:
        return None
    return cast("str | None", rstyle.get(W_VAL))


def direct_italic(run: etree._Element) -> bool:
    rpr = run.find(W_RPR)
    if rpr is None:
        return False
    italic = rpr.find(W_I)
    return italic is not None and is_on(italic)


def direct_en_us(run: etree._Element) -> bool:
    rpr = run.find(W_RPR)
    if rpr is None:
        return False
    lang = rpr.find(W_LANG)
    if lang is None:
        return False
    value = lang.get(W_VAL)
    return bool(value and value.casefold() == "en-us")


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReviewItem:
    text: str
    paragraph: str


def styled_spans(model: ParagraphModel, style: str) -> list[str]:
    """Ambil teks berurutan per run yang memakai ``style`` langsung."""

    spans: list[str] = []
    index = 0
    while index < len(model.text):
        char = model.chars[index]
        if char is None or direct_style_id(char.run) != style:
            index += 1
            continue
        end = index + 1
        while end < len(model.text):
            next_char = model.chars[end]
            if next_char is None or direct_style_id(next_char.run) != style:
                break
            end += 1
        value = model.text[index:end].strip()
        if value:
            spans.append(value)
        index = end
    return spans


def list_review_items(
    package: object,
    *,
    detect_styles: Sequence[str] | None = None,
) -> tuple[ReviewItem, ...]:
    """Daftar istilah review yang belum diputuskan di luar paragraf kode."""

    items: list[ReviewItem] = []
    for entry in _iter_all_paragraphs(package, detect_styles=detect_styles):
        if entry.skipped or entry.code:
            continue
        model = build_paragraph_model(
            entry.paragraph,
            entry.relations,
            detect_styles=detect_styles,
        )
        if not model.text and not model.ignored_texts:
            continue
        for span in styled_spans(model, REVIEW_TERM_STYLE):
            items.append(ReviewItem(span, entry.label))
        for marker in iter_markers(model.text):
            items.append(ReviewItem(marker_review_text(model, marker), entry.label))
        for marker in iter_ignored_markers(model):
            items.append(ReviewItem(marker.content.strip(), entry.label))
    return tuple(items)


# ---------------------------------------------------------------------------
# Loader package
# ---------------------------------------------------------------------------


def open_docx(path: str | Path) -> object:
    """Muat DOCX sebagai :class:`DocumentPackage`."""

    from ..package import DocumentPackage

    return DocumentPackage.load(Path(path))
