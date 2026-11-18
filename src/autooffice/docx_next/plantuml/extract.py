"""Ekstraksi blok PlantUML dari code fence Markdown.

Penulis menulis diagram sebagai code fence dengan caption wajib:

.. code-block:: markdown

   ```{.plantuml caption="Diagram pipeline"}
   @startuml
   Alice -> Bob: Halo
   @enduml
   ```

Fence non-PlantUML diabaikan. Fence PlantUML tanpa caption, caption kosong,
isi kosong, atau fence yang tidak ditutup ditolak dengan ``PlantUmlError``.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

from .errors import PlantUmlError

_MARKDOWN = MarkdownIt("commonmark")
_LANGUAGE_RE = re.compile(r"^\.?plantuml(?=$|[\s{])", re.IGNORECASE)
_CAPTION_RE = re.compile(
    r"""(?<![\w-])caption\s*=\s*(?:"(?P<double>(?:\\.|[^"\\])*)"|'(?P<single>(?:\\.|[^'\\])*)')""",
    re.IGNORECASE,
)

__all__ = ["PlantUmlBlock", "extract_blocks"]


@dataclass(frozen=True, slots=True)
class PlantUmlBlock:
    """Satu code fence PlantUML beserta posisinya di daftar baris."""

    start: int
    """Indeks baris pembuka (0-based)."""

    end: int
    """Indeks baris setelah penutup (0-based, eksklusif)."""

    line: int
    """Nomor baris pembuka (1-based) untuk pesan kesalahan."""

    code: str
    caption: str
    info: str
    indent: str
    container_prefix: str


def _location(path: str | Path | None, line: int) -> str:
    if path is None:
        return f"baris {line}: "
    return f"{path}:{line}: "


def _plantuml_attributes(info: str) -> str | None:
    """Kembalikan atribut bila info string adalah fence PlantUML.

    Bentuk yang didukung: ``{.plantuml caption="..."}``, ``.plantuml
    caption="..."``, dan ``plantuml``. ``None`` berarti fence biasa.
    """

    text = info.strip()
    if not text:
        return None
    if text.startswith("{"):
        if not text.endswith("}"):
            return None
        text = text[1:-1].strip()

    match = _LANGUAGE_RE.match(text)
    if match is None:
        return None

    attributes = text[match.end() :].strip()
    if attributes.startswith("{") and attributes.endswith("}"):
        attributes = attributes[1:-1].strip()
    return attributes


def _caption_from_attributes(attributes: str) -> str | None:
    match = _CAPTION_RE.search(attributes)
    if match is None:
        return None
    value = match.group("double")
    if value is None:
        value = match.group("single") or ""
    return value.replace('\\"', '"').replace("\\'", "'").strip()


def _is_closing_fence(line: str, markup: str) -> bool:
    """True bila baris sumber adalah penutup fence ``markup``."""

    content = line.strip()
    while content.startswith(">"):
        content = content[1:].lstrip()
    if not content or content[0] != markup[0]:
        return False
    length = len(content) - len(content.lstrip(markup[0]))
    return length >= len(markup) and not content[length:].strip()


def _indented_plantuml_attributes(content: str) -> str | None:
    """Atribut PlantUML bila code_block adalah fence yang diindentasi 4 spasi/tab."""

    content_lines = content.splitlines()
    if not content_lines:
        return None
    first = content_lines[0].strip()
    if not first or first[0] not in "`~":
        return None
    fence_length = len(first) - len(first.lstrip(first[0]))
    if fence_length < 3:
        return None
    return _plantuml_attributes(first[fence_length:])


def _block_from_token(
    token: Token,
    plain_lines: list[str],
    path: str | Path | None,
    attributes: str,
) -> PlantUmlBlock:
    """Bangun satu blok dari token fence yang sudah dikenali PlantUML."""

    if token.map is None:
        raise PlantUmlError("Token PlantUML tanpa posisi baris.", code="PLANTUML-INPUT")
    start, end = token.map
    line = start + 1
    markup = token.markup
    if not _is_closing_fence(plain_lines[end - 1], markup):
        raise PlantUmlError(
            f"{_location(path, line)}blok PlantUML tidak ditutup; "
            f"tambahkan fence penutup {markup}.",
            code="PLANTUML-INPUT",
        )

    source_indent = plain_lines[start][
        : len(plain_lines[start]) - len(plain_lines[start].lstrip(" \t"))
    ]
    marker_index = plain_lines[start].find(markup)
    container_prefix = plain_lines[start][:marker_index] if marker_index >= 0 else ""
    content_lines = token.content.splitlines()
    code = "\n".join(
        f"{source_indent}{content}" if source_indent else content for content in content_lines
    )
    if not code.strip():
        raise PlantUmlError(
            f"{_location(path, line)}isi diagram PlantUML kosong.",
            code="PLANTUML-INPUT",
        )

    caption = _caption_from_attributes(attributes)
    if not caption:
        raise PlantUmlError(
            f"{_location(path, line)}blok PlantUML wajib memiliki "
            'caption; tulis caption="..." pada pembuka blok, mis. '
            '```{.plantuml caption="Diagram pipeline"}.',
            code="PLANTUML-INPUT",
        )
    return PlantUmlBlock(
        start=start,
        end=end,
        line=line,
        code=code,
        caption=caption,
        info=token.info.strip(),
        indent=source_indent,
        container_prefix=container_prefix,
    )


def _reject_indented_plantuml(token: Token, path: str | Path | None) -> None:
    """Tolak fence PlantUML yang menjadi indented code block."""

    attributes = _indented_plantuml_attributes(token.content)
    if attributes is None:
        return
    if token.map is None:
        return
    raise PlantUmlError(
        f"{_location(path, token.map[0] + 1)}blok PlantUML diindentasi "
        "4 spasi/tab; gunakan fence 0-3 spasi atau container "
        "blockquote/list.",
        code="PLANTUML-INPUT",
    )


def extract_blocks(
    text: str,
    path: str | Path | None = None,
) -> list[PlantUmlBlock]:
    """Ekstrak seluruh blok PlantUML dari ``text``.

    ``PlantUmlError`` dilempar bila caption wajib tidak ada, caption kosong,
    isi diagram kosong, fence PlantUML diindentasi 4 spasi/tab, atau blok
    PlantUML tidak ditutup. Fence non-PlantUML diabaikan sepenuhnya.
    """

    plain_lines = text.splitlines()
    source = "\n".join(plain_lines)
    blocks: list[PlantUmlBlock] = []

    for token in _MARKDOWN.parse(source):
        if token.map is None:
            continue
        if token.type == "code_block":
            _reject_indented_plantuml(token, path)
            continue
        if token.type != "fence":
            continue
        attributes = _plantuml_attributes(token.info)
        if attributes is None:
            continue
        blocks.append(_block_from_token(token, plain_lines, path, attributes))

    return blocks
