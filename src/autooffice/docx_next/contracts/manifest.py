"""Kontrak manifest ``build.json``: skema stabil, hash nyata, dan tulis atomik.

Setiap kasus memakai berkas nyata di direktori sementara sehingga hash,
kegagalan tulis, dan path hilang diuji pada perilaku sebenarnya.
"""

import json
import tempfile
from collections.abc import Sequence
from pathlib import Path

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.engine.manifest import (
    MANIFEST_NAME,
    SCHEMA_VERSION,
    BuildManifest,
    ManifestError,
    build_manifest,
    sha256_file,
    validate_manifest,
    verify_manifest,
    write_manifest,
)

INPUT_NAME = "document.md"
OUTPUT_NAME = "Tugas.docx"
PANDOC_VERSION = "3.13"
REQUIRED_KEYS = frozenset({"schema_version", "input", "output", "tools", "duration_ms", "warnings"})


def _paths(
    root: Path,
    *,
    input_name: str = INPUT_NAME,
    output_name: str = OUTPUT_NAME,
) -> tuple[Path, Path]:
    """Buat input Markdown dan output DOCX nyata di bawah ``root``."""
    source = root / input_name
    output = root / "out" / output_name
    source.parent.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("# Bab\n", encoding="utf-8")
    output.write_bytes(b"docx-bytes")
    return source, output


def _build(
    source: Path,
    output: Path,
    warnings: Sequence[str] = (),
) -> BuildManifest:
    """Bangun manifest standar untuk kasus kontrak."""
    return build_manifest(
        source,
        output,
        pandoc_version=PANDOC_VERSION,
        duration_ms={"pandoc": 10, "package": 2},
        warnings=warnings,
    )


def _schema_stable() -> bool:
    """Kunci wajib dan schema version tetap setelah manifest dibangun."""
    with tempfile.TemporaryDirectory() as directory:
        source, output = _paths(Path(directory))
        manifest = _build(source, output)
        validate_manifest(manifest)
        return set(manifest) == REQUIRED_KEYS and manifest["schema_version"] == SCHEMA_VERSION


def _hash_matches() -> bool:
    """sha256 manifest sama dengan byte input dan output nyata."""
    with tempfile.TemporaryDirectory() as directory:
        source, output = _paths(Path(directory))
        manifest = _build(source, output)
        input_digest = manifest["input"]["sha256"]
        output_digest = manifest["output"]["sha256"]
        return input_digest == sha256_file(source) and output_digest == sha256_file(output)


def _missing_path() -> object:
    """Input yang tidak ada ditolak sebelum manifest dibuat."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        output = root / "out" / OUTPUT_NAME
        output.parent.mkdir(parents=True)
        output.write_bytes(b"docx-bytes")
        return build_manifest(
            root / "missing.md",
            output,
            pandoc_version=PANDOC_VERSION,
            duration_ms={"pandoc": 1, "package": 1},
        )


def _hash_mismatch() -> object:
    """Output yang berubah setelah manifest ditulis terdeteksi."""
    with tempfile.TemporaryDirectory() as directory:
        source, output = _paths(Path(directory))
        manifest = _build(source, output)
        output.write_bytes(b"tampered")
        return verify_manifest(manifest, base_dir=output.parent)


def _schema_version() -> object:
    """Schema version asing ditolak oleh validator."""
    with tempfile.TemporaryDirectory() as directory:
        source, output = _paths(Path(directory))
        manifest = _build(source, output)
        manifest["schema_version"] = SCHEMA_VERSION + 1
        validate_manifest(manifest)
        return True


def _atomic_write() -> bool:
    """Tulis gagal tidak merusak isi lama dan tidak meninggalkan berkas sementara."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source, output = _paths(root)
        manifest = _build(source, output)
        destination = output.parent / MANIFEST_NAME
        destination.mkdir()
        marker = destination / "marker.txt"
        marker.write_text("lama", encoding="utf-8")
        try:
            write_manifest(manifest, output.parent)
        except ManifestError as error:
            leftovers = tuple(output.parent.glob(".*.tmp"))
            return (
                error.code == "MANIFEST-WRITE"
                and marker.read_text(encoding="utf-8") == "lama"
                and not leftovers
            )
        return False


def _unicode_paths() -> bool:
    """Path non-ASCII tersimpan tanpa escape dan dapat dibaca ulang."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source, output = _paths(
            root,
            input_name="dokumen-ünïcode.md",
            output_name="Tugas Akhir.docx",
        )
        manifest = _build(source, output)
        destination = write_manifest(manifest, output.parent)
        text = destination.read_text(encoding="utf-8")
        return json.loads(text) == manifest and "dokumen-ünïcode.md" in text and "\\" not in text


CONTRACT = Contract(
    lane="1.5-manifest",
    scope=(
        "src/autooffice/docx_next/engine/manifest.py",
        "tests/docx_next/test_manifest.py",
    ),
    implemented=True,
    invariants=(
        Invariant("schema_stable", _schema_stable),
        Invariant("hash_matches", _hash_matches),
    ),
    error_codes=(
        "MANIFEST-SCHEMA",
        "MANIFEST-HASH-MISMATCH",
        "MANIFEST-WRITE",
        "MANIFEST-INPUT",
    ),
    budget_ms=None,
    config=(),
    literals=(),
    cases=(
        Case("required_keys_stable", _schema_stable, True),
        Case("output_sha256_matches", _hash_matches, True),
        Case("missing_path_is_rejected", _missing_path, ManifestError, "MANIFEST-INPUT"),
        Case("hash_mismatch_is_detected", _hash_mismatch, ManifestError, "MANIFEST-HASH-MISMATCH"),
        Case("schema_version_is_enforced", _schema_version, ManifestError, "MANIFEST-SCHEMA"),
        Case("manifest_write_is_atomic", _atomic_write, True),
        Case("unicode_paths_serialized_stably", _unicode_paths, True),
    ),
)
