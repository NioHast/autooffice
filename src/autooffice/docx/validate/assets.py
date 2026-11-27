"""Validasi aset gambar dan fence diagram pada Markdown DOCX.

Pipeline DOCX hanya menerima PNG dan JPEG yang sudah dirender. Modul ini
mengumpulkan gambar inline ``![alt](path)`` di luar code fence, code block,
inline code, HTML comment, dan blok ``<pre>``, menolak gambar reference-style
serta URL/``data:``, lalu memvalidasi setiap path lokal terhadap daftar
direktori ``--resource-path`` Pandoc dengan
:func:`autooffice.media.validate.require_image`. Fence PlantUML ditolak karena
pipeline tidak merender diagram saat build; sumber diagram harus dirender ke
PNG lebih dulu lalu dirujuk sebagai gambar.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import unquote

from ...media.validate import ImageAssetError, require_image
from ..errors import DocxNextError
from .fences import INLINE_CODE_RE, MARKDOWN

ASSET_CODE = "DOCX-ASSET"

_REFERENCE_IMAGE_MESSAGE = "gambar referensi tidak didukung; gunakan ![alt](path) inline"
_REMOTE_IMAGE_MESSAGE = "gambar dari URL tidak didukung; unduh ke folder dokumen sebagai PNG/JPEG"
_REMOTE_PREFIXES = ("http://", "https://", "data:")
_PRE_OPEN = re.compile(r"<pre(?:\s[^>]*)?>", re.IGNORECASE)
_PRE_CLOSE = re.compile(r"</pre\s*>", re.IGNORECASE)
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
    """Satu referensi gambar beserta nomor baris sumbernya.

    ``reference`` menandai sintaks reference-style (``![alt][label]``,
    ``![alt][]``, atau ``![alt]``) yang tidak didukung pipeline DOCX.
    """

    line: int
    target: str
    reference: bool = False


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


def _inline_image(line: str, start: int) -> tuple[str, int] | None:
    """Baca gambar inline pada ``start``; kembalikan tujuan dan posisi akhir."""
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
    end = _after_destination(line, index)
    if end is None:
        return None
    return target, end


def _unescaped(text: str, index: int) -> bool:
    """True bila karakter pada ``index`` tidak didahului backslash ganjil."""
    count = 0
    position = index - 1
    while position >= 0 and text[position] == "\\":
        count += 1
        position -= 1
    return count % 2 == 0


def _same_destination(left: str, right: str) -> bool:
    """Bandingkan tujuan setelah normalisasi percent-encoding markdown-it."""
    return left == right or unquote(left) == unquote(right)


def _mask_html_comments(text: str) -> str:
    """Samarkan isi komentar HTML tanpa mengubah panjang atau nomor baris."""
    masked = list(text)
    index = 0
    while index < len(text):
        start = text.find("<!--", index)
        if start == -1:
            break
        closing = text.find("-->", start + len("<!--"))
        end = len(text) if closing == -1 else closing + len("-->")
        for position in range(start, end):
            if masked[position] not in "\r\n":
                masked[position] = " "
        index = end
    return "".join(masked)


def _mask_backtick_code(text: str) -> str:
    """Samarkan code span backtick per baris tanpa mengubah panjang teks."""
    lines: list[str] = []
    for line in text.split("\n"):
        masked = list(line)
        for match in INLINE_CODE_RE.finditer(line):
            for position in range(match.start(), match.end()):
                masked[position] = " "
        lines.append("".join(masked))
    return "\n".join(lines)


def _pre_spans(text: str) -> tuple[tuple[int, int], ...]:
    """Rentang inline ``<pre>`` yang oleh Pandoc diperlakukan sebagai raw HTML."""
    masked = _mask_html_comments(_mask_backtick_code(text))
    spans: list[tuple[int, int]] = []
    for opening in _PRE_OPEN.finditer(masked):
        closing = _PRE_CLOSE.search(masked, opening.end())
        end = closing.end() if closing is not None else len(text)
        spans.append((opening.start(), end))
    return tuple(spans)


def _locate_inline_image(
    text: str,
    expected: str,
    start: int,
) -> tuple[int, int, str] | None:
    """Cari gambar inline yang cocok dengan ``expected`` dan kembalikan posisinya."""
    position = text.find("![", start)
    while position != -1:
        if _unescaped(text, position):
            parsed = _inline_image(text, position)
            if parsed is not None and _same_destination(parsed[0], expected):
                return position, parsed[1], parsed[0]
        position = text.find("![", position + 2)
    return None


def _locate_reference_image(text: str, start: int) -> tuple[int, int] | None:
    """Cari awal gambar reference-style dan kembalikan posisi awal serta akhir alt."""
    position = text.find("![", start)
    while position != -1:
        if _unescaped(text, position):
            closing = _closing_bracket(text, position + 2)
            if closing is not None:
                after = _skip_spaces(text, closing + 1)
                if after >= len(text) or text[after] != "(":
                    return position, closing + 1
        position = text.find("![", position + 2)
    return None


def _locate_image(
    text: str,
    expected: str,
    reference: bool,
    start: int,
) -> tuple[int, int, str]:
    """Cari posisi gambar pada konten inline dan kembalikan awal, akhir, tujuan."""
    position = start
    end = start
    target = expected
    if reference:
        located = _locate_reference_image(text, start)
        if located is not None:
            position, end = located
    else:
        located_inline = _locate_inline_image(text, expected, start)
        if located_inline is not None:
            position, end, target = located_inline
    return position, end, target


def image_references(markdown: str) -> tuple[ImageReference, ...]:
    """Kumpulkan referensi gambar di luar code, HTML comment, dan blok ``<pre>``.

    Token ``image`` dari parser Markdown menjadi sumber kebenaran: gambar di
    dalam code fence, indented code, code span, dan HTML comment tidak menjadi
    token, sedangkan inline ``<pre>`` dilewati karena Pandoc memperlakukannya
    sebagai raw HTML. Reference-style tetap dikembalikan dengan
    ``reference=True`` agar validator dapat menolaknya, bukan mengabaikannya.
    Nomor baris mengikuti posisi ``![`` pada sumber Markdown.
    """
    references: list[ImageReference] = []
    for token in MARKDOWN.parse(markdown):
        if token.type != "inline" or token.map is None or not token.children:
            continue
        content = token.content
        pre_spans = _pre_spans(content)
        cursor = 0
        for child in token.children:
            if child.type != "image":
                continue
            resolved = child.attrs.get("src")
            if not isinstance(resolved, str):
                continue
            reference = "label" in child.meta
            position, end, target = _locate_image(content, resolved, reference, cursor)
            cursor = max(cursor, end)
            if any(start <= position < span_end for start, span_end in pre_spans):
                continue
            line = token.map[0] + 1 + content.count("\n", 0, position)
            references.append(ImageReference(line, target, reference))
    return tuple(references)


def _is_remote(target: str) -> bool:
    """True bila tujuan gambar berupa URL atau data URI yang harus ditolak."""
    decoded = unquote(target).strip().casefold()
    return target.strip().casefold().startswith(_REMOTE_PREFIXES) or decoded.startswith(
        _REMOTE_PREFIXES
    )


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


def _has_parent_segment(target: str) -> bool:
    """True bila tujuan memuat segmen ``..`` pada path POSIX atau Windows."""
    return ".." in PurePosixPath(target).parts or ".." in PureWindowsPath(target).parts


def _is_absolute_target(target: str) -> bool:
    """True bila tujuan berupa path absolut atau drive-relative Windows."""
    return (
        target.startswith(("/", "\\"))
        or PurePosixPath(target).is_absolute()
        or PureWindowsPath(target).is_absolute()
        or bool(PureWindowsPath(target).drive)
    )


def _resolve_image(target: str, roots: Sequence[Path]) -> tuple[Path, Path]:
    """Pilih path gambar pertama sesuai urutan resource Pandoc.

    Setiap root diperiksa berurutan. Kandidat yang resolve-nya keluar dari root
    tempat ia ditemukan langsung ditolak, walaupun root berikutnya punya berkas
    valid, karena Pandoc memakai kandidat pertama yang ada. Symlink yang tetap
    berada di dalam root yang sama diperbolehkan.

    Raises:
        ImageAssetError: Path absolut, mengandung ``..``, keluar root, atau
            tidak ditemukan.

    """
    if _is_absolute_target(target):
        raise ImageAssetError("path absolut tidak didukung")
    decoded_target = unquote(target)
    if decoded_target != target and _is_absolute_target(decoded_target):
        raise ImageAssetError("path absolut tidak didukung")
    if _has_parent_segment(decoded_target):
        raise ImageAssetError("path berada di luar root")
    if not roots:
        raise ImageAssetError("resource directory tidak tersedia")
    try:
        resolved_roots = tuple(root.resolve() for root in roots)
    except (OSError, RuntimeError, ValueError) as error:
        raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
    for root, resolved_root in zip(roots, resolved_roots, strict=True):
        try:
            candidate = root / decoded_target
            resolved = candidate.resolve()
        except (OSError, RuntimeError, ValueError) as error:
            raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
        if not resolved.is_relative_to(resolved_root):
            raise ImageAssetError("path berada di luar root")
        if candidate.exists():
            return candidate, resolved_root
    raise ImageAssetError("file tidak ditemukan")


def validate_image_assets(
    markdown: str,
    source: str | Path,
    *,
    resource_dirs: Sequence[str | Path],
) -> None:
    """Validasi setiap gambar lokal dan tolak fence PlantUML.

    ``resource_dirs`` harus sama persis dengan ``--resource-path`` Pandoc,
    termasuk urutannya: direktori pertama menang. Pipeline mengirim workspace
    materialized, folder ``document.md``, lalu direktori aset format. Path
    absolut, path dengan segmen ``..``, reference-style, serta URL/``data:``
    ditolak. Setiap kandidat yang resolve-nya keluar dari root tempat ia
    ditemukan langsung gagal, bukan jatuh ke root berikutnya.

    Raises:
        AssetError: Fence PlantUML ditemukan, atau gambar reference-style,
            remote, tidak ada, berada di luar root, atau bukan PNG/JPEG valid.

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
        if reference.reference:
            raise AssetError(path, reference.line, _REFERENCE_IMAGE_MESSAGE)
        if _is_remote(reference.target):
            raise AssetError(path, reference.line, _REMOTE_IMAGE_MESSAGE)
        try:
            image, root = _resolve_image(reference.target, roots)
            require_image(image, root)
        except ImageAssetError as error:
            raise AssetError(
                path,
                reference.line,
                f"gambar '{reference.target}' tidak valid: {error.reason}",
            ) from error
