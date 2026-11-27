"""Tes materialisasi marker ``section-break`` sebelum Pandoc."""

import zipfile
from pathlib import Path
from types import SimpleNamespace

from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.section_break import (
    SECTION_BREAK_MARKER,
    materialize_section_breaks,
)

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REFERENCE = resolve_reference()


class _FakePackage:
    """Package port yang mencatat peran tanpa membaca DOCX hasil Pandoc."""

    def __init__(self) -> None:
        self.roles: tuple[str, ...] = ()

    def open(self, path: str | Path) -> None:
        """Abaikan intermediate karena Pandoc palsu tidak menulis DOCX."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Catat rencana peran yang diterima package."""
        self.roles = tuple(roles)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading."""

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Abaikan verifikasi package pada test alur."""

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        """Tulis byte sintetis agar manifest punya tujuan nyata."""
        Path(path).write_bytes(b"docx")


class _FakeRunner:
    """Pemanggil Pandoc palsu yang mencatat argv pipeline."""

    def __init__(self) -> None:
        self.command: tuple[str, ...] = ()

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan kembalikan proses sukses."""
        self.command = command
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""
    return f"{{{W}}}{local_name}"


def _reference_geometry(reference: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Baca atribut ``w:pgSz`` dan ``w:pgMar`` langsung dari reference."""
    with zipfile.ZipFile(reference) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    section = root.find(f"{_tag('body')}/{_tag('sectPr')}")
    assert section is not None
    size = section.find(_tag("pgSz"))
    margins = section.find(_tag("pgMar"))
    assert size is not None
    assert margins is not None
    return (
        {etree.QName(name).localname: value for name, value in size.attrib.items()},
        {etree.QName(name).localname: value for name, value in margins.attrib.items()},
    )


def _source(tmp_path: Path, body: str) -> Path:
    """Tulis ``document.md`` minimal yang lolos validasi front matter."""
    path = tmp_path / "document.md"
    path.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\nstructure: thesis\n---\n\n" + body,
        encoding="utf-8",
    )
    return path


def test_section_break_becomes_raw_openxml_with_reference_geometry(tmp_path: Path) -> None:
    sizes, margins = _reference_geometry(REFERENCE)

    result = materialize_section_breaks(
        f"Sampul\n\n{SECTION_BREAK_MARKER}\n\n# Pendahuluan\n",
        REFERENCE,
    )

    assert SECTION_BREAK_MARKER not in result
    assert "```{=openxml}" in result
    assert '<w:type w:val="nextPage"/>' in result
    for name, value in sizes.items():
        assert f'w:{name}="{value}"' in result
    for name, value in margins.items():
        assert f'w:{name}="{value}"' in result


def test_section_break_inside_code_fence_is_unchanged() -> None:
    markdown = f"```markdown\n{SECTION_BREAK_MARKER}\n```\n\n# Bab\n"

    assert materialize_section_breaks(markdown, REFERENCE) == markdown


def test_pipeline_materializes_section_break_before_pandoc(tmp_path: Path) -> None:
    package = _FakePackage()
    runner = _FakeRunner()
    source = _source(
        tmp_path,
        "<!-- section: cover -->\n\nSampul\n\n<!-- section-break -->\n\n"
        "<!-- section: body -->\n\n# Pendahuluan\n\nTeks.\n",
    )

    result = pipeline.build_document(
        source,
        tmp_path / "Hasil.docx",
        package,
        pipeline.PipelineOptions(
            reference=REFERENCE,
            runner=runner,
            pandoc_version="3.13",
            keep=True,
        ),
    )

    assert result.materialized is not None
    materialized = result.materialized.read_text(encoding="utf-8")
    assert SECTION_BREAK_MARKER not in materialized
    assert "```{=openxml}" in materialized
    assert package.roles == ("cover", "body")
    assert result.command[1] == str(result.materialized)
