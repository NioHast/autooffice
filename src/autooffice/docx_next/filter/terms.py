"""Transformasi istilah asing (kerangka).

Modul ini belum mengubah AST. Implementasi style ``ForeignTerm`` dan pembacaan
glosarium ditambahkan pada tahap filter berikutnya.
"""

from collections.abc import Mapping
from typing import Any


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Kembalikan dokumen tanpa perubahan."""
    return document
