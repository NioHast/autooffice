"""Kontrak manifest ``build.json``: skema stabil, hash cocok, dan tulis atomik.

Kasus di modul ini masih placeholder karena implementasi jalur ini belum ada.
Kasus nyata diisi oleh pemilik implementasi saat ``implemented`` berubah.
"""

from autooffice.docx_next.contracts import Case, Contract, Invariant

CONTRACT = Contract(
    lane="1.5-manifest",
    scope=(
        "src/autooffice/docx_next/engine/manifest.py",
        "tests/docx_next/test_manifest.py",
    ),
    implemented=False,
    invariants=(
        Invariant("schema_stable", lambda: None),
        Invariant("hash_matches", lambda: None),
    ),
    error_codes=("MANIFEST-SCHEMA", "MANIFEST-HASH-MISMATCH", "MANIFEST-WRITE"),
    budget_ms=None,
    cases=(
        Case("required_keys_stable", lambda: None, None),
        Case("output_sha256_matches", lambda: None, None),
        Case("manifest_written_after_docx", lambda: None, None),
        Case("hash_mismatch_is_detected", lambda: None, ValueError, "MANIFEST-HASH-MISMATCH"),
        Case("schema_version_is_enforced", lambda: None, ValueError, "MANIFEST-SCHEMA"),
        Case("manifest_write_is_atomic", lambda: None, OSError, "MANIFEST-WRITE"),
        Case("unicode_paths_serialized_stably", lambda: None, None),
    ),
)
