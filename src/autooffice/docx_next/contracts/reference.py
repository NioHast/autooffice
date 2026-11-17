"""Kontrak reference final: style, numbering, footer, rebuild, dan drift.

Kasus di modul ini masih placeholder karena implementasi jalur ini belum ada.
Kasus nyata diisi oleh pemilik implementasi saat ``implemented`` berubah.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant

CONTRACT = Contract(
    lane="1.4-reference-final",
    scope=("tools/reference/**",),
    implemented=False,
    invariants=(
        Invariant("rebuild_identical", lambda: None),
        Invariant("drift_detected", lambda: None),
    ),
    error_codes=("REF-INPUT", "REF-BUILD", "REF-DRIFT", "REF-VERIFY"),
    budget_ms=500,
    cases=(
        Case("rebuild_is_identical", lambda: None, None),
        Case("style_contract_matches", lambda: None, None),
        Case("numbering_contract_matches", lambda: None, None),
        Case("footer_reference_matches", lambda: None, None),
        Case("drift_is_detected", lambda: None, ValueError, "REF-DRIFT"),
        Case("missing_input_is_rejected", lambda: None, FileNotFoundError, "REF-INPUT"),
        Case("check_reference_reports_clean", lambda: None, None),
    ),
)
