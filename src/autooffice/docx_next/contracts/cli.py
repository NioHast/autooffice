"""Kontrak antarmuka CLI untuk engine, output, dan intermediate build.

Kasus di modul ini masih placeholder karena implementasi jalur ini belum ada.
Kasus nyata diisi oleh pemilik implementasi saat ``implemented`` berubah.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant

CONTRACT = Contract(
    lane="1.3-cli-engine",
    scope=("src/autooffice/cli/**", "docs/contracts/cli.md"),
    implemented=False,
    invariants=(Invariant("no_unknown_flag_silent", lambda: None),),
    error_codes=("CLI-ENGINE", "CLI-OUTPUT", "CLI-FLAG", "CLI-USAGE"),
    budget_ms=None,
    cases=(
        Case("engine_next_selects_new_engine", lambda: None, None),
        Case("unknown_engine_is_rejected", lambda: None, ValueError, "CLI-ENGINE"),
        Case("keep_preserves_intermediates", lambda: None, None),
        Case("default_cleans_intermediates", lambda: None, None),
        Case("out_writes_requested_path", lambda: None, None),
        Case("out_failure_preserves_previous_output", lambda: None, OSError, "CLI-OUTPUT"),
        Case("unknown_flag_is_rejected", lambda: None, ValueError, "CLI-FLAG"),
    ),
)
