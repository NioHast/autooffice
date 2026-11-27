"""Validasi urutan Heading 1, 2, dan 3 pada body Markdown.

Body dimulai setelah marker ``<!-- section: body -->`` bila marker itu ada.
Tanpa marker, body dimulai pada Heading 1 pertama sehingga halaman front matter
boleh memakai Heading 2/3. Heading 2/3 sebelum Heading 1 pertama di body dan
body tanpa Heading 1 dilaporkan sebagai :class:`BodyOrderIssue` dengan kode
``CFG-BODY-ORDER``. Baris kode disamarkan untuk menentukan posisi, sedangkan
sintaks heading dibaca dari baris asli agar inline code tidak mengubah heading.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from .errors import BODY_ORDER_CODE
from .fences import MASKED_LINE, syntax_lines

__all__ = ["BodyOrderIssue", "check_body_order"]

_BODY_MARKER_RE = re.compile(
    r"^[ \t]*<!--[ \t]*section[ \t]*:[ \t]*body[ \t]*-->[ \t]*$",
    re.IGNORECASE,
)
_HEADING_RE = re.compile(r"^ {0,3}(?P<hashes>#{1,6})(?!#)[ \t]+\S")


@dataclass(frozen=True, slots=True)
class BodyOrderIssue:
    """Satu pelanggaran urutan heading body."""

    line: int
    kind: str
    message: str
    path: Path | None = None
    code: ClassVar[str] = BODY_ORDER_CODE

    def render(self) -> str:
        """Format temuan sebagai ``path:line: kind message``."""

        prefix = f"{self.path}:{self.line}: " if self.path is not None else f"{self.line}: "
        return f"{prefix}{self.kind} {self.message}"


def _heading_level(line: str) -> int | None:
    """Level heading ATX pada baris, atau ``None``."""

    match = _HEADING_RE.match(line)
    if match is None:
        return None
    return len(match.group("hashes"))


def _front_matter_end(masked: Sequence[str]) -> int:
    """Indeks baris setelah front matter YAML, atau 0 bila tidak ada."""

    if not masked or masked[0].strip() != "---":
        return 0
    for index in range(1, len(masked)):
        if masked[index].strip() in {"---", "..."}:
            return index + 1
    return 0


def _body_marker_end(masked: Sequence[str], start: int) -> int | None:
    """Indeks baris setelah marker body pertama, atau ``None``."""

    for index in range(start, len(masked)):
        if _BODY_MARKER_RE.match(masked[index]):
            return index + 1
    return None


def _body_order_start(masked: Sequence[str], start: int) -> int:
    """Indeks baris awal pemeriksaan urutan heading.

    Marker body menjadi batas eksplisit front matter. Tanpa marker, Heading 1
    pertama menjadi batas; bila tidak ada Heading 1, sisa body setelah front
    matter YAML diperiksa.
    """

    marker_end = _body_marker_end(masked, start)
    if marker_end is not None:
        return marker_end
    for index in range(start, len(masked)):
        if _heading_level(masked[index]) == 1:
            return index
    return start


def _first_heading(masked: Sequence[str], start: int, level: int) -> int | None:
    """Indeks heading pertama dengan ``level`` pada atau setelah ``start``."""

    for index in range(start, len(masked)):
        if _heading_level(masked[index]) == level:
            return index
    return None


def check_body_order(
    text: str,
    *,
    path: Path | str | None = None,
    line_offset: int = 0,
) -> list[BodyOrderIssue]:
    """Periksa urutan Heading 1, 2, dan 3 pada body Markdown.

    Hanya temuan pertama yang dikembalikan agar satu dokumen menghasilkan satu
    kegagalan struktural. ``line_offset`` menambah nomor baris relatif ke
    berkas asal.
    """

    resolved = Path(path) if path is not None else None
    if not text.strip():
        return []
    lines = syntax_lines(text)
    front_matter_end = _front_matter_end(lines)
    if not any(line.strip() and line != MASKED_LINE for line in lines[front_matter_end:]):
        return []
    start = _body_order_start(lines, front_matter_end)
    first_heading_one = _first_heading(lines, start, 1)
    if first_heading_one is None:
        return [
            BodyOrderIssue(
                line=start + 1 + line_offset,
                kind="heading",
                message=(
                    "body tidak memiliki Heading 1; mulai body dengan Heading 1 "
                    "sebelum memakai Heading 2/3."
                ),
                path=resolved,
            )
        ]

    for index in range(start, first_heading_one):
        level = _heading_level(lines[index])
        if level in (2, 3):
            return [
                BodyOrderIssue(
                    line=index + 1 + line_offset,
                    kind="heading",
                    message=f"Heading {level} muncul sebelum Heading 1 pertama di body.",
                    path=resolved,
                )
            ]
    return []
