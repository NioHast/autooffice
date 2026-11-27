"""Validasi aset gambar lokal untuk DOCX dan deck.

Pemeriksaan mencakup containment path, jenis berkas, ukuran, signature, dan
dimensi gambar PNG/JPEG. Modul ini hanya memakai standard library dan tidak
menulis berkas.
"""

from pathlib import Path

MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_IMAGE_DIMENSION = 20_000

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_JPEG_SOI = b"\xff\xd8"
_JPEG_SOF_MARKERS = frozenset({0xC0, 0xC1, 0xC2})
_JPEG_STANDALONE_MARKERS = frozenset({0x01, *range(0xD0, 0xDA)})
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
_PNG_IHDR_LENGTH = 13
_PNG_MINIMUM_BYTES = len(PNG_SIGNATURE) + 8 + 8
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
    """
    try:
        resolved = _resolve_inside(path, root)
        _validated_dimensions(resolved)
    except ImageAssetError as error:
        return error.reason
    return None


def image_dimensions(path: Path) -> tuple[int, int]:
    """Baca dimensi gambar PNG/JPEG yang valid.

    Raises:
        ImageAssetError: Berkas tidak ditemukan, bukan gambar yang didukung,
            terlalu besar, rusak, terpotong, atau dimensinya di luar batas.

    """
    try:
        resolved = Path(path).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ImageAssetError(f"path tidak dapat di-resolve: {error}") from error
    return _validated_dimensions(resolved)


def require_image(path: Path, root: Path) -> None:
    """Pastikan aset gambar valid atau lempar :class:`ImageAssetError`.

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
    """Baca lebar dan tinggi dari signature dan chunk IHDR PNG."""
    if not data.startswith(PNG_SIGNATURE):
        raise ImageAssetError("signature PNG tidak valid")
    if len(data) < _PNG_MINIMUM_BYTES:
        raise ImageAssetError("PNG terpotong: header IHDR tidak lengkap")
    length = int.from_bytes(data[8:12], "big")
    chunk = data[12:16]
    if chunk != b"IHDR":
        raise ImageAssetError("chunk pertama PNG bukan IHDR")
    if length != _PNG_IHDR_LENGTH:
        raise ImageAssetError(f"panjang IHDR PNG tidak valid: {length}")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def _jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Telusuri segmen JPEG sampai SOF0/SOF1/SOF2 dan baca dimensinya."""
    if not data.startswith(_JPEG_SOI):
        raise ImageAssetError("signature JPEG tidak valid")
    offset = len(_JPEG_SOI)
    while offset < len(data):
        if data[offset] != 0xFF:
            raise ImageAssetError("marker JPEG tidak valid")
        offset = _skip_fill_bytes(data, offset)
        if offset >= len(data):
            raise ImageAssetError("JPEG terpotong: marker tidak lengkap")
        marker = data[offset]
        offset += 1
        if marker == 0x00:
            raise ImageAssetError("marker JPEG tidak valid")
        if marker == _JPEG_EOI:
            raise ImageAssetError("JPEG tidak memuat SOF0/SOF1/SOF2")
        if marker in _JPEG_STANDALONE_MARKERS:
            continue
        dimensions = _jpeg_segment_dimensions(data, offset, marker)
        if dimensions is not None:
            return dimensions
        offset = _jpeg_segment_end(data, offset)
    raise ImageAssetError("JPEG terpotong: SOF0/SOF1/SOF2 tidak ditemukan")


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


def _jpeg_segment_dimensions(
    data: bytes,
    offset: int,
    marker: int,
) -> tuple[int, int] | None:
    """Baca dimensi dari segmen SOF, atau kembalikan ``None`` untuk segmen lain."""
    if marker == _JPEG_SOS:
        raise ImageAssetError("JPEG tidak memuat SOF0/SOF1/SOF2 sebelum scan")
    end = _jpeg_segment_end(data, offset)
    if marker not in _JPEG_SOF_MARKERS:
        return None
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
