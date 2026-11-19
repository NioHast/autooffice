"""Sanitasi custom properties DOCX agar tidak memuat path absolut.

Pandoc menulis nilai metadata seperti ``csl`` dan ``bibliography`` ke
``docProps/custom.xml`` apa adanya. Bila pipeline mengirim path absolut, nilai
itu membuat byte DOCX bergantung pada lokasi checkout. Modul ini mengganti
nilai properti yang seluruhnya berupa path absolut dengan basename sebelum
paket disimpan; properti tanpa nama berkas dihapus.

Sanitasi berlaku untuk semua nilai string (``vt:lpstr`` dan ``vt:lpwstr``),
termasuk properti custom milik pengguna. Backslash dinormalisasi menjadi slash
hanya untuk pengujian bentuk path. URI ``file:///...`` dan path
protocol-relative atau UNC ``//host/...`` sengaja dibiarkan utuh, begitu pula
path drive-relative seperti ``C:foo``. Nilai di dalam ``vt:vector`` tidak
disentuh.
"""

import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .docx import DocumentPackage

__all__ = [
    "CUSTOM_PROPERTIES_CONTENT_TYPE",
    "CUSTOM_PROPERTIES_PART",
    "CUSTOM_PROPERTIES_RELATIONSHIP",
    "sanitize_custom_properties",
]

CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
CUSTOM_PROPERTIES_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.custom-properties+xml"
)
CUSTOM_PROPERTIES_RELATIONSHIP = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
)
CUSTOM_PROPERTIES_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"

_PROPERTY = f"{{{CUSTOM_PROPERTIES_NS}}}property"
_STRING_TAGS = frozenset({f"{{{VT_NS}}}lpstr", f"{{{VT_NS}}}lpwstr"})
_DRIVE_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")
_URI_OR_UNC = ("//", "file://")


def _normalized_path(value: str) -> str:
    """Bentuk path dengan backslash menjadi slash untuk pengujian bentuk."""
    return value.strip().replace("\\", "/")


def _is_absolute_path(value: str) -> bool:
    """True bila seluruh nilai berupa path absolut Windows atau POSIX."""
    text = value.strip()
    if not text:
        return False
    normalized = _normalized_path(text)
    if normalized.startswith(_URI_OR_UNC):
        return False
    return (
        PureWindowsPath(normalized).is_absolute()
        or _DRIVE_ABSOLUTE.match(normalized) is not None
        or PurePosixPath(normalized).is_absolute()
    )


def _path_basename(value: str) -> str:
    """Kembalikan nama berkas dari path absolut tanpa mengubah isi lain."""
    normalized = _normalized_path(value)
    if _DRIVE_ABSOLUTE.match(normalized) is not None or PureWindowsPath(normalized).is_absolute():
        return PureWindowsPath(normalized).name
    return PurePosixPath(normalized).name


def _sanitize_value(value: str) -> str | None:
    """Ganti path absolut dengan basename; ``None`` bila properti harus dihapus."""
    if not _is_absolute_path(value):
        return value
    return _path_basename(value) or None


def sanitize_custom_properties(package: DocumentPackage) -> bool:
    """Sanitasi nilai string di ``docProps/custom.xml`` pada paket.

    Hanya nilai string yang seluruhnya berupa path absolut yang diubah; nilai
    ``None`` dilewati tanpa menyentuh part. Nama, urutan, ``pid``, ``fmtid``,
    tipe nilai, ``vt:vector``, dan properti non-path tidak disentuh. Fungsi
    mengembalikan ``True`` bila part berubah sehingga pemanggil dapat menandai
    paket kotor.
    """
    if not package.has_part(CUSTOM_PROPERTIES_PART):
        return False
    root = package.xml(CUSTOM_PROPERTIES_PART)
    changed = False
    for property_element in list(root.findall(_PROPERTY)):
        for child in property_element:
            if child.tag not in _STRING_TAGS or child.text is None:
                continue
            sanitized = _sanitize_value(child.text)
            if sanitized is None:
                root.remove(property_element)
                changed = True
                break
            if sanitized != child.text:
                child.text = sanitized
                changed = True
    if changed:
        package.touch(CUSTOM_PROPERTIES_PART)
    return changed
