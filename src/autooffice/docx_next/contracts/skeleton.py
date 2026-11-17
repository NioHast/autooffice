"""Kontrak filter entry point, registry, dan skeleton mesin DOCX.

Kasus di modul ini masih placeholder karena implementasi jalur ini belum ada.
Kasus nyata diisi oleh pemilik implementasi saat ``implemented`` berubah.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant

CONTRACT = Contract(
    lane="1.1-filter-skeleton",
    scope=(
        "src/autooffice/docx_next/__init__.py",
        "src/autooffice/docx_next/errors.py",
        "src/autooffice/docx_next/document.py",
        "src/autooffice/docx_next/config/**",
        "src/autooffice/docx_next/filter/**",
        "src/autooffice/docx_next/build/pipeline.py",
    ),
    implemented=False,
    invariants=(
        Invariant("stdout_json_only", lambda: None),
        Invariant("no_filesystem", lambda: None),
        Invariant("deterministic", lambda: None),
    ),
    error_codes=("FILTER-INPUT", "FILTER-NODE", "FILTER-OUTPUT"),
    budget_ms=100,
    cases=(
        Case("valid_input_roundtrip", lambda: None, None),
        Case("empty_document_roundtrip", lambda: None, None),
        Case("stdout_is_single_json_document", lambda: None, None),
        Case("registry_dispatches_known_block", lambda: None, None),
        Case("unknown_block_is_passthrough", lambda: None, None),
        Case("malformed_json_is_rejected", lambda: None, ValueError, "FILTER-INPUT"),
        Case("unsupported_node_is_rejected", lambda: None, ValueError, "FILTER-NODE"),
    ),
)
