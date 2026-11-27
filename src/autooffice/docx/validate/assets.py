"""Validasi aset gambar dan fence diagram pada Markdown DOCX.

Pipeline DOCX hanya menerima PNG dan JPEG yang sudah dirender. Modul ini
mengumpulkan referensi gambar inline ``![alt](path)`` di luar code fence, code
block, dan inline code, melewati URL, lalu memvalidasi setiap path lokal
terhadap folder ``document.md`` dengan :func:`autooffice.media.validate.require_image`.
Fence PlantUML ditolak karena pipeline tidak merender diagram saat build;
sumber diagram harus dirender ke PNG lebih dulu lalu dirujuk sebagai gambar.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from ...media.validate import ImageAssetError, require_image
from ..errors import DocxNextError
from .fences import MARKDOWN, MASKED_LINE, masked_lines

ASSET_CODE = "DOCX-ASSET"

_REMOTE_PREFIXES = ("http://", "https://", "data:")
_IMAGE_START = re.compile(r"(?<!\\)!\[")
_PLANTUML_CLASS = re.compile(r"(?<![\w.-])\.plantuml(?![\w-])", re.IGNORECASE)
_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!<>|])")

__all__ = [
    "ASSET_CODE",
    "AssetError",
    "ImageReference",
    "image_references",
    "validate_image_assets",
]


class AssetError(DocxNextError):
    """Aset gambar tidak valid atau fence diagram tidak didukung."""

    def __init__(self, source: Path, line: int, message: str) -> None:
        self.source = source
        self.line = line
        super().__init__(ASSET_CODE, f"{source}:{line}: {message}")


@dataclass(frozen=True, slots=True)
class ImageReference:
    """Satu referensi gambar inline beserta nomor baris sumbernya."""

    line: int
    target: str


def _skip_spaces(line: str, index: int) -> int:
    """Lewati spasi dan tab pada satu baris."""
    while index < len(line) and line[index] in " \t":
        index += 1
    return index


def _closing_bracket(line: str, index: int) -> int | None:
    """Indeks ``]`` penutup alt text, atau ``None`` bila tidak lengkap."""
    depth = 1
    while index < len(line):
        character = line[index]
        if character == "\\":
            index += 2
            continue
        if character == "[":
            depth += 1
        elif character == "]":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return None


def _unescape(value: str) -> str:
    """Buka escape karakter Markdown pada tujuan gambar."""
    return _ESCAPE.sub(lambda match: match.group(1), value)


def _angle_destination(line: str, index: int) -> tuple[str, int] | None:
    """Baca tujuan gambar berbentuk ``<...>`` dan kembalikan posisi setelahnya."""
    pieces: list[str] = []
    index += 1
    while index < len(line):
        character = line[index]
        if character == "\\" and index + 1 < len(line):
            pieces.append(line[index + 1])
            index += 2
            continue
        if character == ">":
            return "".join(pieces), index + 1
        pieces.append(character)
        index += 1
    return None


def _plain_destination(line: str, index: int) -> tuple[str, int] | None:
    """Baca tujuan gambar tanpa kurung sudut, termasuk kurung seimbang."""
    start = index
    depth = 0
    while index < len(line):
        character = line[index]
        if character == "\\" and index + 1 < len(line):
            index += 2
            continue
        if character == "(":
            depth += 1
        elif character == ")":
            if depth == 0:
                break
            depth -= 1
        elif character in " \t":
            break
        index += 1
    if depth != 0:
        return None
    return _unescape(line[start:index]), index


def _quoted_title_end(line: str, index: int, closing: str) -> int | None:
    """Indeks setelah judul berkutip, atau ``None`` bila kutipan tidak ditutup."""
    while index < len(line):
        if line[index] == "\\":
            index += 2
            continue
        if line[index] == closing:
            return index + 1
        index += 1
    return None


def _parenthesized_title_end(line: str, index: int) -> int | None:
    """Indeks setelah judul dalam kurung, atau ``None`` bila tidak seimbang."""
    depth = 1
    while index < len(line):
        if line[index] == "\\":
            index += 2
            continue
        if line[index] == "(":
            depth += 1
        elif line[index] == ")":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return None


def _after_destination(line: str, index: int) -> int | None:
    """Pastikan tujuan diikuti ``)`` opsional judul; kembalikan posisi akhir."""
    index = _skip_spaces(line, index)
    if index >= len(line):
        return None
    if line[index] == ")":
        return index + 1
    end: int | None
    if line[index] in "\"'":
        end = _quoted_title_end(line, index + 1, line[index])
    elif line[index] == "(":
        end = _parenthesized_title_end(line, index + 1)
    else:
        return None
    if end is None:
        return None
    index = _skip_spaces(line, end)
    if index < len(line) and line[index] == ")":
        return index + 1
    return None


def _image_target(line: str, start: int) -> str | None:
    """Ambil tujuan gambar inline yang dimulai pada ``start``; ``None`` bila bukan."""
    closing = _closing_bracket(line, start + 2)
    if closing is None:
        return None
    index = _skip_spaces(line, closing + 1)
    if index >= len(line) or line[index] != "(":
        return None
    index = _skip_spaces(line, index + 1)
    if index < len(line) and line[index] == "<":
        parsed = _angle_destination(line, index)
    else:
        parsed = _plain_destination(line, index)
    if parsed is None:
        return None
    target, index = parsed
    if _after_destination(line, index) is None:
        return None
    return target


def image_references(markdown: str) -> tuple[ImageReference, ...]:
    """Kumpulkan referensi gambar inline di luar baris kode.

    Referensi gambar di dalam code fence, code block, inline code, atau HTML
    ``<pre>``/``<code>`` diabaikan karena isinya bukan gambar dokumen. Nomor
    baris yang dikembalikan mengikuti nomor baris Markdown sumber.
    """
    masked = masked_lines(markdown)
    lines = markdown.splitlines()
    references: list[ImageReference] = []
    for index, masked_line in enumerate(masked):
        if masked_line == MASKED_LINE:
            continue
        for match in _IMAGE_START.finditer(masked_line):
            target = _image_target(lines[index], match.start())
            if target is not None:
                references.append(ImageReference(index + 1, target))
    return tuple(references)


def _is_remote(target: str) -> bool:
    """True bila tujuan gambar berupa URL yang tidak perlu divalidasi lokal."""
    return target.strip().casefold().startswith(_REMOTE_PREFIXES)


def _is_plantuml_info(info: str) -> bool:
    """True bila info string fence menandai bahasa atau class PlantUML."""
    stripped = info.strip()
    if not stripped:
        return False
    first = stripped.split(maxsplit=1)[0]
    if first.strip("{").casefold() == "plantuml":
        return True
    return _PLANTUML_CLASS.search(stripped) is not None


def _plantuml_fence_lines(markdown: str) -> tuple[int, ...]:
    """Nomor baris pembuka setiap code fence PlantUML."""
    lines: list[int] = []
    for token in MARKDOWN.parse(markdown):
        if token.type != "fence" or token.map is None:
            continue
        if _is_plantuml_info(token.info):
            lines.append(token.map[0] + 1)
    return tuple(lines)


def _is_absolute_target(target: str) -> bool:
    """True bila tujuan gambar berupa path absolut POSIX atau Windows."""
    return (
        target.startswith(("/", "\\"))
        or PurePosixPath(target).is_absolute()
        or PureWindowsPath(target).is_absolute()
    )


def _resolve_image(target: str, roots: Sequence[Path]) -> tuple[Path, Path]:
    """Pilih path gambar pertama sesuai urutan resource Pandoc.

    Raises:
        ImageAssetError: Path absolut, di luar semua root, atau tidak ditemukan.

    """
    if _is_absolute_target(target):
        raise ImageAssetError("path absolut tidak didukung")
    if not roots:
        raise ImageAssetError("resource directory tidak tersedia")
    try:
        resolved_roots = tuple(root.resolve() for root in roots)
    except (OSError, RuntimeError, ValueError) as error:
        raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
    inside_any = False
    for root in roots:
        try:
            candidate = root / target
            resolved = candidate.resolve()
        except (OSError, RuntimeError, ValueError) as error:
            raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
        containing = next(
            (base for base in resolved_roots if resolved.is_relative_to(base)),
            None,
        )
        if containing is None:
            continue
        inside_any = True
        if candidate.exists():
            return candidate, containing
    if not inside_any:
        raise ImageAssetError("path berada di luar root")
    raise ImageAssetError("file tidak ditemukan")


def validate_image_assets(
    markdown: str,
    source: str | Path,
    *,
    resource_dirs: Sequence[str | Path],
) -> None:
    """Validasi setiap gambar lokal dan tolak fence PlantUML.

    ``resource_dirs`` adalah direktori pencarian gambar dengan prioritas yang
    sama dengan ``--resource-path`` Pandoc: direktori pertama menang. Pipeline
    mengirim folder ``document.md`` lalu direktori aset format. Path absolut
    dan path yang keluar dari semua direktori resource ditolak.

    Raises:
        AssetError: Fence PlantUML ditemukan, atau gambar tidak ada, berada di
            luar semua direktori resource, atau bukan PNG/JPEG valid.

    """
    path = Path(source)
    for line in _plantuml_fence_lines(markdown):
        raise AssetError(
            path,
            line,
            "fence plantuml tidak didukung; render diagram ke PNG lalu rujuk "
            "sebagai gambar, mis. ![Diagram](gambar/diagram.png).",
        )
    roots = tuple(Path(directory) for directory in resource_dirs)
    for reference in image_references(markdown):
        if _is_remote(reference.target):
            continue
        try:
            image, root = _resolve_image(reference.target, roots)
            require_image(image, root)
        except ImageAssetError as error:
            raise AssetError(
                path,
                reference.line,
                f"gambar '{reference.target}' tidak valid: {error.reason}",
            ) from error
