"""Port package pass yang dipakai pipeline tanpa bergantung implementasi.

Pipeline hanya berbicara dengan :class:`PackagePort`. Implementasi konkret
berbasis ``lxml`` berada di paket terpisah sehingga jalur build dapat diuji
dengan package pengganti selama implementasi itu belum tersedia.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, runtime_checkable

__all__ = ["PackagePort"]


@runtime_checkable
class PackagePort(Protocol):
    """Operasi package pass yang wajib tersedia bagi pipeline."""

    def open(self, path: str | Path) -> None:
        """Buka paket DOCX dari ``path``."""

    def save(self, path: str | Path) -> None:
        """Simpan paket DOCX ke ``path`` secara atomik."""

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Terapkan ``sectPr`` dan footer untuk setiap peran section."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Pasang definisi numbering heading ``num_id`` pada style Heading1-3."""

    def apply_update_fields(self) -> None:
        """Minta Word memperbarui field saat dokumen dibuka."""

    def verify(self) -> None:
        """Verifikasi section, footer, field, dan footnote sebelum simpan."""
