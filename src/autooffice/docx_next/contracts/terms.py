"""Kontrak filter istilah asing: span ``ForeignTerm`` dari glosarium.

Kasus di modul ini masih placeholder karena transformasi istilah baru berupa
kerangka yang meneruskan dokumen tanpa perubahan. Nama kasus menetapkan
perilaku yang harus dipenuhi saat ``implemented`` berubah menjadi True.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError


def _placeholder() -> None:
    """Kembalikan None selama implementasi istilah belum tersedia."""
    return None


CONTRACT = Contract(
    lane="2.5-terms",
    scope=(
        "src/autooffice/docx_next/filter/terms.py",
        "tests/docx_next/test_filter_terms.py",
    ),
    implemented=False,
    invariants=(
        Invariant("no_code_touch", _placeholder),
        Invariant("no_math_touch", _placeholder),
        Invariant("idempotent", _placeholder),
    ),
    error_codes=("TERMS-GLOSSARY", "TERMS-MARKER", "TERMS-STYLE"),
    budget_ms=100,
    cases=(
        Case("glossary_term_becomes_foreign_span", _placeholder, True),
        Case("term_outside_glossary_is_untouched", _placeholder, True),
        Case("code_span_term_is_untouched", _placeholder, True),
        Case("math_term_is_untouched", _placeholder, True),
        Case("term_is_not_written_twice", _placeholder, True),
        Case("empty_glossary_entry_is_rejected", _placeholder, FilterError, "TERMS-GLOSSARY"),
        Case("malformed_term_marker_is_rejected", _placeholder, FilterError, "TERMS-MARKER"),
    ),
)
