"""Validasi caption tabel dan alt text gambar pada Markdown.

Aturan yang ditegakkan:

- setiap tabel pipa Pandoc wajib memiliki caption ``: Judul tabel`` di atas
  atau di bawah tabel, kecuali tabel yang didahului marker
  ``<!-- tabel-transparan -->`` atau ``<!-- tabel-tanpa-caption -->``;
- setiap gambar Markdown wajib memiliki alt text non-kosong
  (``![deskripsi](path)``), yang menjadi caption gambar saat build DOCX;
- contoh di dalam code fence, code span, dan ``<code>``/``<pre>`` HTML
  diabaikan.

Modul ini hanya membaca teks, tidak membuka package DOCX, dan tidak menulis
berkas. Fungsi publik mengembalikan daftar temuan; pemanggil yang memutuskan
apakah temuan menggagalkan build.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from .body_order import BodyOrderIssue, check_body_order
from .errors import CAPTION_CODE, ValidationError
from .fences import masked_lines, syntax_lines
from .markers import TABLE_SKIP_MARKER_NAMES, marker_name

CAPTION_LINE_RE = re.compile(r"^\s*:\s+\S")
IMAGE_START_RE = re.compile(r"(?<!\\)!\[(?P<alt>[^\]]*)\]")
DELIMITER_CELL_RE = re.compile(r"^:?-{3,}:?$")
_HEADING_ONE_RE = re.compile(r"^ {0,3}#(?!#)[ \t]+\S")
_HEADING_ATTRIBUTES_RE = re.compile(r"\{[^{}]*\}[ \t]*$")


@dataclass(frozen=True, slots=True)
class CaptionIssue:
    """Satu tabel/gambar yang tidak memenuhi aturan caption."""

    line: int
    kind: str
    message: str
    path: Path | None = None
    code: ClassVar[str] = CAPTION_CODE

    def render(self) -> str:
        """Format temuan sebagai ``path:line: kind message``."""

        prefix = f"{self.path}:{self.line}: " if self.path is not None else f"{self.line}: "
        return f"{prefix}{self.kind} {self.message}"


def _split_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", stripped)]


def _is_delimiter_row(line: str) -> bool:
    if "|" not in line:
        return False
    cells = _split_row(line)
    return all(DELIMITER_CELL_RE.fullmatch(cell.replace(" ", "")) is not None for cell in cells)


def _is_table_start(masked: Sequence[str], index: int) -> bool:
    if index < 1 or index >= len(masked):
        return False
    header = masked[index - 1]
    delimiter = masked[index]
    if "|" not in header or "|" not in delimiter:
        return False
    if not header.strip() or _is_delimiter_row(header):
        return False
    return _is_delimiter_row(delimiter)


def _skip_blank_lines(masked: Sequence[str], index: int, step: int) -> int:
    while 0 <= index < len(masked) and not masked[index].strip():
        index += step
    return index


def _caption_before_index(masked: Sequence[str], header_index: int) -> int | None:
    """Indeks baris caption tepat di atas tabel, atau ``None``."""

    index = _skip_blank_lines(masked, header_index - 1, -1)
    if index < 0:
        return None
    return index if _is_caption_line(masked[index]) else None


def _has_skip_marker_before(masked: Sequence[str], header_index: int) -> bool:
    """True bila tabel didahului marker transparan/tanpa-caption resmi.

    Marker harus berupa baris penuh dan menjadi baris non-kosong terdekat
    sebelum header tabel; baris kosong di antaranya boleh.
    """

    index = _skip_blank_lines(masked, header_index - 1, -1)
    if index < 0:
        return False
    return marker_name(masked[index]) in TABLE_SKIP_MARKER_NAMES


def _is_caption_line(line: str) -> bool:
    """True bila baris adalah caption tabel: diawali ``: ``.

    Caption boleh mengandung ``|``. Posisi yang membedakan caption dari baris
    data: baris ``: x | 1`` yang menempel langsung pada tabel adalah baris
    data, sedangkan baris ``: Judul | Data`` yang dipisahkan baris kosong dari
    tabel adalah caption bawah.
    """

    return CAPTION_LINE_RE.match(line) is not None


def _table_end(masked: Sequence[str], delimiter_index: int) -> int:
    """Indeks baris setelah tabel.

    Tabel header-only, yaitu header dan delimiter tanpa baris data, tetap
    berakhir tepat setelah delimiter sehingga caption di bawahnya dapat
    dikaitkan. Baris kosong atau baris tanpa pemisah sel mengakhiri tabel;
    baris ``: x | 1`` yang menempel langsung tetap dihitung sebagai data.
    """

    index = delimiter_index + 1
    while index < len(masked):
        line = masked[index]
        if not line.strip():
            break
        if "|" not in line:
            break
        index += 1
    return index


def _table_row_indexes(masked: Sequence[str]) -> frozenset[int]:
    """Indeks baris yang termasuk tabel pipa: header, delimiter, dan isi."""

    indexes: set[int] = set()
    index = 1
    while index < len(masked):
        if not _is_table_start(masked, index):
            index += 1
            continue
        header_index = index - 1
        end = _table_end(masked, index)
        indexes.update(range(header_index, end))
        index = max(end, index + 1)
    return frozenset(indexes)


def _caption_after_index(masked: Sequence[str], delimiter_index: int) -> int | None:
    """Indeks baris caption tepat di bawah tabel, atau ``None``."""

    index = _skip_blank_lines(masked, _table_end(masked, delimiter_index), 1)
    if index >= len(masked):
        return None
    return index if _is_caption_line(masked[index]) else None


def _claim_caption(
    masked: Sequence[str],
    header_index: int,
    delimiter_index: int,
    claimed: set[int],
) -> int | None:
    """Klaim paling banyak satu caption: atas dulu, lalu bawah.

    Caption yang sudah diklaim tabel sebelumnya tidak dipakai lagi. Caption
    yang tidak terpakai tetap tersedia untuk tabel berikutnya.
    """

    for candidate in (
        _caption_before_index(masked, header_index),
        _caption_after_index(masked, delimiter_index),
    ):
        if candidate is not None and candidate not in claimed:
            claimed.add(candidate)
            return candidate
    return None


def _looks_like_image(line: str, match: re.Match[str]) -> bool:
    """Pastikan ``![...]`` diikuti tujuan gambar, bukan teks biasa."""

    position = match.end()
    if position >= len(line):
        return False
    return line[position] in "(["


def _is_unnumbered_heading(line: str) -> bool:
    """True bila heading H1 bertanda ``{-}`` atau ``.unnumbered``."""

    match = _HEADING_ATTRIBUTES_RE.search(line.rstrip("\r\n"))
    if match is None:
        return False
    tokens = match.group(0).strip().strip("{}").split()
    return "-" in tokens or ".unnumbered" in tokens or "unnumbered" in tokens


def body_start_line(text: str) -> int:
    """Indeks baris Heading 1 bab pertama, atau 0 bila tidak ditemukan.

    Front matter yang ditulis langsung di ``document.md`` boleh memakai gambar
    dekoratif dan tabel tata letak. Heading H1 bertanda ``{-}`` atau
    ``.unnumbered`` adalah halaman front matter dan dilewati; validasi dimulai
    dari H1 bernomor pertama. Bila tidak ada H1 bernomor, seluruh teks
    diperiksa. Heading di dalam code fence tidak dihitung karena baris kode
    disamarkan lebih dulu.
    """

    for index, line in enumerate(syntax_lines(text)):
        if _HEADING_ONE_RE.match(line) and not _is_unnumbered_heading(line):
            return index
    return 0


def check_text(
    text: str,
    *,
    path: Path | str | None = None,
    line_offset: int = 0,
) -> list[CaptionIssue]:
    """Periksa isi Markdown dan kembalikan seluruh temuan caption.

    Gambar di dalam sel tabel dilewati karena caption tabel sudah menjadi
    konteks sel. ``line_offset`` menambah nomor baris relatif ke berkas asal.
    """

    resolved = Path(path) if path is not None else None
    masked = masked_lines(text)
    lines = syntax_lines(text)
    table_rows = _table_row_indexes(lines)
    issues: list[CaptionIssue] = []
    claimed_captions: set[int] = set()

    for index, line in enumerate(lines):
        if _is_table_start(lines, index):
            header_index = index - 1
            skipped = _has_skip_marker_before(lines, header_index)
            if not skipped and _claim_caption(lines, header_index, index, claimed_captions) is None:
                issues.append(
                    CaptionIssue(
                        line=header_index + 1 + line_offset,
                        kind="tabel",
                        message=(
                            "tanpa caption; tambahkan baris ': Judul tabel' "
                            "sebelum atau sesudah tabel, atau marker "
                            "'<!-- tabel-transparan -->' / "
                            "'<!-- tabel-tanpa-caption -->' bila tabel memang "
                            "tanpa caption."
                        ),
                        path=resolved,
                    )
                )

        if index in table_rows:
            continue

        for match in IMAGE_START_RE.finditer(line):
            if match.start() >= len(masked[index]) or masked[index][match.start()] != "!":
                continue
            if not _looks_like_image(line, match):
                continue
            if not match.group("alt").strip():
                issues.append(
                    CaptionIssue(
                        line=index + 1 + line_offset,
                        kind="gambar",
                        message=(
                            "tanpa alt text; tulis ![deskripsi gambar](path) "
                            "agar caption gambar terisi."
                        ),
                        path=resolved,
                    )
                )

    return issues


def check_markdown(path: Path, text: str | None = None) -> list[CaptionIssue]:
    """Periksa satu berkas Markdown dan kembalikan seluruh temuan caption."""

    resolved = Path(path)
    if text is None:
        try:
            text = resolved.read_text(encoding="utf-8")
        except OSError as exc:
            raise OSError(f"tidak dapat membaca {resolved}: {exc}") from exc
    return check_text(text, path=resolved)


def _body_slice(text: str) -> tuple[str, int]:
    """Body mulai Heading 1 pertama beserta offset barisnya."""

    start = body_start_line(text)
    if start == 0:
        return text, 0
    return "".join(text.splitlines(keepends=True)[start:]), start


def validate_markdown(
    text: str,
    *,
    path: Path | str | None = None,
    line_offset: int = 0,
) -> list[CaptionIssue | BodyOrderIssue]:
    """Validasi caption dan urutan heading body pada Markdown.

    Pemeriksaan caption dimulai dari Heading 1 pertama sehingga gambar
    dekoratif dan tabel tata letak pada sampul atau halaman pengesahan tidak
    diwajibkan caption. Bila teks tidak memuat Heading 1, seluruh teks
    diperiksa. Urutan heading memakai batas marker body bila ada, atau Heading
    1 pertama bila tidak ada marker.
    """

    body, start = _body_slice(text)
    issues: list[CaptionIssue | BodyOrderIssue] = [
        *check_body_order(text, path=path, line_offset=line_offset),
        *check_text(body, path=path, line_offset=line_offset + start),
    ]
    return issues


def ensure_valid(
    text: str,
    *,
    path: Path | str | None = None,
    line_offset: int = 0,
) -> None:
    """Lempar ``ValidationError`` bila ada temuan caption."""

    resolved = Path(path) if path is not None else None
    issues = validate_markdown(text, path=resolved, line_offset=line_offset)
    if not issues:
        return
    raise ValidationError(resolved, issues, line_offset=line_offset)


__all__ = [
    "CaptionIssue",
    "ValidationError",
    "body_start_line",
    "check_markdown",
    "check_text",
    "ensure_valid",
    "validate_markdown",
]
