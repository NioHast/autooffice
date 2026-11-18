"""Resolusi ``reference.docx`` dari direktori format.

Format default adalah ``undip-msi``. Pencarian menerima nama format, direktori
format, atau path ``reference.docx`` langsung. Berkas yang tidak ditemukan
dilempar sebagai ``ConfigError`` dengan kode ``CONFIG-REFERENCE``.
"""

from pathlib import Path

from ..errors import ConfigError

__all__ = ["DEFAULT_FORMAT", "REFERENCE_FILENAME", "format_path", "resolve_reference"]

DEFAULT_FORMAT = "undip-msi"
REFERENCE_FILENAME = "reference.docx"
FORMATS_RELATIVE = Path("data") / "formats"


def _package_formats_root() -> Path:
    """Direktori format bawaan engine baru di ``docx_next/data/formats``."""
    return Path(__file__).resolve().parents[1] / FORMATS_RELATIVE


def _formats_root(root: Path | None) -> Path:
    """Direktori format untuk ``root`` eksplisit atau bawaan paket."""
    if root is None:
        return _package_formats_root()
    base = Path(root)
    nested = base / "formats"
    return nested if nested.is_dir() else base


def format_path(format_id: str = DEFAULT_FORMAT, *, root: Path | None = None) -> Path:
    """Kembalikan direktori format, menerima nama format atau path direktori."""
    candidate = Path(format_id)
    if candidate.is_absolute() or len(candidate.parts) > 1 or candidate.is_dir():
        return candidate
    return _formats_root(root) / candidate


def resolve_reference(format_id: str = DEFAULT_FORMAT, *, root: Path | None = None) -> Path:
    """Pilih ``reference.docx`` untuk format dan pastikan berkasnya ada."""
    candidate = Path(format_id)
    if candidate.suffix.lower() == ".docx":
        reference = candidate
    else:
        reference = format_path(format_id, root=root) / REFERENCE_FILENAME
    if not reference.is_file():
        raise ConfigError(
            "CONFIG-REFERENCE",
            f"reference.docx tidak ditemukan untuk format '{format_id}': {reference}",
        )
    return reference
