"""Transformasi nomor persamaan (kerangka).

Modul ini belum mengubah AST. Implementasi nomor persamaan dan tab kanan
ditambahkan pada tahap filter berikutnya.
"""

from collections.abc import Mapping
from typing import Any


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Kembalikan dokumen tanpa perubahan."""
    return document
