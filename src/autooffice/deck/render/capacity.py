"""Estimasi kapasitas visual blok code dan quote.

Modul ini adalah satu-satunya tempat konstanta metrik perkiraan. Nilai di
bawah bukan pembacaan font runtime: keduanya adalah estimasi konservatif lebar
rata-rata glyph relatif terhadap ukuran font. Code memakai font monospace,
sehingga 0,6 em per sel cukup untuk seluruh glyph ASCII umum. Quote memakai
Arial, sehingga 0,5 em per karakter adalah rata-rata konservatif untuk prosa
campuran. Karakter East Asian Wide/Fullwidth dihitung dua sel agar teks CJK
tidak lolos dari pemeriksaan kapasitas. Estimasi sengaja deterministik agar
hasil build tidak bergantung pada font yang terpasang di mesin.
"""

import unicodedata
from collections.abc import Sequence
from math import ceil, floor

CODE_ADVANCE_EM = 0.6
QUOTE_ADVANCE_EM = 0.5


def display_width(text: str) -> int:
    """Lebar tampil teks dalam sel; karakter lebar dihitung dua sel."""
    return sum(
        2 if unicodedata.east_asian_width(character) in {"W", "F"} else 1 for character in text
    )


def _character_capacity(width_pt: float, size_pt: float, advance_em: float) -> int:
    """Jumlah sel satu baris, minimal satu."""
    return max(1, floor(width_pt / (advance_em * size_pt)))


def code_columns(width_pt: float, size_pt: float) -> int:
    """Kapasitas sel satu baris code pada lebar dan ukuran tertentu."""
    return _character_capacity(width_pt, size_pt, CODE_ADVANCE_EM)


def code_line_width_pt(columns: int, size_pt: float) -> float:
    """Lebar yang dibutuhkan sejumlah sel monospace."""
    return columns * CODE_ADVANCE_EM * size_pt


def code_overlong_lines(
    lines: Sequence[str],
    width_pt: float,
    size_pt: float,
) -> tuple[tuple[int, int], ...]:
    """Baris code yang melebihi kapasitas, beserta indeks dan lebar selnya."""
    limit = code_columns(width_pt, size_pt)
    return tuple(
        (index, width) for index, line in enumerate(lines) if (width := display_width(line)) > limit
    )


def _quote_lines(text: str, width_pt: float, size_pt: float) -> int:
    """Jumlah baris visual estimasi satu paragraf quote."""
    if not text:
        return 1
    capacity = _character_capacity(width_pt, size_pt, QUOTE_ADVANCE_EM)
    return max(1, ceil(display_width(text) / capacity))


def quote_line_count(
    paragraphs: Sequence[str],
    width_pt: float,
    size_pt: float,
) -> int:
    """Jumlah baris visual estimasi seluruh paragraf quote."""
    return sum(_quote_lines(line, width_pt, size_pt) for line in paragraphs)


__all__ = [
    "CODE_ADVANCE_EM",
    "QUOTE_ADVANCE_EM",
    "code_columns",
    "code_line_width_pt",
    "code_overlong_lines",
    "display_width",
    "quote_line_count",
]
