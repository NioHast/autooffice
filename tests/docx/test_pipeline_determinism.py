"""Tes determinisme aset sitasi dan output DOCX lintas lokasi checkout."""

import json
import os
import shutil
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.assets import resolve_citation_assets
from autooffice.docx.engine.manifest import sha256_file
from autooffice.docx.package import (
    DocumentPackage,
    apply_heading_numbering,
    apply_sections,
    verify_or_raise,
)

CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PANDOC = shutil.which("pandoc")
FILTER = shutil.which("autooffice-pandoc-filter")


class _PackageAdapter:
    """Package port nyata untuk build integrasi tanpa CLI."""

    def __init__(self) -> None:
        self._package: DocumentPackage | None = None

    def open(self, path: str | Path) -> None:
        """Buka DOCX mentah hasil Pandoc."""
        self._package = DocumentPackage.load(path)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Pasang numbering heading pada package."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        apply_heading_numbering(self._package, num_id)

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Terapkan peran section pada package."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        apply_sections(self._package, tuple(roles))

    def verify(self) -> None:
        """Verifikasi package sebelum disimpan."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        verify_or_raise(self._package)

    def save(self, path: str | Path) -> None:
        """Simpan package final."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        self._package.save(path)


def _prepare_source(root: Path) -> Path:
    """Salin dokumen dan aset ke root sementara yang berbeda."""
    source_dir = root / "naskah"
    format_dir = root / "format"
    source_dir.mkdir(parents=True)
    format_dir.mkdir()
    reference = resolve_reference()
    shutil.copy2(reference, format_dir / "reference.docx")
    shutil.copy2(reference.parent / "citation.csl", source_dir / "citation.csl")
    (source_dir / "references.bib").write_text(
        "@book{contoh, author={Penulis}, title={Buku}, year={2020}}\n",
        encoding="utf-8",
    )
    source = source_dir / "document.md"
    source.write_text(
        "---\n"
        'title: "Uji determinisme"\n'
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: references.bib\n"
        "csl: citation.csl\n"
        "---\n\n"
        "# Bab\n\n"
        "Kutipan [@contoh] dan isi bab.\n",
        encoding="utf-8",
    )
    return source


def _bibliography_count(path: Path) -> int:
    """Hitung paragraf berstyle Bibliography pada DOCX."""
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    return sum(
        1 for style in root.iter(f"{{{W}}}pStyle") if style.get(f"{{{W}}}val") == "Bibliography"
    )


def test_build_pandoc_command_uses_relative_citation_names(tmp_path: Path) -> None:
    csl_dir = tmp_path / "aset-csl"
    bibliography_dir = tmp_path / "aset-bib"
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl=csl_dir / "citation.csl",
        bibliography=bibliography_dir / "references.bib",
    )

    assert "--csl=citation.csl" in command
    assert "--bibliography=references.bib" in command
    resource_argument = next(item for item in command if item.startswith("--resource-path="))
    entries = resource_argument.split("=", 1)[1].split(os.pathsep)
    assert entries[:2] == [str(csl_dir), str(bibliography_dir)]


def test_build_pandoc_command_keeps_csl_url(tmp_path: Path) -> None:
    url = "https://example.com/styles/citation.csl"
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl=url,
    )

    assert f"--csl={url}" in command


def test_resolve_citation_assets_keeps_csl_url(tmp_path: Path) -> None:
    url = "https://example.com/styles/citation.csl"

    assets = resolve_citation_assets(
        {"csl": url},
        tmp_path / "document.md",
        tmp_path / "reference.docx",
    )

    assert assets.csl == url


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_build_is_identical_from_two_different_roots(tmp_path: Path) -> None:
    first_root = tmp_path / "root-pertama"
    second_root = tmp_path / "root-kedua-dengan-nama-lebih-panjang"
    results = []
    for root in (first_root, second_root):
        source = _prepare_source(root)
        results.append(
            pipeline.build_document(
                source,
                root / "out" / "Tugas.docx",
                _PackageAdapter(),
                pipeline.PipelineOptions(
                    reference=root / "format" / "reference.docx",
                    pandoc_version="3.13",
                ),
            )
        )

    first, second = results
    assert sha256_file(first.output) == sha256_file(second.output)
    with zipfile.ZipFile(first.intermediate) as intermediate_archive:
        intermediate_custom = intermediate_archive.read(CUSTOM_PROPERTIES_PART)
    with zipfile.ZipFile(second.output) as final_archive:
        final_custom = final_archive.read(CUSTOM_PROPERTIES_PART)
    assert final_custom == intermediate_custom
    custom = final_custom.decode("utf-8")
    assert "<vt:lpwstr></vt:lpwstr>" in custom
    assert "<vt:lpwstr/>" not in custom
    assert "<vt:lpwstr>citation.csl</vt:lpwstr>" in custom
    assert ":\\" not in custom
    assert _bibliography_count(first.output) > 0
    manifest = json.loads(second.manifest.read_text(encoding="utf-8"))
    assert manifest["output"]["sha256"] == sha256_file(second.output)
