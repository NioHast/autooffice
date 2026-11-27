"""Penanda baris kode Markdown berbasis token ``markdown-it-py``.

Modul ini menjadi satu sumber aturan blok kode dan inline code untuk validasi
caption. Baris kode diambil dari ``token.map`` token ``fence`` dan
``code_block``; container blockquote/list, fence same-line, dan indented code
mengikuti CommonMark tanpa parser salinan. Code span backtick yang melewati
baris dan blok HTML ``<pre>``/``<code>`` disamarkan dengan aturan yang sama.
"""

import re
from bisect import bisect_right
from collections.abc import Callable, Sequence

from markdown_it import MarkdownIt

MARKDOWN = MarkdownIt("commonmark", options_update={"store_labels": True}).enable("table")

INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1")
_CODE_TOKEN_TYPES = frozenset({"fence", "code_block"})
# Baris kode disamarkan dengan sentinel non-kosong agar pemeriksa adjacency
# tidak melewatinya seperti baris kosong.
MASKED_LINE = "\x00"
_HTML_CODE_OPEN_RE = re.compile(r"<(pre|code)(?:\s[^>]*)?>", re.IGNORECASE)
_HTML_CODE_CLOSE_RE = {
    "pre": re.compile(r"</pre\s*>", re.IGNORECASE),
    "code": re.compile(r"</code\s*>", re.IGNORECASE),
}

__all__ = [
    "INLINE_CODE_RE",
    "MASKED_LINE",
    "find_marker_spans",
    "inline_code_text",
    "line_is_code",
    "mask_inline_code",
    "masked_lines",
    "syntax_lines",
]


def _backtick_run_end(text: str, start: int) -> int:
    """Indeks setelah run backtick yang dimulai pada ``start``."""

    end = start
    while end < len(text) and text[end] == "`":
        end += 1
    return end


def _closing_backticks(
    text: str,
    start: int,
    length: int,
    limit: int,
) -> int | None:
    """Indeks setelah run penutup sebelum ``limit``, atau ``None``."""

    needle = "`" * length
    index = start
    while index < limit:
        found = text.find(needle, index, limit)
        if found == -1:
            return None
        after = found + length
        if (found == 0 or text[found - 1] != "`") and (after >= limit or text[after] != "`"):
            return after
        index = _backtick_run_end(text, found)
    return None


def _code_spans(
    text: str,
    *,
    limit: Callable[[int, str], int] | None = None,
) -> tuple[tuple[int, int], ...]:
    """Rentang code span backtick dan blok HTML ``<pre>``/``<code>``.

    ``limit(position, kind)`` membatasi akhir pencarian penutup. Code span
    backtick dan ``<code>`` memakai batas blok inline atau baris kosong,
    sedangkan ``<pre>`` boleh mencapai akhir dokumen.
    """

    def bound(position: int, kind: str) -> int:
        return len(text) if limit is None else limit(position, kind)

    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        character = text[index]
        if character == "`":
            run_end = _backtick_run_end(text, index)
            closing = _closing_backticks(
                text,
                run_end,
                run_end - index,
                bound(index, "backtick"),
            )
            if closing is None:
                index = run_end
                continue
            spans.append((index, closing))
            index = closing
            continue
        if character == "<":
            opening = _HTML_CODE_OPEN_RE.match(text, index)
            if opening is not None:
                tag = opening.group(1).casefold()
                if tag == "pre":
                    closing_tag = _HTML_CODE_CLOSE_RE[tag].search(text, opening.end())
                    end = closing_tag.end() if closing_tag is not None else len(text)
                else:
                    text_limit = bound(index, "code")
                    closing_tag = _HTML_CODE_CLOSE_RE[tag].search(
                        text,
                        opening.end(),
                        text_limit,
                    )
                    end = closing_tag.end() if closing_tag is not None else text_limit
                end = max(end, opening.end())
                spans.append((index, end))
                index = end
                continue
        index += 1
    return tuple(spans)


def _code_span_end(text: str, start: int) -> int | None:
    """Indeks setelah code span yang dimulai pada ``start``, atau ``None``."""

    run_length = len(text[start:]) - len(text[start:].lstrip("`"))
    line_end = len(text)
    for separator in ("\r", "\n"):
        index = text.find(separator, start)
        if index != -1:
            line_end = min(line_end, index)
    closing = text.find("`" * run_length, start + run_length, line_end)
    if closing == -1:
        return None
    return closing + run_length


def _marker_end(text: str, start: int) -> int | None:
    """Indeks setelah ``?}}`` penutup marker, atau ``None`` bila tidak valid."""

    index = start
    while index < len(text):
        character = text[index]
        if character in "\r\n":
            return None
        if character == "`":
            end = _code_span_end(text, index)
            if end is not None:
                index = end
                continue
            index += len(text[index:]) - len(text[index:].lstrip("`"))
            continue
        if text.startswith("?}}", index):
            return index + len("?}}")
        index += 1
    return None


def find_marker_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Kembalikan span marker ``{{?…?}}`` yang berada di luar inline code."""

    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        if text[index] == "`":
            end = _code_span_end(text, index)
            if end is not None:
                index = end
                continue
            index += len(text[index:]) - len(text[index:].lstrip("`"))
            continue
        if text.startswith("{{?", index):
            end = _marker_end(text, index + len("{{?"))
            if end is not None:
                spans.append((index, end))
                index = end
                continue
            index += len("{{?")
            continue
        index += 1
    return tuple(spans)


def _mask_character(line: list[str], position: int, mask: str) -> None:
    if line[position] != "\n":
        line[position] = mask


def mask_inline_code(
    line: str,
    *,
    mask: str = " ",
    preserve_marker_code: bool = False,
) -> str:
    """Samarkan code span; marker-aware hanya bila diminta."""

    masked = list(line)
    for start, end in _code_spans(line):
        for position in range(start, end):
            _mask_character(masked, position, mask)
    if preserve_marker_code:
        for start, end in find_marker_spans("".join(masked)):
            masked[start:end] = line[start:end]
    return "".join(masked)


def inline_code_text(value: str) -> str:
    """Buang delimiter code span dan pertahankan teks isinya."""

    return INLINE_CODE_RE.sub(lambda match: match.group(0).strip("`"), value)


def _block_layout(text: str, line_count: int) -> tuple[set[int], list[int]]:
    """Baris kode dan akhir blok inline per baris.

    Blok inline berasal dari ``token.map`` token ``inline`` dan ``html_block``.
    Baris lain menjadi blok satu baris agar code span tidak menyeberang ke
    blok lain tanpa batas.
    """

    code_lines: set[int] = set()
    inline_ends = [index + 1 for index in range(line_count)]
    for token in MARKDOWN.parse(text):
        if token.map is None:
            continue
        start, end = token.map
        if token.type in _CODE_TOKEN_TYPES:
            code_lines.update(range(start, end))
        elif token.type in {"inline", "html_block"}:
            for line in range(start, min(end, line_count)):
                inline_ends[line] = max(inline_ends[line], end)
    return code_lines, inline_ends


def _next_blank_lines(lines: Sequence[str]) -> list[int]:
    """Indeks baris kosong pertama pada atau setelah setiap baris."""

    result = [len(lines)] * (len(lines) + 1)
    for index in range(len(lines) - 1, -1, -1):
        result[index] = index if not lines[index].strip() else result[index + 1]
    return result


def _apply_code_line_sentinels(
    masked: list[str],
    lines: Sequence[str],
    code_lines: set[int],
) -> list[str]:
    """Ganti setiap baris non-kosong yang seluruhnya tersamar dengan sentinel."""
    result = "".join(masked).split("\n")
    for index, line in enumerate(lines):
        if index in code_lines or (line.strip() and not result[index].strip()):
            result[index] = MASKED_LINE
    return result


def line_is_code(masked: Sequence[str], index: int) -> bool:
    """True bila baris pada ``index`` adalah baris kode tersamar."""
    return 0 <= index < len(masked) and masked[index] == MASKED_LINE


def syntax_lines(text: str) -> list[str]:
    """Kembalikan baris asli untuk baris non-kode dan sentinel untuk baris kode.

    Pengenalan sintaks (marker, caption, heading, alt) wajib memakai baris
    asli: masking hanya dipakai untuk menentukan bahwa satu baris adalah kode.
    Baris kode tetap berupa sentinel non-kosong agar pemeriksa adjacency tidak
    melewatinya seperti baris kosong.
    """
    original = text.splitlines()
    masked = masked_lines(text)
    return [
        MASKED_LINE if line_is_code(masked, index) else original[index]
        for index in range(len(original))
    ]


def masked_lines(
    text: str,
    *,
    preserve_marker_code: bool = False,
) -> list[str]:
    """Samarkan baris kode, code span, dan HTML ``<pre>``/``<code>``.

    Baris kode berasal dari ``token.map`` token ``fence`` dan ``code_block``.
    Posisi baris tetap; isi kode diganti spasi. Setiap baris non-kosong yang
    seluruh isinya tersamarkan (fence, indented code, inline-code-only, atau
    ``<pre>``/``<code>``) diganti ``MASKED_LINE`` yang bukan baris kosong,
    sehingga marker/caption di atasnya tidak dianggap beradjacency dengan tabel
    di bawahnya. Code span backtick yang melewati baris dalam blok inline yang
    sama dan ``<code>``/``<pre>`` ikut disamarkan; code span tidak melewati
    baris kosong atau batas blok inline, dan ``<pre>`` tanpa penutup berlaku
    sampai akhir dokumen. Inline code di dalam marker hanya dipertahankan bila
    ``preserve_marker_code=True``.
    """

    lines = text.splitlines()
    if not lines:
        return []

    normalized = "\n".join(lines)
    offsets: list[int] = []
    position = 0
    for line in lines:
        offsets.append(position)
        position += len(line) + 1

    code_lines, inline_ends = _block_layout(normalized, len(lines))
    next_blank = _next_blank_lines(lines)

    def limit(position: int, kind: str) -> int:
        line = max(0, bisect_right(offsets, position) - 1)
        block_end = inline_ends[line] if line < len(inline_ends) else line + 1
        end_line = min(block_end, next_blank[line])
        if end_line < len(lines):
            return offsets[end_line]
        return len(normalized)

    masked = list(normalized)
    for index in code_lines:
        start = offsets[index]
        for offset in range(start, start + len(lines[index])):
            masked[offset] = " "

    source = "".join(masked)
    for start, end in _code_spans(source, limit=limit):
        for offset in range(start, end):
            _mask_character(masked, offset, " ")

    if preserve_marker_code:
        for start, end in find_marker_spans("".join(masked)):
            masked[start:end] = normalized[start:end]

    return _apply_code_line_sentinels(masked, lines, code_lines)
