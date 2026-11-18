"""Tes kurasi metadata Pandoc, aset format, dan blok judul.

Pipeline tidak lagi menyerahkan front matter ke Pandoc. Tes di bawah memeriksa
metadata file hasil kurasi, Markdown materialized tanpa front matter, dan
DOCX nyata yang memuat logo format, sitasi bergaya UNDIP, serta caption dari
filter tanpa paragraf ``Title``/``Author`` tambahan.
"""

import json
import re
import shutil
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

    def verify(self) -> None:
        """Abaikan verifikasi package."""

    def save(self, path: str | Path) -> None:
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
    }
    assert runner.payload["titles"] == {
        "toc": "DAFTAR ISI",
        "bibliography": "DAFTAR PUSTAKA",
    }
    assert runner.payload["lang"] == "id-ID"
    assert runner.payload["foreign_terms"] == ["machine learning"]
    assert FORBIDDEN_PAYLOAD_KEYS.isdisjoint(runner.payload)
    assert f"--metadata={TOC_METADATA_KEY}=false" in runner.command


def test_pandoc_command_includes_csl_and_bibliography(tmp_path: Path) -> None:
    csl = tmp_path / "citation.csl"
    bibliography = tmp_path / "references.bib"
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl=csl,
        bibliography=bibliography,
    )

    assert f"--csl={csl}" in command
    assert f"--bibliography={bibliography}" in command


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


def test_strip_front_matter_keeps_body_verbatim() -> None:
    text = "---\ntitle: Judul\n---\n\n# Bab\n\nIsi.\n"

    assert strip_front_matter(text) == "\n# Bab\n\nIsi.\n"
    assert strip_front_matter("# Bab\n") == "# Bab\n"


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_build_keeps_logo_citation_and_caption_without_title_block(tmp_path: Path) -> None:
    reference = resolve_reference()
    format_dir = reference.parent
    (tmp_path / "references.bib").write_text(
        "@misc{gruber2004markdown,\n"
        "  author = {Gruber, John},\n"
        "  title = {Markdown},\n"
        "  year = {2004},\n"
        "}\n",
        encoding="utf-8",
    )
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'title: "Judul Duplikat"\n'
        'author: "Penulis Duplikat"\n'
        'format: "undip-msi"\n'
        'report_name: "Tugas"\n'
        "toc: true\n"
        "captions:\n"
        "  enabled: true\n"
        '  table: {label: "Tabel"}\n'
        '  figure: {label: "Gambar"}\n'
        "titles:\n"
        '  toc: "DAFTAR ISI"\n'
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: references.bib\n"
        "---\n\n"
        "![](logo.jpg){width=2cm}\n\n"
        "<!-- daftar-isi -->\n\n"
        "# Bab\n\n"
        ": Data contoh\n\n"
        "| A | B |\n"
        "|---|---|\n"
        "| 1 | 2 |\n\n"
        "![Diagram](logo.jpg)\n\n"
        "Sitasi [@gruber2004markdown].\n",
        encoding="utf-8",
    )

    result = pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(reference=reference, pandoc_version="3.13"),
    )

    with zipfile.ZipFile(result.intermediate) as archive:
        names = archive.namelist()
        media = [name for name in names if name.startswith("word/media/")]
        document = etree.fromstring(archive.read("word/document.xml"))
        media_bytes = {name: archive.read(name) for name in media}

    texts = "".join(document.itertext())
    styles = {
        style.get(f"{{{W}}}val")
        for paragraph in document.iter(f"{{{W}}}p")
        for style in paragraph.iter(f"{{{W}}}pStyle")
    }
    toc_fields = [
        instruction.text
        for instruction in document.iter(f"{{{W}}}instrText")
        if instruction.text and instruction.text.startswith("TOC")
    ]
    assert "Title" not in styles
    assert "Author" not in styles
    assert media
    assert (format_dir / "logo.jpg").read_bytes() in media_bytes.values()
    assert "(Gruber, 2004)" in texts
    assert "DAFTAR ISI" in texts
    assert "Table of Contents" not in texts
    assert len(toc_fields) == 1
    assert re.search(r"Tabel \d+(?:\.\d+)? Data", texts)
    assert re.search(r"Gambar \d+(?:\.\d+)? Diagram", texts)


@pytest.mark.integration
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
