"""Penamaan path artefak build DOCX."""

from pathlib import Path

__all__ = ["PANDOC_INTERMEDIATE_SUFFIX", "intermediate_path"]

PANDOC_INTERMEDIATE_SUFFIX = ".pandoc.docx"


def intermediate_path(destination: Path) -> Path:
    """Path DOCX mentah Pandoc di direktori yang sama dengan ``destination``.

    Nama memakai stem penuh ``destination``, sehingga titik di dalam nama
    laporan dipertahankan dan tidak dianggap sebagai ekstensi.
    """
    return destination.with_name(f"{destination.stem}{PANDOC_INTERMEDIATE_SUFFIX}")
