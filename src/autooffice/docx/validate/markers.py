"""Marker HTML resmi untuk posisi daftar dan tabel.

Hanya nama Indonesia ini yang dikenali; nama lama/Inggris diabaikan seperti
komentar HTML biasa. Baris marker harus berupa komentar HTML penuh; spasi di
tepi dan huruf besar-kecil diabaikan.
"""

import re

MARKER_NAMES = frozenset(
    {
        "daftar-isi",
        "daftar-tabel",
        "daftar-gambar",
        "daftar-persamaan",
        "daftar-lampiran",
        "tabel-transparan",
        "tabel-tanpa-caption",
    }
)

TABLE_TRANSPARENT_MARKER_NAMES = frozenset({"tabel-transparan"})
TABLE_NO_CAPTION_MARKER_NAMES = frozenset({"tabel-tanpa-caption"})
TABLE_SKIP_MARKER_NAMES = frozenset(
    {*TABLE_TRANSPARENT_MARKER_NAMES, *TABLE_NO_CAPTION_MARKER_NAMES}
)

_MARKER_RE = re.compile(
    r"^[ \t]*<!--[ \t]*(?P<name>"
    + "|".join(re.escape(name) for name in sorted(MARKER_NAMES))
    + r")[ \t]*-->[ \t]*$",
    re.IGNORECASE,
)


def marker_name(line: str) -> str | None:
    """Nama marker resmi bila ``line`` adalah marker penuh, atau ``None``."""

    match = _MARKER_RE.fullmatch(line.rstrip("\r\n"))
    if match is None:
        return None
    return match.group("name").casefold()


__all__ = [
    "MARKER_NAMES",
    "TABLE_NO_CAPTION_MARKER_NAMES",
    "TABLE_SKIP_MARKER_NAMES",
    "TABLE_TRANSPARENT_MARKER_NAMES",
    "marker_name",
]
