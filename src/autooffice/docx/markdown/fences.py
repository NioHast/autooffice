"""Penanda baris kode Markdown berbasis token ``markdown-it-py``.

Modul ini menjadi satu sumber aturan blok kode dan inline code untuk heading,
front matter, aset, validasi caption, parser blok, PlantUML, dan pemindaian
penanda istilah. Baris kode diambil dari ``token.map`` token ``fence`` dan
``code_block``; container blockquote/list, fence same-line, dan indented code
mengikuti CommonMark tanpa parser salinan.
"""

import re

from markdown_it import MarkdownIt

INLINE_CODE_RE = re.compile(r"(`+)(.*?)\1")
_MARKDOWN = MarkdownIt("commonmark")
_CODE_TOKEN_TYPES = frozenset({"fence", "code_block"})

__all__ = [
    "INLINE_CODE_RE",
    "find_marker_spans",
    "inline_code_text",
    "mask_inline_code",
    "masked_lines",
]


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


def mask_inline_code(
    line: str,
    *,
    mask: str = " ",
    preserve_marker_code: bool = False,
) -> str:
    """Samarkan code span; marker-aware hanya bila diminta."""

    marker_spans = find_marker_spans(line) if preserve_marker_code else ()

    def replace(match: re.Match[str]) -> str:
        if any(start <= match.start() < end for start, end in marker_spans):
            return match.group(0)
        return mask * len(match.group(0))

    return INLINE_CODE_RE.sub(replace, line)


def inline_code_text(value: str) -> str:
    """Buang delimiter code span dan pertahankan teks isinya."""

    return INLINE_CODE_RE.sub(lambda match: match.group(0).strip("`"), value)


def masked_lines(
    text: str,
    *,
    preserve_marker_code: bool = False,
) -> list[str]:
    """Samarkan baris kode dan inline code tanpa mengubah jumlah baris.

    Baris kode berasal dari ``token.map`` token ``fence`` dan ``code_block``.
    Posisi baris tetap; isi kode diganti string kosong. Inline code di dalam
    marker hanya dipertahankan bila ``preserve_marker_code=True``.
    """

    lines = text.splitlines()
    normalized = "\n".join(lines)
    code_lines: set[int] = set()
    for token in _MARKDOWN.parse(normalized):
        if token.type in _CODE_TOKEN_TYPES and token.map is not None:
            start, end = token.map
            code_lines.update(range(start, end))

    return [
        ""
        if index in code_lines
        else mask_inline_code(line, preserve_marker_code=preserve_marker_code)
        for index, line in enumerate(lines)
    ]
