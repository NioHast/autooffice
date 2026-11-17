"""Stage ``validate``: validasi caption Markdown sebelum build DOCX.

Aturan yang ditegakkan:

- setiap tabel pipa Pandoc wajib memiliki caption ``: Judul tabel`` di atas
  atau di bawah tabel, kecuali tabel yang didahului marker
  ``<!-- tabel-transparan -->`` atau ``<!-- tabel-tanpa-caption -->``;
- setiap gambar Markdown wajib memiliki alt text non-kosong
  (``![deskripsi](path)``), yang menjadi caption gambar saat build DOCX;
- contoh di dalam code fence, code span, dan ``<code>``/``<pre>`` HTML
  diabaikan.

Modul ini tidak membuka package DOCX dan tidak menulis berkas. Error
dilempar sebagai :class:`autooffice.docx.errors.ValidationError` dengan exit code 1.
"""

import argparse
import re
import sys
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ..errors import DocgenError, StageError, ValidationError
from ..markdown.fences import masked_lines
from ..markdown.markers import TABLE_SKIP_MARKER_NAMES, marker_name
from ..pipeline import BaseStage, StageName, StageResult

CAPTION_LINE_RE = re.compile(r"^\s*:\s+\S")
IMAGE_START_RE = re.compile(r"(?<!\\)!\[(?P<alt>[^\]]*)\]")
DELIMITER_CELL_RE = re.compile(r"^:?-{3,}:?$")


@dataclass(frozen=True)
class CaptionIssue:
    """Satu tabel/gambar yang tidak memenuhi aturan caption."""

    path: Path
    line: int
    kind: str
    message: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: {self.kind} {self.message}"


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


def check_text(
    text: str,
    *,
    path: Path | str = Path("<markdown>"),
    line_offset: int = 0,
) -> list[CaptionIssue]:
    """Periksa isi Markdown dan kembalikan seluruh temuan caption.

    Gambar di dalam sel tabel dilewati karena caption tabel sudah menjadi
    konteks sel; aturan ini sama dengan ``iter_image_paragraphs`` pada stage
    ``captions``.
    """

    resolved = Path(path)
    masked = masked_lines(text)
    table_rows = _table_row_indexes(masked)
    issues: list[CaptionIssue] = []
    claimed_captions: set[int] = set()

    for index, line in enumerate(masked):
        if _is_table_start(masked, index):
            header_index = index - 1
            skipped = _has_skip_marker_before(masked, header_index)
            if (
                not skipped
                and _claim_caption(masked, header_index, index, claimed_captions) is None
            ):
                issues.append(
                    CaptionIssue(
                        path=resolved,
                        line=header_index + 1 + line_offset,
                        kind="tabel",
                        message=(
                            "tanpa caption; tambahkan baris ': Judul tabel' "
                            "sebelum atau sesudah tabel, atau marker "
                            "'<!-- tabel-transparan -->' / "
                            "'<!-- tabel-tanpa-caption -->' bila tabel memang "
                            "tanpa caption."
                        ),
                    )
                )

        if index in table_rows:
            continue

        for match in IMAGE_START_RE.finditer(line):
            if not _looks_like_image(line, match):
                continue
            if not match.group("alt").strip():
                issues.append(
                    CaptionIssue(
                        path=resolved,
                        line=index + 1 + line_offset,
                        kind="gambar",
                        message=(
                            "tanpa alt text; tulis ![deskripsi gambar](path) "
                            "agar caption gambar terisi."
                        ),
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


def validate_markdown(path: Path, text: str | None = None) -> None:
    """Periksa satu berkas dan lempar ``ValidationError`` bila ada temuan."""

    resolved = Path(path)
    issues = check_markdown(resolved, text)
    if not issues:
        return
    details = "\n".join(f"- {issue.render()}" for issue in issues)
    raise ValidationError(
        "caption Markdown tidak valid:\n"
        f"{details}\n"
        "Tambahkan ': Judul tabel' pada tabel (atau marker tabel transparan/"
        "tanpa caption) dan alt text pada gambar.",
        code="VAL-CAPTION",
        path=resolved,
        key="caption",
    )


def expand_paths(paths: Iterable[Path]) -> list[Path]:
    """Terima berkas atau direktori; direktori diperiksa rekursif."""

    expanded: list[Path] = []
    for path in paths:
        if path.is_dir():
            expanded.extend(sorted(path.rglob("*.md")))
        else:
            expanded.append(path)
    return expanded


def _body_line_offset(path: Path) -> int:
    """Jumlah baris front matter agar nomor baris body sesuai berkas asli."""

    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return 0
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return 0
    for index in range(1, len(lines)):
        if lines[index].strip() in {"---", "..."}:
            return index + 1
    return 0


def validate_body(document: object) -> None:
    """Validasi caption pada body ``Document``; lempar ``ValidationError``.

    Front matter yang ditulis langsung di ``document.md`` tidak diperiksa:
    sampul boleh memakai gambar dekoratif tanpa alt text dan halaman
    pengesahan boleh memakai tabel tata letak tanpa caption. Pemeriksaan
    dimulai dari Heading 1 bab pertama (``document.body_start``).

    Dipakai bersama oleh stage ``validate`` dan ``autooffice check`` agar aturan
    caption tidak berbeda antara perintah check dan build.
    """

    path = Path(getattr(document, "path", Path("<document>")))
    text = getattr(document, "body", "") or ""
    lines = text.splitlines(keepends=True)
    start = max(0, min(int(getattr(document, "body_start", 0) or 0), len(lines)))
    body = "".join(lines[start:])
    issues = check_text(
        body,
        path=path,
        line_offset=_body_line_offset(path) + start,
    )
    if not issues:
        return
    details = "\n".join(f"- {issue.render()}" for issue in issues)
    raise ValidationError(
        "caption Markdown tidak valid:\n"
        f"{details}\n"
        "Tambahkan ': Judul tabel' pada tabel (atau marker tabel transparan/"
        "tanpa caption) dan alt text pada gambar.",
        code="VAL-CAPTION",
        path=path,
        key="caption",
    )


class ValidateStage(BaseStage):
    """Validasi caption Markdown tanpa membuka package DOCX."""

    name = StageName.VALIDATE
    order = 10
    requires = ()
    mutates = frozenset()
    idempotent = True

    def run(self, ctx: object) -> StageResult:
        started = time.monotonic()
        document = getattr(ctx, "document", None)
        path = Path(getattr(document, "path", Path("<document>")))

        try:
            validate_body(document)
        except DocgenError:
            raise
        except Exception as exc:  # pragma: no cover - pengaman kontrak
            raise StageError(
                self.name.value,
                f"validasi caption gagal: {exc}",
                cause=exc,
                path=path,
                code="VAL-STAGE",
            ) from exc

        return StageResult(
            stage=self.name.value,
            status="ok",
            changed=False,
            duration_ms=int((time.monotonic() - started) * 1000),
            metrics={"issues": 0},
        )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validasi caption tabel (: Judul tabel) dan alt text gambar pada "
            "Markdown sebelum build DOCX."
        )
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="berkas .md atau direktori yang berisi .md",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    files = expand_paths(args.paths)
    if not files:
        print("ERROR: tidak ada berkas .md yang diperiksa.", file=sys.stderr)
        return 2

    issues: list[CaptionIssue] = []
    failures = 0
    for path in files:
        try:
            issues.extend(check_markdown(path))
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            failures += 1

    for issue in issues:
        print(f"[ERROR] {issue.render()}", file=sys.stderr)

    if issues or failures:
        total = len(issues) + failures
        print("", file=sys.stderr)
        print(
            f"ERROR: {total} masalah caption pada {len(files)} berkas Markdown. "
            "Build DOCX dihentikan.",
            file=sys.stderr,
        )
        return 1

    print(
        f"[OK] {len(files)} berkas Markdown: semua tabel memiliki caption dan "
        "semua gambar memiliki alt text."
    )
    return 0


__all__ = [
    "CaptionIssue",
    "ValidateStage",
    "check_markdown",
    "check_text",
    "expand_paths",
    "main",
    "validate_markdown",
]
