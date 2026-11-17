"""Kontrak package pass DOCX: buka, simpan, sectPr, footer, field, dan footnote.

Kasus di modul ini masih placeholder karena implementasi jalur ini belum ada.
Kasus nyata diisi oleh pemilik implementasi saat ``implemented`` berubah.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant

CONTRACT = Contract(
    lane="1.2-package-layer",
    scope=("src/autooffice/docx_next/package/**",),
    implemented=False,
    invariants=(
        Invariant("roundtrip_stable", lambda: None),
        Invariant("atomic_write", lambda: None),
    ),
    error_codes=(
        "PACKAGE-OPEN",
        "PACKAGE-SECTPR",
        "PACKAGE-FOOTER",
        "PACKAGE-FIELD",
        "PACKAGE-FOOTNOTE",
        "PACKAGE-SAVE",
        "PACKAGE-VERIFY",
    ),
    budget_ms=200,
    cases=(
        Case("untouched_package_roundtrip", lambda: None, None),
        Case("atomic_save_preserves_original_on_failure", lambda: None, None),
        Case("sectpr_per_role", lambda: None, None),
        Case("footer_reference_resolves", lambda: None, None),
        Case("field_runs_preserved", lambda: None, None),
        Case("footnote_part_preserved", lambda: None, None),
        Case("invalid_zip_is_rejected", lambda: None, ValueError, "PACKAGE-OPEN"),
    ),
)
