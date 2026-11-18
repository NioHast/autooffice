"""Kontrak filter caption: label config, nomor bab, dan tulis sekali.

Kasus di modul ini masih placeholder karena transformasi caption baru berupa
kerangka yang meneruskan dokumen tanpa perubahan. Nama kasus menetapkan
perilaku yang harus dipenuhi saat ``implemented`` berubah menjadi True.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError


def _placeholder() -> None:
    """Kembalikan None selama implementasi caption belum tersedia."""
    return None


CONTRACT = Contract(
    lane="2.1-captions",
    scope=(
        "src/autooffice/docx_next/filter/captions.py",
        "tests/docx_next/test_filter_captions.py",
    ),
    implemented=False,
    invariants=(
        Invariant("idempotent", _placeholder),
        Invariant("unique_number", _placeholder),
        Invariant("no_code_touch", _placeholder),
    ),
    error_codes=("CAPTION-CONFIG", "CAPTION-NUMBER", "CAPTION-NODE"),
    budget_ms=50,
    cases=(
        Case("caption_label_comes_from_config", _placeholder, True),
        Case("caption_number_uses_chapter_ordinal", _placeholder, True),
        Case("caption_written_once_on_repeat", _placeholder, True),
        Case("caption_number_unique_per_kind", _placeholder, True),
        Case("code_block_caption_is_untouched", _placeholder, True),
        Case(
            "caption_without_chapter_number_is_rejected",
            _placeholder,
            FilterError,
            "CAPTION-NUMBER",
        ),
        Case("unknown_caption_label_is_rejected", _placeholder, FilterError, "CAPTION-CONFIG"),
    ),
)
