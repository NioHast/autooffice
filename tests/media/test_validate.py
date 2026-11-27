"""Tes validasi aset gambar PNG/JPEG bersama."""

import struct
import zlib
from pathlib import Path

import pytest

from autooffice.media import (
    MAX_IMAGE_BYTES,
    MAX_IMAGE_DIMENSION,
    ImageAssetError,
    image_dimensions,
    image_problem,
    require_image,
    validate,
)

pytestmark = pytest.mark.unit

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SOF0 = 0xC0
JPEG_SOF1 = 0xC1
JPEG_SOF2 = 0xC2
JPEG_SCAN = b"\x00\x01\xff\x00\x02\xff\xd0\x03"


def _ihdr_data(width: int, height: int) -> bytes:
    """Bentuk payload IHDR RGB 8-bit."""
    return struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)


def _idat_data(width: int, height: int) -> bytes:
    """Bentuk stream IDAT dengan satu filter byte per baris."""
    row = b"\x00" + b"\xff\xff\xff" * width
    return zlib.compress(row * height)


def png_chunk(kind: bytes, data: bytes, *, corrupt_crc: bool = False) -> bytes:
    """Bentuk satu chunk PNG lengkap dengan CRC, atau CRC yang dirusak."""
    checksum = zlib.crc32(kind + data) & 0xFFFFFFFF
    if corrupt_crc:
        checksum ^= 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)


def png_ihdr(width: int, height: int, *, corrupt_crc: bool = False) -> bytes:
    """Bentuk chunk IHDR dengan dimensi yang diminta."""
    return png_chunk(b"IHDR", _ihdr_data(width, height), corrupt_crc=corrupt_crc)


def png_idat(width: int, height: int, *, corrupt_crc: bool = False) -> bytes:
    """Bentuk chunk IDAT dengan data piksel yang dapat didekompresi."""
    return png_chunk(b"IDAT", _idat_data(width, height), corrupt_crc=corrupt_crc)


def png_iend(*, corrupt_crc: bool = False) -> bytes:
    """Bentuk chunk IEND kosong."""
    return png_chunk(b"IEND", b"", corrupt_crc=corrupt_crc)


def png_from_chunks(*chunks: bytes) -> bytes:
    """Gabungkan signature PNG dengan chunk yang diberikan."""
    return PNG_SIGNATURE + b"".join(chunks)


def png_bytes(width: int, height: int) -> bytes:
    """Bentuk PNG valid lengkap: signature, IHDR, IDAT, dan IEND."""
    return png_from_chunks(png_ihdr(width, height), png_idat(width, height), png_iend())


def jpeg_sof(width: int, height: int, *, marker: int = JPEG_SOF0) -> bytes:
    """Bentuk segmen SOF dengan satu komponen."""
    frame = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(frame) + 2) + frame


def jpeg_sos() -> bytes:
    """Bentuk segmen SOS dengan satu komponen."""
    header = b"\x01" + b"\x01\x00" + b"\x00\x3f\x00"
    return b"\xff\xda" + struct.pack(">H", len(header) + 2) + header


def jpeg_bytes(
    width: int,
    height: int,
    *,
    marker: int = JPEG_SOF0,
    eoi: bool = True,
    scan: bytes = JPEG_SCAN,
) -> bytes:
    """Bentuk JPEG lengkap dengan APP0, SOF, SOS, scan, dan EOI."""
    app0 = b"\xff\xe0" + struct.pack(">H", 4) + b"\x00\x00"
    data = b"\xff\xd8" + app0 + jpeg_sof(width, height, marker=marker) + jpeg_sos() + scan
    if eoi:
        data += b"\xff\xd9"
    return data


def write_image(tmp_path: Path, name: str, data: bytes) -> Path:
    """Tulis bytes gambar ke ``tmp_path`` dan kembalikan path-nya."""
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_valid_png_reports_no_problem_and_returns_dimensions(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", png_bytes(640, 480))

    assert image_problem(path, tmp_path) is None
    assert image_dimensions(path) == (640, 480)
    require_image(path, tmp_path)


@pytest.mark.parametrize("marker", [JPEG_SOF0, JPEG_SOF1, JPEG_SOF2])
def test_valid_jpeg_reports_no_problem_and_returns_dimensions(
    tmp_path: Path,
    marker: int,
) -> None:
    path = write_image(tmp_path, "foto.jpg", jpeg_bytes(800, 600, marker=marker))

    assert image_problem(path, tmp_path) is None
    assert image_dimensions(path) == (800, 600)


def test_missing_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "hilang.png"

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "tidak ditemukan" in reason
    with pytest.raises(ImageAssetError, match="tidak ditemukan") as caught:
        require_image(path, tmp_path)
    assert caught.value.reason == reason


def test_path_outside_root_rejected(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    path = write_image(tmp_path, "luar.png", png_bytes(2, 2))

    reason = image_problem(path, root)

    assert reason is not None
    assert "di luar root" in reason


def test_symlink_outside_root_rejected(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = write_image(tmp_path, "luar.png", png_bytes(2, 2))
    link = root / "foto.png"
    try:
        link.symlink_to(outside)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink tidak tersedia: {exc}")

    reason = image_problem(link, root)

    assert reason is not None
    assert "di luar root" in reason


def test_directory_rejected(tmp_path: Path) -> None:
    directory = tmp_path / "folder.png"
    directory.mkdir()

    reason = image_problem(directory, tmp_path)

    assert reason is not None
    assert "bukan file" in reason


def test_invalid_png_signature_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", b"GIF89a" + b"\x00" * 32)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "signature PNG" in reason


def test_invalid_jpeg_signature_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", png_bytes(2, 2))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "signature JPEG" in reason


def test_truncated_png_rejected(tmp_path: Path) -> None:
    path = write_image(
        tmp_path,
        "foto.png",
        PNG_SIGNATURE + struct.pack(">I", 13) + b"IHDR" + b"\x00\x00",
    )

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason


def test_png_without_ihdr_first_chunk_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", png_from_chunks(png_chunk(b"IDAT", b"data")))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "IHDR" in reason


def test_png_with_invalid_ihdr_length_rejected(tmp_path: Path) -> None:
    path = write_image(
        tmp_path,
        "foto.png",
        png_from_chunks(png_chunk(b"IHDR", b"\x00" * 12)),
    )

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "panjang IHDR" in reason


def test_png_without_idat_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", png_from_chunks(png_ihdr(2, 2), png_iend()))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "IDAT" in reason


def test_png_without_iend_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", png_from_chunks(png_ihdr(2, 2), png_idat(2, 2)))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason
    assert "IEND" in reason


def test_png_chunk_after_iend_rejected(tmp_path: Path) -> None:
    data = png_from_chunks(
        png_ihdr(2, 2),
        png_idat(2, 2),
        png_iend(),
        png_chunk(b"IDAT", b"ekstra"),
    )
    path = write_image(tmp_path, "foto.png", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "setelah IEND" in reason


def test_png_with_nonzero_iend_length_rejected(tmp_path: Path) -> None:
    data = png_from_chunks(png_ihdr(2, 2), png_idat(2, 2), png_chunk(b"IEND", b"x"))
    path = write_image(tmp_path, "foto.png", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "panjang IEND" in reason


@pytest.mark.parametrize("chunk", [b"IHDR", b"IDAT", b"IEND"])
def test_png_crc_mismatch_rejected(tmp_path: Path, chunk: bytes) -> None:
    data = png_from_chunks(
        png_ihdr(2, 2, corrupt_crc=chunk == b"IHDR"),
        png_idat(2, 2, corrupt_crc=chunk == b"IDAT"),
        png_iend(corrupt_crc=chunk == b"IEND"),
    )
    path = write_image(tmp_path, "foto.png", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "CRC" in reason


def test_png_with_invalid_chunk_type_rejected(tmp_path: Path) -> None:
    data = png_from_chunks(png_ihdr(2, 2), png_chunk(b"\x00\x00\x00\x00", b""))
    path = write_image(tmp_path, "foto.png", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "tipe chunk" in reason


def test_zero_dimension_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.png", png_bytes(0, 10))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "dimensi" in reason
    assert "0x10" in reason


def test_dimension_above_limit_rejected(tmp_path: Path) -> None:
    path = write_image(
        tmp_path,
        "foto.png",
        png_bytes(MAX_IMAGE_DIMENSION + 1, 10),
    )

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "melebihi batas" in reason


def test_gif_extension_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.gif", png_bytes(2, 2))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "ekstensi" in reason
    assert ".gif" in reason


def test_uppercase_png_extension_accepted(tmp_path: Path) -> None:
    path = write_image(tmp_path, "FOTO.PNG", png_bytes(5, 7))

    assert image_problem(path, tmp_path) is None
    assert image_dimensions(path) == (5, 7)


def test_oversized_file_rejected(tmp_path: Path) -> None:
    path = tmp_path / "besar.png"
    with path.open("wb") as handle:
        handle.truncate(MAX_IMAGE_BYTES + 1)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "melebihi batas" in reason


def test_jpeg_without_sof_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xd9")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "SOF" in reason


def test_truncated_jpeg_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xe0\x00")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason


def test_jpeg_sos_before_sof_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xda\x00\x02")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "SOF" in reason


def test_jpeg_segment_beyond_file_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xe0\x00\x10\x00")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason


def test_jpeg_invalid_segment_length_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xe0\x00\x01")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "panjang segmen" in reason


def test_jpeg_short_sof_segment_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\xc0\x00\x02")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "panjang segmen SOF" in reason


def test_jpeg_without_sos_rejected(tmp_path: Path) -> None:
    data = b"\xff\xd8" + jpeg_sof(30, 20) + b"\xff\xd9"
    path = write_image(tmp_path, "foto.jpg", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "SOS" in reason


def test_jpeg_without_eoi_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", jpeg_bytes(800, 600, eoi=False))

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason
    assert "EOI" in reason


def test_jpeg_sos_with_truncated_scan_rejected(tmp_path: Path) -> None:
    data = b"\xff\xd8" + jpeg_sof(30, 20) + b"\xff\xda\x00\x10\x01\x01"
    path = write_image(tmp_path, "foto.jpg", data)

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "terpotong" in reason


def test_jpeg_invalid_marker_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8X")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "marker JPEG" in reason


def test_jpeg_zero_marker_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff\x00")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "marker JPEG" in reason


def test_unreadable_file_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = write_image(tmp_path, "foto.png", png_bytes(2, 2))
    original_read_bytes = Path.read_bytes

    def broken_read_bytes(self: Path) -> bytes:
        if self.name == "foto.png":
            raise PermissionError("akses ditolak")
        return original_read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", broken_read_bytes)
    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "tidak dapat dibaca" in reason


def test_unresolvable_path_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_resolve = Path.resolve

    def broken_resolve(self: Path, *args: object, **kwargs: object) -> Path:
        if self.name == "rusak.png":
            raise ValueError("embedded null byte")
        return original_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", broken_resolve)
    reason = image_problem(tmp_path / "rusak.png", tmp_path)

    assert reason is not None
    assert "resolve" in reason


def test_image_dimensions_reports_unresolvable_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_resolve = Path.resolve

    def broken_resolve(self: Path, *args: object, **kwargs: object) -> Path:
        if self.name == "rusak.png":
            raise ValueError("embedded null byte")
        return original_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", broken_resolve)

    with pytest.raises(ImageAssetError, match="resolve") as caught:
        image_dimensions(tmp_path / "rusak.png")

    assert "embedded null byte" in caught.value.reason


def test_jpeg_marker_without_code_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8\xff")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "marker tidak lengkap" in reason


def test_jpeg_standalone_marker_before_sof_accepted(tmp_path: Path) -> None:
    data = b"\xff\xd8\xff\xd0" + jpeg_bytes(10, 20)[2:]
    path = write_image(tmp_path, "foto.jpg", data)

    assert image_problem(path, tmp_path) is None
    assert image_dimensions(path) == (10, 20)


def test_jpeg_soi_only_rejected(tmp_path: Path) -> None:
    path = write_image(tmp_path, "foto.jpg", b"\xff\xd8")

    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "SOF" in reason


def test_read_growth_beyond_limit_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = write_image(tmp_path, "foto.png", png_bytes(2, 2))

    def grown_read_bytes(self: Path) -> bytes:
        return b"x" * 65

    monkeypatch.setattr(validate, "MAX_IMAGE_BYTES", 64)
    monkeypatch.setattr(Path, "read_bytes", grown_read_bytes)
    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "melebihi batas" in reason


def test_stat_error_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = write_image(tmp_path, "foto.png", png_bytes(2, 2))
    original_stat = Path.stat

    def broken_stat(self: Path, *args: object, **kwargs: object) -> object:
        if self.name == "foto.png":
            raise PermissionError("akses ditolak")
        return original_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "stat", broken_stat)
    reason = image_problem(path, tmp_path)

    assert reason is not None
    assert "tidak dapat dibaca" in reason
