"""Hierarki error mesin DOCX generasi baru.

Semua kegagalan engine ``docx_next`` membawa kode stabil yang dapat dipakai
pemanggil untuk membedakan jenis kesalahan tanpa membaca teks pesan. Modul ini
tidak mewarisi error pipeline lama dan tidak melakukan I/O.
"""

__all__ = ["ConfigError", "DocxNextError", "FilterError", "PipelineError"]


class DocxNextError(Exception):
    """Error dasar engine DOCX generasi baru dengan kode dan pesan stabil."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class ConfigError(DocxNextError):
    """Kesalahan konfigurasi front matter atau aset format."""


class FilterError(DocxNextError):
    """Kesalahan input, node, atau output filter Pandoc."""


class PipelineError(DocxNextError):
    """Kesalahan urutan build, pemanggilan Pandoc, atau package pass."""
