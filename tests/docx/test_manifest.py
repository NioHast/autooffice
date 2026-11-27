"""Tes manifest build: skema, hash, tulis atomik, warning, dan integrasi pipeline."""

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.contracts import manifest as manifest_contract
from autooffice.docx.contracts import run_cases
from autooffice.docx.engine import manifest as manifest_module
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.manifest import (
    MANIFEST_NAME,
    SCHEMA_VERSION,
    ManifestError,
    build_manifest,
    sha256_file,
    validate_manifest,
    verify_manifest,
    write_manifest,
)
from autooffice.docx.errors import PipelineError


def _files(
    root: Path,
    *,
    source_name: str = "document.md",
    output_name: str = "Tugas.docx",
) -> tuple[Path, Path]:
    """Buat input dan output nyata di bawah ``root``."""
    source = root / source_name
    output = root / "out" / output_name
    source.parent.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(
        "---\n"
        "captions:\n"
        "  table:\n"
        '    label: "Tabel"\n'
        "  figure:\n"
        '    label: "Gambar"\n'
        "titles:\n"
        '  toc: "DAFTAR ISI"\n'
        "---\n\n"
        "# Bab\n",
        encoding="utf-8",
    )
    output.write_bytes(b"docx-bytes")
    return source, output


def _build(
    source: Path,
    output: Path,
    warnings: Sequence[str] = (),
) -> dict[str, object]:
    """Bangun manifest dengan nilai tetap agar assertion mudah dibaca."""
    return build_manifest(
        source,
        output,
        pandoc_version="3.13",
        duration_ms={"pandoc": 12, "package": 3},
        warnings=warnings,
    )


class _FakePackage:
    """Package port palsu yang menulis output dan mencatat urutan panggilan."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.saved: Path | None = None

    def open(self, path: str | Path) -> None:
        """Catat pembukaan DOCX mentah."""
        self.events.append("open")

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Catat penerapan section."""
        self.events.append("apply_sections")

    def apply_heading_numbering(self, num_id: int) -> None:
        self.events.append("apply_heading_numbering")

    def apply_update_fields(self) -> None:
        """Catat permintaan update field."""
        self.events.append("apply_update_fields")

    def verify(self) -> None:
        """Catat verifikasi package."""
        self.events.append("verify")

    def save(self, path: str | Path) -> None:
        """Catat penyimpanan lalu tulis byte DOCX sintetis."""
        self.events.append("save")
        self.saved = Path(path)
        self.saved.write_bytes(b"docx")


class _FakeRunner:
    """Pandoc palsu yang mencatat pemanggilan dan selalu berhasil."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.command: tuple[str, ...] = ()

    def __call__(
        self,
        command: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan kembalikan proses sukses."""
        self.events.append("pandoc")
        self.command = tuple(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def test_build_manifest_has_schema_hashes_and_relative_paths(tmp_path: Path) -> None:
    source, output = _files(tmp_path)

    manifest = _build(source, output)

    assert set(manifest) == {
        "schema_version",
        "input",
        "output",
        "tools",
        "duration_ms",
        "warnings",
    }
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["input"]["path"] == "../document.md"
    assert manifest["output"]["path"] == "Tugas.docx"
    assert manifest["input"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert manifest["output"]["sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert manifest["tools"] == {"pandoc": "3.13"}
    assert manifest["duration_ms"] == {"pandoc": 12, "package": 3}
    assert manifest["warnings"] == []
    assert "page_count" not in manifest


def test_build_manifest_warns_with_non_empty_strings(tmp_path: Path) -> None:
    source, output = _files(tmp_path)

    manifest = _build(source, output, warnings=("FILTER-TERM: istilah asing",))

    assert manifest["warnings"] == ["FILTER-TERM: istilah asing"]


def test_write_manifest_roundtrips_unicode_paths(tmp_path: Path) -> None:
    source, output = _files(
        tmp_path,
        source_name="dokumen-ünïcode.md",
        output_name="Tugas Akhir.docx",
    )
    manifest = _build(source, output)

    destination = write_manifest(manifest, output.parent)
    text = destination.read_text(encoding="utf-8")

    assert destination == output.parent / MANIFEST_NAME
    assert json.loads(text) == manifest
    assert "dokumen-ünïcode.md" in text
    assert "\\" not in text
    assert text.endswith("\n")


def test_write_manifest_replaces_existing_file_without_temp_files(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    first = _build(source, output)
    destination = write_manifest(first, output.parent)
    output.write_bytes(b"changed")
    second = _build(source, output)

    write_manifest(second, output.parent)

    saved = json.loads(destination.read_text(encoding="utf-8"))
    assert saved["output"]["sha256"] == sha256_file(output)
    assert saved["output"]["sha256"] != first["output"]["sha256"]
    assert tuple(output.parent.glob(".*.tmp")) == ()


def test_write_manifest_failure_preserves_previous_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    destination = write_manifest(manifest, output.parent)
    before = destination.read_bytes()

    def fail_replace(*args: object, **kwargs: object) -> None:
        """Tolak penggantian berkas untuk mensimulasikan kegagalan tulis."""
        raise OSError("replace ditolak")

    monkeypatch.setattr(manifest_module.os, "replace", fail_replace)

    with pytest.raises(ManifestError, match="MANIFEST-WRITE"):
        write_manifest(manifest, output.parent)

    assert destination.read_bytes() == before
    assert tuple(output.parent.glob(".*.tmp")) == ()


@pytest.mark.parametrize("missing", ["input", "output"])
def test_build_manifest_rejects_missing_path(tmp_path: Path, missing: str) -> None:
    source, output = _files(tmp_path)
    if missing == "input":
        source.unlink()
    else:
        output.unlink()

    with pytest.raises(ManifestError, match="MANIFEST-INPUT"):
        _build(source, output)

    assert not (output.parent / MANIFEST_NAME).exists()


def test_validate_manifest_rejects_unknown_schema_version(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    manifest["schema_version"] = SCHEMA_VERSION + 1

    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        validate_manifest(manifest)


def test_validate_manifest_rejects_non_string_warning(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    manifest["warnings"].append("")

    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        validate_manifest(manifest)


def test_validate_manifest_rejects_non_object() -> None:
    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        validate_manifest([])


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("schema_version", True),
        ("input", []),
        ("input", {"path": "document.md"}),
        ("input", {"path": "", "sha256": "0" * 64}),
        ("input", {"path": "document.md", "sha256": "A"}),
        ("tools", {}),
        ("tools", {"": "3.13"}),
        ("tools", {"pandoc": ""}),
        ("tools", {"other": "1.0"}),
        ("duration_ms", {}),
        ("duration_ms", {"": 1}),
        ("duration_ms", {"pandoc": True}),
        ("duration_ms", {"pandoc": -1}),
        ("warnings", "bukan-array"),
        ("warnings", [1]),
    ),
)
def test_validate_manifest_rejects_invalid_values(
    tmp_path: Path,
    field: str,
    value: object,
) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    manifest[field] = value

    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        validate_manifest(manifest)


def test_validate_manifest_rejects_extra_keys(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    manifest["extra"] = "nilai"

    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        validate_manifest(manifest)


def test_sha256_file_reports_unreadable_path(tmp_path: Path) -> None:
    with pytest.raises(ManifestError, match="MANIFEST-INPUT"):
        sha256_file(tmp_path)


def test_manifest_path_falls_back_to_absolute(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)

    def fail_relpath(*args: object, **kwargs: object) -> str:
        """Tolak path relatif untuk mensimulasikan drive yang berbeda."""
        raise ValueError("path relatif tidak tersedia")

    monkeypatch.setattr(manifest_module.os.path, "relpath", fail_relpath)

    manifest = _build(source, output)

    assert Path(manifest["input"]["path"]).is_absolute()
    assert Path(manifest["output"]["path"]).is_absolute()


def test_write_manifest_rejects_invalid_schema_before_writing(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    manifest["warnings"].append("")

    with pytest.raises(ManifestError, match="MANIFEST-SCHEMA"):
        write_manifest(manifest, output.parent)

    assert not (output.parent / MANIFEST_NAME).exists()


def test_verify_manifest_detects_changed_output(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    manifest = _build(source, output)
    assert verify_manifest(manifest, base_dir=output.parent) is True
    output.write_bytes(b"tampered")

    with pytest.raises(ManifestError, match="MANIFEST-HASH-MISMATCH"):
        verify_manifest(manifest, base_dir=output.parent)


def test_pipeline_writes_manifest_before_final_docx(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)
    output.unlink()
    package = _FakePackage()
    runner = _FakeRunner()
    saved_before_manifest: list[bool] = []

    def record_write(
        manifest: object,
        directory: str | Path,
        *,
        name: str = MANIFEST_NAME,
    ) -> Path:
        """Catat apakah DOCX final sudah ada saat manifest ditulis."""
        saved_before_manifest.append(output.exists())
        return manifest_module.write_manifest(manifest, directory, name=name)

    monkeypatch.setattr(pipeline, "write_manifest", record_write)

    result = pipeline.build_document(
        source,
        output,
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
            warnings=("FILTER-TERM: istilah asing",),
        ),
    )

    assert saved_before_manifest == [False]
    assert package.events == [
        "open",
        "apply_heading_numbering",
        "apply_update_fields",
        "apply_sections",
        "verify",
        "save",
    ]
    assert result.manifest == output.parent / MANIFEST_NAME
    assert result.warnings == ("FILTER-TERM: istilah asing",)
    assert output.read_bytes() == b"docx"
    saved = json.loads(result.manifest.read_text(encoding="utf-8"))
    assert saved["warnings"] == ["FILTER-TERM: istilah asing"]
    assert saved["tools"] == {"pandoc": "3.13"}
    assert saved["output"]["sha256"] == sha256_file(output)
    assert verify_manifest(saved, base_dir=output.parent) is True
    assert set(saved["duration_ms"]) == {"pandoc", "package"}
    assert all(isinstance(value, int) and value >= 0 for value in saved["duration_ms"].values())
    assert tuple(output.parent.glob(".*.tmp")) == ()


def test_pipeline_manifest_failure_leaves_no_final_docx(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)
    output.unlink()
    package = _FakePackage()
    runner = _FakeRunner()

    def fail_write(
        manifest: object,
        directory: str | Path,
        *,
        name: str = MANIFEST_NAME,
    ) -> Path:
        """Gagalkan penulisan manifest sebelum DOCX di-commit."""
        raise ManifestError("MANIFEST-WRITE", "simulasi kegagalan")

    monkeypatch.setattr(pipeline, "write_manifest", fail_write)

    with pytest.raises(ManifestError, match="MANIFEST-WRITE"):
        pipeline.build_document(
            source,
            output,
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert not output.exists()
    assert not (output.parent / MANIFEST_NAME).exists()
    assert tuple(output.parent.glob(".*.tmp")) == ()


def test_pipeline_manifest_failure_preserves_previous_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)
    previous_docx = output.read_bytes()
    manifest_path = output.parent / MANIFEST_NAME
    previous_manifest = b'{"schema_version": 1}\n'
    manifest_path.write_bytes(previous_manifest)
    package = _FakePackage()
    runner = _FakeRunner()

    def fail_write(
        manifest: object,
        directory: str | Path,
        *,
        name: str = MANIFEST_NAME,
    ) -> Path:
        """Gagalkan penulisan manifest tanpa menyentuh output lama."""
        raise ManifestError("MANIFEST-WRITE", "simulasi kegagalan")

    monkeypatch.setattr(pipeline, "write_manifest", fail_write)

    with pytest.raises(ManifestError, match="MANIFEST-WRITE"):
        pipeline.build_document(
            source,
            output,
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert output.read_bytes() == previous_docx
    assert manifest_path.read_bytes() == previous_manifest
    assert tuple(output.parent.glob(".*.tmp")) == ()


def test_pipeline_manifest_commit_failure_preserves_previous_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, output = _files(tmp_path)
    previous_docx = output.read_bytes()
    manifest_path = output.parent / MANIFEST_NAME
    previous_manifest = b'{"schema_version": 1}\n'
    manifest_path.write_bytes(previous_manifest)
    package = _FakePackage()
    runner = _FakeRunner()
    real_replace = os.replace

    def fail_manifest_replace(source_path: str | Path, destination: str | Path) -> None:
        """Tolak commit manifest final tanpa mengganggu penulisan sementara."""
        if Path(destination) == manifest_path:
            raise OSError("commit manifest ditolak")
        real_replace(source_path, destination)

    monkeypatch.setattr(pipeline.os, "replace", fail_manifest_replace)

    with pytest.raises(ManifestError, match="MANIFEST-WRITE"):
        pipeline.build_document(
            source,
            output,
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert output.read_bytes() == previous_docx
    assert manifest_path.read_bytes() == previous_manifest
    assert tuple(output.parent.glob(".*.tmp")) == ()


@pytest.mark.parametrize("previous_manifest", [None, b'{"schema_version": 1}\n'])
def test_pipeline_docx_commit_failure_restores_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    previous_manifest: bytes | None,
) -> None:
    source, output = _files(tmp_path)
    previous_docx = output.read_bytes()
    manifest_path = output.parent / MANIFEST_NAME
    if previous_manifest is not None:
        manifest_path.write_bytes(previous_manifest)
    package = _FakePackage()
    runner = _FakeRunner()
    real_replace = os.replace

    def fail_docx_replace(source_path: str | Path, destination: str | Path) -> None:
        """Tolak commit DOCX final setelah manifest berhasil dipindahkan."""
        if Path(destination) == output:
            raise OSError("commit DOCX ditolak")
        real_replace(source_path, destination)

    monkeypatch.setattr(pipeline.os, "replace", fail_docx_replace)

    with pytest.raises(PipelineError, match="PIPELINE-COMMIT"):
        pipeline.build_document(
            source,
            output,
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert output.read_bytes() == previous_docx
    if previous_manifest is None:
        assert not manifest_path.exists()
    else:
        assert manifest_path.read_bytes() == previous_manifest
    assert tuple(output.parent.glob(".*.tmp")) == ()


def test_pipeline_reports_unknown_pandoc_version_for_custom_runner(tmp_path: Path) -> None:
    source, output = _files(tmp_path)
    package = _FakePackage()
    runner = _FakeRunner()

    result = pipeline.build_document(
        source,
        output,
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
        ),
    )

    assert result.warnings == ("PANDOC-VERSION: versi pandoc tidak tersedia dari runner kustom",)
    saved = json.loads(result.manifest.read_text(encoding="utf-8"))
    assert saved["tools"] == {"pandoc": "unknown"}
    assert saved["warnings"] == list(result.warnings)


def test_manifest_contract_cases_pass() -> None:
    assert manifest_contract.CONTRACT.implemented is True
    assert run_cases(manifest_contract.CONTRACT) == []
