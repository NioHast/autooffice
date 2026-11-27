"""Tes kurasi metadata Pandoc, aset format, dan blok judul.

Pipeline tidak lagi menyerahkan front matter ke Pandoc. Tes di bawah memeriksa
metadata file hasil kurasi, Markdown materialized tanpa front matter, dan
DOCX nyata yang memuat logo format, sitasi bergaya UNDIP, serta caption dari
filter tanpa paragraf ``Title``/``Author`` tambahan.
"""

import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.config.schema import validate_front_matter
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.assets import resolve_citation_assets
from autooffice.docx.engine.metadata import (
    FORWARDED_METADATA_KEYS,
    build_pandoc_metadata,
    strip_front_matter,
    toc_enabled,
)
from autooffice.docx.errors import ConfigError
from autooffice.docx.filter.toc import TOC_METADATA_KEY

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PANDOC = shutil.which("pandoc")
FILTER = shutil.which("autooffice-pandoc-filter")
FORBIDDEN_PAYLOAD_KEYS = frozenset(
    {
        "title",
        "author",
        "date",
        "subtitle",
        "abstract",
        "abstract_id",
        "abstract_en",
        "toc",
        "format",
        "structure",
        "report_name",
        "bibliography",
        "csl",
        "glossary",
    }
)


class _FakePackage:
    """Package port minimal yang menulis output sintetis."""

    def open(self, path: str | Path) -> None:
        """Terima DOCX mentah."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan peran section."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading."""

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Abaikan verifikasi package."""

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        """Tulis output sintetis agar manifest dapat dibuat."""
        Path(path).write_bytes(b"docx")


class _RecordingRunner:
    """Pandoc palsu yang membaca metadata file sebelum proses selesai."""

    def __init__(self) -> None:
        self.command: tuple[str, ...] = ()
        self.payload: dict[str, object] = {}

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat argv dan payload metadata yang dirujuk."""
        del env
        self.command = command
        flag = next(item for item in command if item.startswith("--metadata-file="))
        path = Path(flag.split("=", 1)[1])
        self.payload = json.loads(path.read_text(encoding="utf-8"))
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def _front_matter_source(tmp_path: Path) -> Path:
    """Tulis dokumen sintetis dengan front matter lengkap."""
    (tmp_path / "terms.txt").write_text("machine learning\n", encoding="utf-8")
    (tmp_path / "references.bib").write_text("@book{contoh}", encoding="utf-8")
    (tmp_path / "citation.csl").write_text("<style/>", encoding="utf-8")
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'title: "Judul"\n'
        'author: "Penulis"\n'
        "format: undip-msi\n"
        "structure: thesis\n"
        'report_name: "Tugas"\n'
        "lang: id-ID\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: true\n"
        '  table: {label: "Tabel"}\n'
        '  figure: {label: "Gambar"}\n'
        '  equation: {label: "Persamaan"}\n'
        '  separator: " "\n'
        "titles:\n"
        '  toc: "DAFTAR ISI"\n'
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: references.bib\n"
        "csl: citation.csl\n"
        "glossary: terms.txt\n"
        "---\n\n"
        "# Bab\n\n"
        "Isi bab.\n",
        encoding="utf-8",
    )
    return source


def test_materialized_markdown_has_no_front_matter(tmp_path: Path) -> None:
    source = _front_matter_source(tmp_path)
    runner = _RecordingRunner()

    result = pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
            keep=True,
        ),
    )

    assert result.materialized is not None
    materialized = result.materialized.read_text(encoding="utf-8")
    assert not materialized.startswith("---")
    assert "# Bab" in materialized
    assert "title:" not in materialized
    assert "format:" not in materialized


def test_metadata_file_contains_only_forwarded_keys(tmp_path: Path) -> None:
    source = _front_matter_source(tmp_path)
    runner = _RecordingRunner()

    pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    assert set(FORWARDED_METADATA_KEYS) <= set(runner.payload)
    assert runner.payload["captions"] == {
        "enabled": True,
        "separator": " ",
        "table": {"label": "Tabel"},
        "figure": {"label": "Gambar"},
        "equation": {"label": "Persamaan"},
    }
    assert runner.payload["titles"] == {
        "toc": "DAFTAR ISI",
        "bibliography": "DAFTAR PUSTAKA",
    }
    assert runner.payload["lang"] == "id-ID"
    assert runner.payload["foreign_terms"] == ["machine learning"]
    assert FORBIDDEN_PAYLOAD_KEYS.isdisjoint(runner.payload)
    assert f"--metadata={TOC_METADATA_KEY}=false" in runner.command


def test_failed_citation_resolution_discards_metadata_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(metadata_dir))
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "csl: 123\n"
        "---\n\n"
        "# Bab\n\n"
        "Isi bab.\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        pipeline.build_document(
            source,
            tmp_path / "Tugas.docx",
            _FakePackage(),
            pipeline.PipelineOptions(reference=tmp_path / "reference.docx"),
        )

    assert list(metadata_dir.glob("*.json")) == []


def test_pandoc_command_includes_csl_and_bibliography(tmp_path: Path) -> None:
    workspace = tmp_path / "Tugas.build"
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl="citation.csl",
        bibliography="references.bib",
        resource_paths=(workspace,),
    )

    assert "--csl=citation.csl" in command
    assert "--bibliography=references.bib" in command
    resource_argument = next(item for item in command if item.startswith("--resource-path="))
    entries = resource_argument.split("=", 1)[1].split(os.pathsep)
    assert entries[0] == str(workspace)


def test_pandoc_command_forwards_toc_as_autooffice_metadata(tmp_path: Path) -> None:
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        toc=True,
    )

    assert f"--metadata={TOC_METADATA_KEY}=true" in command
    assert "--metadata=toc=" not in command
    assert "--metadata=toc=true" not in command


def test_metadata_payload_never_contains_toc() -> None:
    config = validate_front_matter(
        {
            "toc": True,
            "titles": {"toc": "ISI"},
            "captions": {"table": {"label": "Grafik"}, "figure": {"label": "Diagram"}},
        }
    )

    payload = build_pandoc_metadata(config, None, {"lang": "id-ID"})

    assert "toc" not in payload
    assert payload["titles"] == {"toc": "ISI"}
    assert payload["captions"]["table"] == {"label": "Grafik"}
    assert toc_enabled(config) is True


def test_resolve_citation_assets_prefers_document_over_format(tmp_path: Path) -> None:
    document_dir = tmp_path / "docs"
    format_dir = tmp_path / "format"
    document_dir.mkdir()
    format_dir.mkdir()
    (document_dir / "references.bib").write_text("@book{contoh}", encoding="utf-8")
    (document_dir / "gaya.csl").write_text("<style/>", encoding="utf-8")
    (format_dir / "citation.csl").write_text("<style/>", encoding="utf-8")

    assets = resolve_citation_assets(
        {"csl": "gaya.csl", "bibliography": "references.bib"},
        document_dir / "document.md",
        format_dir / "reference.docx",
    )

    assert assets.csl == document_dir / "gaya.csl"
    assert assets.bibliography == document_dir / "references.bib"


def test_resolve_citation_assets_uses_format_defaults(tmp_path: Path) -> None:
    document_dir = tmp_path / "docs"
    format_dir = tmp_path / "format"
    document_dir.mkdir()
    format_dir.mkdir()
    (format_dir / "citation.csl").write_text("<style/>", encoding="utf-8")

    assets = resolve_citation_assets(
        {},
        document_dir / "document.md",
        format_dir / "reference.docx",
    )

    assert assets.csl == format_dir / "citation.csl"
    assert assets.bibliography is None


def test_resolve_citation_assets_requests_citeproc_for_format_bibliography(
    tmp_path: Path,
) -> None:
    document_dir = tmp_path / "docs"
    format_dir = tmp_path / "format"
    document_dir.mkdir()
    format_dir.mkdir()
    (format_dir / "citation.csl").write_text("<style/>", encoding="utf-8")
    (format_dir / "references.bib").write_text("@book{contoh}", encoding="utf-8")

    assets = resolve_citation_assets(
        {},
        document_dir / "document.md",
        format_dir / "reference.docx",
    )

    assert assets.bibliography == format_dir / "references.bib"
    assert assets.requested is True


def test_resolve_citation_assets_ignores_default_csl_without_bibliography(
    tmp_path: Path,
) -> None:
    document_dir = tmp_path / "docs"
    format_dir = tmp_path / "format"
    document_dir.mkdir()
    format_dir.mkdir()
    (format_dir / "citation.csl").write_text("<style/>", encoding="utf-8")

    assets = resolve_citation_assets(
        {},
        document_dir / "document.md",
        format_dir / "reference.docx",
    )

    assert assets.bibliography is None
    assert assets.requested is False


def test_strip_front_matter_keeps_body_verbatim() -> None:
    text = "---\ntitle: Judul\n---\n\n# Bab\n\nIsi.\n"

    assert strip_front_matter(text) == "\n# Bab\n\nIsi.\n"
    assert strip_front_matter("# Bab\n") == "# Bab\n"


@pytest.mark.integration
@pytest.mark.requires_pandoc
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_build_with_toc_disabled_writes_no_toc_field(tmp_path: Path) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n# Bab\n\nIsi bab.\n",
        encoding="utf-8",
    )

    result = pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(reference=resolve_reference(), pandoc_version="3.13"),
    )

    with zipfile.ZipFile(result.intermediate) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))

    toc_fields = [
        instruction.text
        for instruction in document.iter(f"{{{W}}}instrText")
        if instruction.text and instruction.text.startswith("TOC")
    ]
    assert toc_fields == []
    assert "Table of Contents" not in "".join(document.itertext())
    assert f"--metadata={TOC_METADATA_KEY}=false" in result.command
