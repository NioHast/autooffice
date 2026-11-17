"""Transformasi front matter menjadi blok dokumen (kerangka).

Modul ini belum mengubah AST. Implementasi blok cover dan halaman front matter
ditambahkan pada tahap filter berikutnya.
"""

from collections.abc import Mapping
from typing import Any


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Kembalikan dokumen tanpa perubahan."""
    return document
