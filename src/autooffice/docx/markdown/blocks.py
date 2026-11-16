"""Parser Markdown bersama untuk fitur non-Pandoc.

Parser ini menghasilkan blok non-kosong dengan ``heading_path`` yang sudah
dinormalisasi. Dipakai oleh Adeu untuk dua kebutuhan sekaligus:

- injeksi ID paragraf mencari blok sumber Markdown;
- rekonsiliasi membandingkan teks DOCX dengan blok sumber.

Tidak ada parser Markdown kedua di fitur Adeu. Format yang didukung sengaja
terbatas pada blok yang relevan untuk pencocokan paragraf: heading, paragraf,
list, blockquote, tabel, dan blok kode berpagar.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

from ..errors import DocgenError
from .fences import inline_code_text

_MARKDOWN = MarkdownIt("commonmark").enable("table")
YAML_DELIMITER_RE = re.compile(r"^(---|\.\.\.)\s*$")
CHECKBOX_RE = re.compile(r"^\[[ xX]\][ \t]+")
_FOOTNOTE_DEFINITION_RE = re.compile(r"^\[\^[^\]]+\]:")

_INLINE_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_INLINE_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_REFERENCE_LINK_RE = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
_FOOTNOTE_REF_RE = re.compile(r"\[\^[^\]]+\]")
_CITATION_RE = re.compile(r"\[@[^\]]*\]")

_STRONG_STAR_RE = re.compile(r"\*\*(.+?)\*\*")
_STRONG_UNDERSCORE_RE = re.compile(r"__(.+?)__")
_STRIKE_RE = re.compile(r"~~(.+?)~~")
_EM_STAR_RE = re.compile(r"(?<!\w)\*(\S(?:.*?\S)?)\*(?!\w)")
_EM_UNDERSCORE_RE = re.compile(r"(?<!\w)_(\S(?:.*?\S)?)_(?!\w)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_ESCAPE_RE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>~])")
_HEADING_NUMBER_RE = re.compile(
    r"(?i)^(?:bab|bagian|chapter)\s+[ivxlcdm0-9]+\b[\s.:\-\u2013\u2014]*"
)
_DOTTED_NUMBER_RE = re.compile(r"^(?:\d+(?:\.\d+)+|\d+)[.)]?\s+")
_ROMAN_NUMBER_RE = re.compile(r"(?i)^[ivxlcdm]+\.\s+")
_HEADING_TRIM = " \t.:;,\u2013\u2014-"


class MarkdownError(DocgenError):
    """Markdown tidak dapat dibaca atau bukan berkas yang didukung."""

    default_code = "MARKDOWN"


@dataclass(frozen=True)
class MarkdownBlock:
    """Satu blok Markdown non-kosong dalam urutan dokumen."""

    path: Path
    index: int
    heading_path: tuple[str, ...]
    text: str
    line: int
    kind: str = "paragraph"
    heading_level: int | None = None
    cells: tuple[str, ...] = field(default_factory=tuple)


def clean_text(text: str) -> str:
    """Normalisasi aman untuk teks DOCX dan Markdown."""

    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ")
    text = text.replace("\u2011", "-")
    return text.strip()


def normalize_inline(text: str) -> str:
    """Buang markup inline agar teks Markdown sebanding dengan teks DOCX."""

    text = clean_text(text)
    text = _INLINE_IMAGE_RE.sub(r"\1", text)
    text = _INLINE_LINK_RE.sub(r"\1", text)
    text = _REFERENCE_LINK_RE.sub(r"\1", text)
    text = _FOOTNOTE_REF_RE.sub("", text)
    text = _CITATION_RE.sub("", text)
    text = inline_code_text(text)
    text = _STRONG_STAR_RE.sub(r"\1", text)
    text = _STRONG_UNDERSCORE_RE.sub(r"\1", text)
    text = _STRIKE_RE.sub(r"\1", text)
    text = _EM_STAR_RE.sub(r"\1", text)
    text = _EM_UNDERSCORE_RE.sub(r"\1", text)
    text = _HTML_TAG_RE.sub("", text)
    text = _ESCAPE_RE.sub(r"\1", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_heading(text: str) -> str:
    """Normalisasi heading untuk pencocokan lintas nomor bab/subbab."""

    value = normalize_inline(text)
    value = _HEADING_NUMBER_RE.sub("", value).strip()
    value = _DOTTED_NUMBER_RE.sub("", value).strip()
    value = _ROMAN_NUMBER_RE.sub("", value).strip()
    value = value.strip(_HEADING_TRIM).strip()
    return value.casefold()


def normalize_path(path: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Normalisasi seluruh komponen ``heading_path`` dan buang yang kosong."""

    return tuple(
        normalized for normalized in (normalize_heading(item) for item in path) if normalized
    )


def normalize_for_match(text: str) -> str:
    """Normalisasi akhir untuk perbandingan teks DOCX vs blok Markdown."""

    text = clean_text(text)
    text = re.sub(r"\s+", " ", text)
    return text.casefold().strip()


def _append(
    blocks: list[MarkdownBlock],
    *,
    path: Path,
    heading_path: tuple[str, ...],
    text: str,
    line: int,
    kind: str,
    heading_level: int | None = None,
    cells: tuple[str, ...] = (),
) -> None:
    if not text.strip():
        return
    blocks.append(
        MarkdownBlock(
            path=path,
            index=len(blocks) + 1,
            heading_path=heading_path,
            text=text,
            line=line,
            kind=kind,
            heading_level=heading_level,
            cells=cells,
        )
    )


def _front_matter_end(lines: list[str]) -> int:
    if not lines:
        return 0
    first = lines[0].lstrip("\ufeff").strip()
    if first != "---":
        return 0
    for index in range(1, len(lines)):
        if YAML_DELIMITER_RE.fullmatch(lines[index].strip()):
            return index + 1
    return 0


def parse_markdown_blocks(text: str, path: str | Path) -> list[MarkdownBlock]:
    """Pecah Markdown menjadi blok non-kosong dengan ``heading_path``."""

    source = Path(path)
    lines = text.splitlines()
    start_line = _front_matter_end(lines)
    body = "\n".join(lines[start_line:])
    body_lines = body.splitlines()
    tokens = _MARKDOWN.parse(body)
    blocks: list[MarkdownBlock] = []
    heading_stack: list[tuple[int, str]] = []
    containers: list[str] = []
    skipping_footnote = False

    def current_path() -> tuple[str, ...]:
        return tuple(raw for _, raw in heading_stack)

    def line_for(token: Token) -> int:
        return (token.map[0] if token.map else 0) + start_line + 1

    index = 0
    while index < len(tokens):
        token = tokens[index]
        token_line = token.map[0] if token.map is not None else 0
        indented = bool(body_lines) and body_lines[token_line].startswith(("    ", "\t"))

        if skipping_footnote:
            if indented:
                if token.type == "paragraph_open":
                    while index < len(tokens) and tokens[index].type != "paragraph_close":
                        index += 1
                    index += 1
                else:
                    index += 1
                continue
            skipping_footnote = False

        if token.type == "heading_open":
            level = int(token.tag[1:])
            inline = tokens[index + 1] if index + 1 < len(tokens) else None
            title = inline.content if inline is not None and inline.type == "inline" else ""
            heading_stack[:] = [entry for entry in heading_stack if entry[0] < level]
            heading_stack.append((level, title))
            _append(
                blocks,
                path=source,
                heading_path=normalize_path(current_path()),
                text=normalize_inline(title),
                line=line_for(token),
                kind="heading",
                heading_level=level,
            )
            while index < len(tokens) and tokens[index].type != "heading_close":
                index += 1
            index += 1
            continue

        if token.type == "paragraph_open":
            inline = tokens[index + 1] if index + 1 < len(tokens) else None
            raw_value = inline.content if inline is not None and inline.type == "inline" else ""
            value = normalize_inline(raw_value)
            if _FOOTNOTE_DEFINITION_RE.match(raw_value.strip()):
                skipping_footnote = True
                while index < len(tokens) and tokens[index].type != "paragraph_close":
                    index += 1
                index += 1
                continue
            if "quote" in containers:
                kind = "quote"
            elif "list" in containers:
                kind = "list"
                value = CHECKBOX_RE.sub("", value)
            else:
                kind = "paragraph"
            _append(
                blocks,
                path=source,
                heading_path=normalize_path(current_path()),
                text=value,
                line=line_for(token),
                kind=kind,
            )
            while index < len(tokens) and tokens[index].type != "paragraph_close":
                index += 1
            index += 1
            continue

        if token.type in {"fence", "code_block"}:
            _append(
                blocks,
                path=source,
                heading_path=normalize_path(current_path()),
                text=clean_text(token.content),
                line=line_for(token),
                kind="code",
            )
            index += 1
            continue

        if token.type == "table_open":
            start = line_for(token)
            rows: list[str] = []
            cells: list[str] = []
            current_row: list[str] = []
            index += 1
            while index < len(tokens) and tokens[index].type != "table_close":
                item = tokens[index]
                if item.type == "tr_open":
                    current_row = []
                elif item.type == "tr_close":
                    if current_row:
                        rows.append(" ".join(current_row))
                elif item.type == "inline":
                    value = normalize_inline(item.content)
                    if value:
                        current_row.append(value)
                        cells.append(value)
                index += 1
            index += 1
            _append(
                blocks,
                path=source,
                heading_path=normalize_path(current_path()),
                text="\n".join(rows),
                line=start,
                kind="table",
                cells=tuple(cells),
            )
            continue

        if token.type == "blockquote_open":
            containers.append("quote")
            index += 1
            continue
        if token.type == "blockquote_close":
            if containers and containers[-1] == "quote":
                containers.pop()
            index += 1
            continue
        if token.type in {"bullet_list_open", "ordered_list_open"}:
            containers.append("list")
            index += 1
            continue
        if token.type in {"bullet_list_close", "ordered_list_close"}:
            if containers and containers[-1] == "list":
                containers.pop()
            index += 1
            continue

        index += 1

    return blocks


def load_markdown_blocks(path: str | Path) -> list[MarkdownBlock]:
    """Baca satu berkas Markdown lalu parse menjadi blok."""

    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise MarkdownError(
            f"berkas Markdown tidak ditemukan: {source}",
            code="MARKDOWN-MISSING",
            path=source,
        ) from exc
    except (OSError, UnicodeError) as exc:
        raise MarkdownError(
            f"berkas Markdown tidak dapat dibaca: {exc}",
            code="MARKDOWN-IO",
            path=source,
        ) from exc
    return parse_markdown_blocks(text, source)


def load_markdown_directory(
    directory: str | Path,
    *,
    pattern: str = "*.md",
) -> list[MarkdownBlock]:
    """Baca semua Markdown dalam direktori secara deterministik."""

    root = Path(directory)
    if not root.is_dir():
        raise MarkdownError(
            f"direktori Markdown tidak ditemukan: {root}",
            code="MARKDOWN-DIR",
            path=root,
        )
    blocks: list[MarkdownBlock] = []
    try:
        paths = sorted(
            (path for path in root.rglob(pattern) if path.is_file()),
            key=lambda item: item.as_posix().casefold(),
        )
    except OSError as exc:
        raise MarkdownError(
            f"direktori Markdown tidak dapat dibaca: {exc}",
            code="MARKDOWN-DIR",
            path=root,
        ) from exc

    for path in paths:
        blocks.extend(load_markdown_blocks(path))
    return blocks


def iter_candidate_texts(block: MarkdownBlock) -> tuple[str, ...]:
    """Teks yang bisa dipakai untuk mencocokkan satu paragraf DOCX.

    Sel tabel dipakai satu per satu karena DOCX menyimpan setiap sel sebagai
    paragraf sendiri. Blok lain memakai teks utuh.
    """

    if block.kind == "table" and block.cells:
        return block.cells
    return (block.text,)


__all__ = [
    "MarkdownBlock",
    "MarkdownError",
    "clean_text",
    "iter_candidate_texts",
    "load_markdown_blocks",
    "load_markdown_directory",
    "normalize_for_match",
    "normalize_heading",
    "normalize_inline",
    "normalize_path",
    "parse_markdown_blocks",
]
