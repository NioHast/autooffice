"""Validasi aset gambar lokal untuk DOCX dan deck.

Pemeriksaan mencakup containment path, jenis berkas, ukuran, struktur PNG/JPEG
(chunk dan CRC, IDAT/IEND, marker sampai EOI), serta dimensi gambar. Modul ini
hanya memakai standard library dan tidak menulis berkas.
"""

import zlib
from pathlib import Path

MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_IMAGE_DIMENSION = 20_000

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_IHDR = b"IHDR"
_PNG_IDAT = b"IDAT"
_PNG_IEND = b"IEND"
_PNG_CHUNK_HEADER_BYTES = 8
_PNG_CHUNK_CRC_BYTES = 4
_PNG_IHDR_LENGTH = 13
_PNG_MAX_CHUNK_LENGTH = 0x7FFFFFFF
_PNG_TYPE_BYTES = frozenset({*range(ord("A"), ord("Z") + 1), *range(ord("a"), ord("z") + 1)})
_JPEG_SOI = b"\xff\xd8"
_JPEG_SOF_MARKERS = frozenset({0xC0, 0xC1, 0xC2})
_JPEG_STANDALONE_MARKERS = frozenset({0x01, *range(0xD0, 0xDA)})
_JPEG_RESTART_MARKERS = frozenset(range(0xD0, 0xD8))
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
_JPEG_SOF_MINIMUM_LENGTH = 7
_JPEG_SOS = 0xDA
_JPEG_EOI = 0xD9


class ImageAssetError(ValueError):
    """Aset gambar tidak valid dengan alasan yang dapat ditampilkan."""

    reason: str

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def image_problem(path: Path, root: Path) -> str | None:
    """Kembalikan alasan aset gambar tidak valid, atau ``None`` bila valid.

    ``root`` dan ``path`` di-resolve lebih dulu agar symlink yang keluar dari
    ``root`` ditolak. Berkas wajib berupa file regular dengan ekstensi PNG,
    JPG, atau JPEG, berukuran paling banyak 32 MiB, dan berdimensi 1..20000
    piksel pada kedua sisi.

    PNG wajib memiliki signature, chunk IHDR pertama berukuran 13 byte, CRC
    yang cocok untuk setiap chunk, minimal satu IDAT, dan IEND berukuran 0
    tanpa data setelahnya. JPEG wajib memiliki SOI, SOF0/SOF1/SOF2 sebelum
    SOS, minimal satu SOS, dan EOI setelah scan.
    """
    try:
        resolved = _resolve_inside(path, root)
        _validated_dimensions(resolved)
    except ImageAssetError as error:
        return error.reason
    return None


def image_dimensions(path: Path) -> tuple[int, int]:
    """Baca dimensi gambar PNG/JPEG yang lolos validasi struktur.

    Raises:
        ImageAssetError: Berkas tidak ditemukan, bukan gambar yang didukung,
            terlalu besar, strukturnya rusak atau terpotong (termasuk CRC
            salah, IDAT/IEND hilang, atau EOI hilang), atau dimensinya di luar
            batas.

    """
    try:
        resolved = Path(path).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
    return _validated_dimensions(resolved)


def require_image(path: Path, root: Path) -> None:
    """Pastikan aset gambar valid atau lempar :class:`ImageAssetError`.

    Valid berarti path berada di dalam ``root``, ekstensinya PNG/JPG/JPEG,
    ukurannya tidak melebihi 32 MiB, struktur PNG/JPEG lengkap sampai IEND atau
    EOI, dan dimensinya 1..20000 piksel.

    Raises:
        ImageAssetError: Alasan dari :func:`image_problem`.

    """
    problem = image_problem(path, root)
    if problem is not None:
        raise ImageAssetError(problem)


def _resolve_inside(path: Path, root: Path) -> Path:
    """Resolve ``path`` dan pastikan hasilnya berada di dalam ``root``."""
    try:
        resolved_root = Path(root).resolve()
        resolved = Path(path).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
    if not resolved.is_relative_to(resolved_root):
        raise ImageAssetError("path berada di luar root")
    return resolved


def _validated_dimensions(path: Path) -> tuple[int, int]:
    """Validasi berkas gambar dan kembalikan dimensinya."""
    problem = _file_problem(path)
    if problem is not None:
        raise ImageAssetError(problem)
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ImageAssetError(f"file tidak dapat dibaca: {error}") from error
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageAssetError(f"ukuran file {len(data)} byte melebihi batas {MAX_IMAGE_BYTES} byte")
    if path.suffix.lower() == ".png":
        width, height = _png_dimensions(data)
    else:
        width, height = _jpeg_dimensions(data)
    problem = _dimension_problem(width, height)
    if problem is not None:
        raise ImageAssetError(problem)
    return width, height


def _file_problem(path: Path) -> str | None:
    """Periksa keberadaan, jenis, ekstensi, dan ukuran berkas."""
    if not path.is_file():
        if path.exists():
            return "path bukan file regular"
        return "file tidak ditemukan"
    suffix = path.suffix.lower()
    if suffix not in _IMAGE_SUFFIXES:
        label = suffix if suffix else "(tanpa ekstensi)"
        return f"ekstensi {label} tidak didukung; gunakan .png, .jpg, atau .jpeg"
    try:
        size = path.stat().st_size
    except OSError as error:
        return f"file tidak dapat dibaca: {error}"
    if size > MAX_IMAGE_BYTES:
        return f"ukuran file {size} byte melebihi batas {MAX_IMAGE_BYTES} byte"
    return None


def _dimension_problem(width: int, height: int) -> str | None:
    """Periksa batas dimensi gambar."""
    if width < 1 or height < 1:
        return f"dimensi gambar tidak valid: {width}x{height}"
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        return f"dimensi {width}x{height} melebihi batas {MAX_IMAGE_DIMENSION} px"
    return None


def _png_dimensions(data: bytes) -> tuple[int, int]:
    """Telusuri seluruh chunk PNG, verifikasi CRC, dan baca dimensi IHDR."""
    if not data.startswith(PNG_SIGNATURE):
        raise ImageAssetError("signature PNG tidak valid")
    offset = len(PNG_SIGNATURE)
    width = 0
    height = 0
    first_chunk = True
    seen_idat = False
    while True:
        if offset >= len(data):
            raise ImageAssetError("PNG terpotong: chunk IEND tidak ditemukan")
        if len(data) - offset < _PNG_CHUNK_HEADER_BYTES:
            raise ImageAssetError("PNG terpotong: header chunk tidak lengkap")
        length = int.from_bytes(data[offset : offset + 4], "big")
        chunk_type = data[offset + 4 : offset + 8]
        offset += _PNG_CHUNK_HEADER_BYTES
        if length > _PNG_MAX_CHUNK_LENGTH:
            raise ImageAssetError(f"panjang chunk PNG tidak valid: {length}")
        if any(byte not in _PNG_TYPE_BYTES for byte in chunk_type):
            raise ImageAssetError(f"tipe chunk PNG tidak valid: {chunk_type!r}")
        label = chunk_type.decode("ascii")
        if first_chunk:
            if chunk_type != _PNG_IHDR:
                raise ImageAssetError("chunk pertama PNG bukan IHDR")
            if length != _PNG_IHDR_LENGTH:
                raise ImageAssetError(f"panjang IHDR PNG tidak valid: {length}")
        elif chunk_type == _PNG_IHDR:
            raise ImageAssetError("chunk IHDR PNG muncul lebih dari sekali")
        if chunk_type == _PNG_IEND and length != 0:
            raise ImageAssetError(f"panjang IEND PNG tidak valid: {length}")
        data_end = offset + length
        crc_end = data_end + _PNG_CHUNK_CRC_BYTES
        if crc_end > len(data):
            raise ImageAssetError(f"PNG terpotong: chunk {label} tidak lengkap")
        stored_crc = int.from_bytes(data[data_end:crc_end], "big")
        actual_crc = zlib.crc32(data[offset:data_end], zlib.crc32(chunk_type)) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise ImageAssetError(f"CRC chunk {label} PNG tidak valid")
        offset = crc_end
        if first_chunk:
            width = int.from_bytes(data[16:20], "big")
            height = int.from_bytes(data[20:24], "big")
            first_chunk = False
        elif chunk_type == _PNG_IDAT:
            seen_idat = True
        elif chunk_type == _PNG_IEND:
            if not seen_idat:
                raise ImageAssetError("PNG tidak memuat chunk IDAT")
            if offset != len(data):
                raise ImageAssetError("PNG memiliki chunk setelah IEND")
            return width, height


def _jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Telusuri marker JPEG, validasi scan, dan baca dimensi SOF."""
    if not data.startswith(_JPEG_SOI):
        raise ImageAssetError("signature JPEG tidak valid")
    offset = len(_JPEG_SOI)
    width = 0
    height = 0
    seen_sof = False
    seen_sos = False
    in_scan = False
    while True:
        if in_scan:
            offset, marker = _jpeg_scan_marker(data, offset)
            in_scan = False
        else:
            offset, marker = _jpeg_next_marker(data, offset, seen_sof=seen_sof, seen_sos=seen_sos)
        if marker == 0x00:
            raise ImageAssetError("marker JPEG tidak valid")
        if marker == _JPEG_EOI:
            if not seen_sof:
                raise ImageAssetError("JPEG tidak memuat SOF0/SOF1/SOF2")
            if not seen_sos:
                raise ImageAssetError("JPEG tidak memuat scan SOS")
            return width, height
        if marker in _JPEG_STANDALONE_MARKERS:
            continue
        if marker == _JPEG_SOS and not seen_sof:
            raise ImageAssetError("JPEG tidak memuat SOF0/SOF1/SOF2 sebelum scan")
        end = _jpeg_segment_end(data, offset)
        if marker in _JPEG_SOF_MARKERS:
            width, height = _jpeg_sof_dimensions(data, offset, end)
            seen_sof = True
        elif marker == _JPEG_SOS:
            seen_sos = True
            in_scan = True
        offset = end


def _jpeg_next_marker(
    data: bytes,
    offset: int,
    *,
    seen_sof: bool,
    seen_sos: bool,
) -> tuple[int, int]:
    """Baca marker JPEG berikutnya dan kembalikan posisi setelah kodenya."""
    if offset >= len(data):
        if not seen_sof:
            raise ImageAssetError("JPEG terpotong: SOF0/SOF1/SOF2 tidak ditemukan")
        if not seen_sos:
            raise ImageAssetError("JPEG terpotong: scan SOS tidak ditemukan")
        raise ImageAssetError("JPEG terpotong: EOI tidak ditemukan")
    if data[offset] != 0xFF:
        raise ImageAssetError("marker JPEG tidak valid")
    offset = _skip_fill_bytes(data, offset)
    if offset >= len(data):
        raise ImageAssetError("JPEG terpotong: marker tidak lengkap")
    return offset + 1, data[offset]


def _jpeg_scan_marker(data: bytes, offset: int) -> tuple[int, int]:
    """Cari marker berikutnya setelah SOS, abaikan stuffing dan RSTn."""
    index = offset
    while index < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        index = _skip_fill_bytes(data, index)
        if index >= len(data):
            break
        marker = data[index]
        index += 1
        if marker == 0x00 or marker in _JPEG_RESTART_MARKERS:
            continue
        return index, marker
    raise ImageAssetError("JPEG terpotong: EOI tidak ditemukan")


def _skip_fill_bytes(data: bytes, offset: int) -> int:
    """Lewati byte ``0xFF`` pengisi sebelum kode marker."""
    while offset < len(data) and data[offset] == 0xFF:
        offset += 1
    return offset


def _jpeg_segment_end(data: bytes, offset: int) -> int:
    """Hitung akhir segmen JPEG dan pastikan panjangnya masuk ke dalam berkas."""
    if offset + 2 > len(data):
        raise ImageAssetError("JPEG terpotong: panjang segmen tidak lengkap")
    length = int.from_bytes(data[offset : offset + 2], "big")
    if length < 2:
        raise ImageAssetError(f"panjang segmen JPEG tidak valid: {length}")
    end = offset + length
    if end > len(data):
        raise ImageAssetError("JPEG terpotong: segmen melewati akhir file")
    return end


def _jpeg_sof_dimensions(data: bytes, offset: int, end: int) -> tuple[int, int]:
    """Baca dimensi dari segmen SOF yang sudah divalidasi batasnya."""
    length = end - offset
    if length < _JPEG_SOF_MINIMUM_LENGTH:
        raise ImageAssetError(f"panjang segmen SOF JPEG tidak valid: {length}")
    height = int.from_bytes(data[offset + 3 : offset + 5], "big")
    width = int.from_bytes(data[offset + 5 : offset + 7], "big")
    return width, height


__all__ = [
    "MAX_IMAGE_BYTES",
    "MAX_IMAGE_DIMENSION",
    "PNG_SIGNATURE",
    "ImageAssetError",
    "image_dimensions",
    "image_problem",
    "require_image",
]
