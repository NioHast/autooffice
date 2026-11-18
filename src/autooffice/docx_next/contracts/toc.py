"""Kontrak filter daftar isi: satu field di marker, judul dari metadata.

Kasus di modul ini masih placeholder karena transformasi daftar isi baru
berupa kerangka yang meneruskan dokumen tanpa perubahan. Nama kasus
menetapkan perilaku yang harus dipenuhi saat ``implemented`` menjadi True.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError


def _placeholder() -> None:
    """Kembalikan None selama implementasi daftar isi belum tersedia."""
    return None


CONTRACT = Contract(
    lane="2.2-toc",
    scope=(
        "src/autooffice/docx_next/filter/toc.py",
        "tests/docx_next/test_filter_toc.py",
    ),
    implemented=False,
    invariants=(
        Invariant("single_toc", _placeholder),
        Invariant("marker_respected", _placeholder),
    ),
    error_codes=("TOC-MARKER", "TOC-TITLE", "TOC-FIELD"),
    budget_ms=50,
    cases=(
        Case("toc_marker_replaced_by_single_field", _placeholder, True),
        Case("toc_title_comes_from_metadata", _placeholder, True),
        Case("second_toc_field_is_not_created", _placeholder, True),
        Case("toc_without_marker_is_not_created", _placeholder, True),
        Case("toc_marker_inside_code_block_is_ignored", _placeholder, True),
        Case("toc_title_missing_is_rejected", _placeholder, FilterError, "TOC-TITLE"),
        Case("malformed_toc_field_is_rejected", _placeholder, FilterError, "TOC-FIELD"),
    ),
)
