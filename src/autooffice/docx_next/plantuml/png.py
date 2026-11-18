"""Validasi struktur PNG untuk output dan cache PlantUML.

Pemeriksaan memastikan signature, urutan chunk, CRC, IHDR, IDAT, dan IEND
lengkap sehingga PNG rusak atau terpotong tidak pernah dipakai ulang. Modul ini
tidak memanggil PlantUML dan tidak menulis berkas.
"""

import zlib
from dataclasses import dataclass
from pathlib import Path

from .constants import MAX_OUTPUT_BYTES
from .errors import PlantUmlError

__all__ = ["png_file_problem", "png_problem"]

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_HEADER_SIZE = 13
_PNG_MAX_CHUNK_LENGTH = 0x7FFFFFFF
_PNG_BIT_DEPTHS = {
    0: frozenset({1, 2, 4, 8, 16}),
    2: frozenset({8, 16}),
    3: frozenset({1, 2, 4, 8}),
    4: frozenset({8, 16}),
    6: frozenset({8, 16}),
}


@dataclass(frozen=True, slots=True)
class _Chunk:
    chunk_type: bytes
    payload: bytes
    end: int


def _read_chunk(data: bytes, position: int) -> _Chunk | str:
    """Baca satu chunk lengkap beserta CRC; ``str`` berarti alasan rusak."""

    if len(data) - position < 8:
        return "chunk terpotong"
    length = int.from_bytes(data[position : position + 4], "big")
    chunk_type = data[position + 4 : position + 8]
    position += 8
    if length > _PNG_MAX_CHUNK_LENGTH:
        return "panjang chunk tidak valid"
    if len(chunk_type) != 4 or not chunk_type.isalpha():
        return "tipe chunk tidak valid"

    end = position + length
    if end > len(data):
        return "chunk terpotong"
    payload = data[position:end]
    if len(data) - end < 4:
        return "CRC terpotong"
    stored_crc = int.from_bytes(data[end : end + 4], "big")
    expected_crc = zlib.crc32(payload, zlib.crc32(chunk_type)) & 0xFFFFFFFF
    if stored_crc != expected_crc:
        return f"CRC chunk {chunk_type.decode('ascii', 'replace')} rusak"
    return _Chunk(chunk_type=chunk_type, payload=payload, end=end + 4)


def _ihdr_problem(payload: bytes) -> str | None:
    """Periksa field IHDR: dimensi, color type, bit depth, dan metode."""

    width = int.from_bytes(payload[0:4], "big")
    height = int.from_bytes(payload[4:8], "big")
    bit_depth = payload[8]
    color_type = payload[9]
    compression = payload[10]
    filter_method = payload[11]
    interlace = payload[12]
    if width == 0 or height == 0:
        return "dimensi IHDR nol"
    allowed_depths = _PNG_BIT_DEPTHS.get(color_type)
    if allowed_depths is None:
        return "color type IHDR tidak valid"
    if bit_depth not in allowed_depths:
        return "bit depth IHDR tidak valid"
    if compression != 0:
        return "compression IHDR tidak valid"
    if filter_method != 0:
        return "filter IHDR tidak valid"
    if interlace not in {0, 1}:
        return "interlace IHDR tidak valid"
    return None


def _iend_problem(chunk: _Chunk, data_length: int, seen_idat: bool) -> str | None:
    """Validasi chunk IEND terakhir."""

    if chunk.payload:
        return "IEND tidak valid"
    if not seen_idat:
        return "IDAT tidak ditemukan"
    if chunk.end != data_length:
        return "data setelah IEND"
    return None


def _chunk_header_problem(chunk: _Chunk, first: bool) -> str | None:
    """Validasi urutan IHDR sebelum chunk lain diproses."""

    if first:
        if chunk.chunk_type != b"IHDR" or len(chunk.payload) != _PNG_HEADER_SIZE:
            return "IHDR tidak valid"
        return _ihdr_problem(chunk.payload)
    if chunk.chunk_type == b"IHDR":
        return "IHDR ganda"
    return None


def _chunks_problem(data: bytes) -> str | None:
    """Telusuri chunk PNG setelah signature sampai IEND."""

    position = 0
    first = True
    seen_idat = False
    while position < len(data):
        chunk = _read_chunk(data, position)
        if isinstance(chunk, str):
            return chunk
        problem = _chunk_header_problem(chunk, first)
        if problem is not None:
            return problem
        first = False
        if chunk.chunk_type == b"IDAT":
            seen_idat = True
        if chunk.chunk_type == b"IEND":
            return _iend_problem(chunk, len(data), seen_idat)
        position = chunk.end
    return "IEND tidak ditemukan"


def png_problem(data: bytes) -> str | None:
    """Periksa struktur chunk PNG dan kembalikan alasan bila tidak lengkap."""

    if not data.startswith(_PNG_SIGNATURE):
        return "signature bukan PNG"
    return _chunks_problem(data[len(_PNG_SIGNATURE) :])


def png_file_problem(path: Path) -> str | None:
    """Validasi PNG yang sudah ada di disk sebelum dipakai ulang."""

    try:
        size = path.stat().st_size
    except OSError as exc:
        return f"tidak dapat dibaca ({exc})"
    if size > MAX_OUTPUT_BYTES:
        return f"melebihi batas {MAX_OUTPUT_BYTES} byte"
    try:
        data = path.read_bytes()
    except OSError as exc:
        return f"tidak dapat dibaca ({exc})"
    return png_problem(data)


def discard_invalid_png(path: Path) -> None:
    """Hapus PNG lama yang tidak valid agar dapat dirender ulang."""

    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menghapus PNG PlantUML tidak valid {path}: {exc}",
            code="PLANTUML-OUTPUT",
        ) from exc
