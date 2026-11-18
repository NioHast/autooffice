"""Kontrak filter persamaan: nomor ``(bab.n)`` dan tab kanan.

Kasus di modul ini masih placeholder karena transformasi persamaan baru berupa
kerangka yang meneruskan dokumen tanpa perubahan. Nama kasus menetapkan
perilaku yang harus dipenuhi saat ``implemented`` berubah menjadi True.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError


def _placeholder() -> None:
    """Kembalikan None selama implementasi persamaan belum tersedia."""
    return None


CONTRACT = Contract(
    lane="2.4-equations",
    scope=(
        "src/autooffice/docx_next/filter/equations.py",
        "tests/docx_next/test_filter_equations.py",
    ),
    implemented=False,
    invariants=(
        Invariant("reset_per_chapter", _placeholder),
        Invariant("no_text_change", _placeholder),
    ),
    error_codes=("EQUATION-CHAPTER", "EQUATION-TAB", "EQUATION-NODE"),
    budget_ms=50,
    cases=(
        Case("equation_number_uses_chapter_ordinal", _placeholder, True),
        Case("equation_number_resets_per_chapter", _placeholder, True),
        Case("equation_number_uses_right_tab", _placeholder, True),
        Case("equation_number_written_once", _placeholder, True),
        Case("equation_text_is_untouched", _placeholder, True),
        Case(
            "equation_without_chapter_context_is_rejected",
            _placeholder,
            FilterError,
            "EQUATION-CHAPTER",
        ),
        Case("malformed_equation_block_is_rejected", _placeholder, FilterError, "EQUATION-NODE"),
    ),
)
