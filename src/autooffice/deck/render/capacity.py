"""Estimasi kapasitas visual blok code dan quote.

Modul ini adalah satu-satunya tempat konstanta metrik perkiraan. Nilai di
bawah bukan pembacaan font runtime: keduanya adalah estimasi konservatif lebar
rata-rata glyph relatif terhadap ukuran font. Code memakai font monospace,
sehingga 0,6 em per karakter cukup untuk seluruh glyph ASCII umum. Quote
memakai Arial, sehingga 0,5 em per karakter adalah rata-rata konservatif untuk
prosa campuran. Estimasi sengaja deterministik agar hasil build tidak
bergantung pada font yang terpasang di mesin.
"""

from collections.abc import Sequence
from math import ceil, floor

CODE_ADVANCE_EM = 0.6
QUOTE_ADVANCE_EM = 0.5


def _character_capacity(width_pt: float, size_pt: float, advance_em: float) -> int:
    """Jumlah karakter satu baris, minimal satu."""
    return max(1, floor(width_pt / (advance_em * size_pt)))


def code_columns(width_pt: float, size_pt: float) -> int:
    """Kapasitas karakter satu baris code pada lebar dan ukuran tertentu."""
    return _character_capacity(width_pt, size_pt, CODE_ADVANCE_EM)


def code_line_width_pt(columns: int, size_pt: float) -> float:
    """Lebar yang dibutuhkan sejumlah karakter monospace."""
    return columns * CODE_ADVANCE_EM * size_pt


def code_overlong_lines(
    lines: Sequence[str],
    width_pt: float,
    size_pt: float,
) -> tuple[tuple[int, int], ...]:
    """Baris code yang melebihi kapasitas, beserta indeks dan panjangnya."""
    limit = code_columns(width_pt, size_pt)
    return tuple((index, len(line)) for index, line in enumerate(lines) if len(line) > limit)


def _quote_lines(text: str, width_pt: float, size_pt: float) -> int:
    """Jumlah baris visual estimasi satu paragraf quote."""
    if not text:
        return 1
    return max(1, ceil(len(text) / _character_capacity(width_pt, size_pt, QUOTE_ADVANCE_EM)))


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
    "quote_line_count",
]
