r"""Kontrak filter daftar: urutan kanonik dan satu entri per caption.

Kasus di modul ini masih placeholder karena transformasi daftar tabel, gambar,
persamaan, dan lampiran baru berupa kerangka. Nama kasus menetapkan perilaku
yang harus dipenuhi saat ``implemented`` berubah menjadi True.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError


def _placeholder() -> None:
    """Kembalikan None selama implementasi daftar belum tersedia."""
    return None


CONTRACT = Contract(
    lane="2.3-lists",
    scope=(
        "src/autooffice/docx_next/filter/lists.py",
        "tests/docx_next/test_filter_lists.py",
    ),
    implemented=False,
    invariants=(
        Invariant("canonical_order", _placeholder),
        Invariant("one_entry_per_caption", _placeholder),
    ),
    error_codes=("LIST-MARKER", "LIST-CATEGORY", "LIST-FIELD"),
    budget_ms=100,
    cases=(
        Case("tables_list_comes_before_figures", _placeholder, True),
        Case("figures_list_comes_before_equations", _placeholder, True),
        Case("equations_list_comes_before_appendix", _placeholder, True),
        Case("appendix_list_is_last", _placeholder, True),
        Case("caption_gets_one_tc_entry", _placeholder, True),
        Case("missing_list_marker_is_rejected", _placeholder, FilterError, "LIST-MARKER"),
        Case("unknown_list_category_is_rejected", _placeholder, FilterError, "LIST-CATEGORY"),
    ),
)
