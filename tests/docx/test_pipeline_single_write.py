"""Tes materialized Markdown dihitung lebih dulu lalu ditulis satu kali."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.section_break import SECTION_BREAK_MARKER
from autooffice.docx.errors import PipelineError

SOURCE_TEXT = """---
title: "Uji single write"
toc: false
captions:
  enabled: false
structure: thesis
---

# Bab

Isi bab sebelum section break.

<!-- section-break -->

## Sub

Teks setelah section break.
"""

# Teks materialized yang dihasilkan transformasi front matter dan marker
# section-break untuk SOURCE_TEXT. Nilainya dikunci agar refactor tidak
# menggeser satu byte pun.
EXPECTED_MATERIALIZED = (
    "\n# Bab\n\n"
    "Isi bab sebelum section break.\n\n"
    "```{=openxml}\n"
    '<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/>'
    '<w:pgSz w:w="11906" w:h="16838"/>'
    '<w:pgMar w:top="2268" w:right="1701" w:bottom="1701" w:left="2268" '
    'w:header="720" w:footer="720" w:gutter="0"/>'
    "</w:sectPr></w:pPr></w:p>\n"
    "```\n\n"
    "## Sub\n\n"
    "Teks setelah section break.\n"
)


class _FakePackage:
    """Package port yang menulis byte DOCX sintetis tanpa membaca intermediate."""

    def open(self, path: str | Path) -> None:
        """Abaikan DOCX mentah karena runner palsu tidak menulis berkas."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan rencana peran section."""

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
        """Tulis byte sintetis agar manifest punya tujuan nyata."""
        Path(path).write_bytes(b"docx")


class _FakeRunner:
    """Pandoc palsu yang mengembalikan proses sukses tanpa menulis DOCX."""

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Abaikan argv dan environment, lalu laporkan sukses."""
        del command, env
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def _write_source(tmp_path: Path, text: str = SOURCE_TEXT) -> Path:
    """Tulis ``document.md`` dengan line ending LF."""
    source = tmp_path / "document.md"
    source.write_text(text, encoding="utf-8", newline="\n")
    return source


def _workspace(output: Path) -> Path:
    """Workspace build default untuk satu path output."""
    return output.parent / f"{output.stem}.build"


def _build(source: Path, output: Path) -> pipeline.PipelineResult:
    """Jalankan pipeline dengan reference nyata dan runner palsu."""
    return pipeline.build_document(
        source,
        output,
        _FakePackage(),
        pipeline.PipelineOptions(
            reference=resolve_reference(),
            runner=_FakeRunner(),
            pandoc_version="3.13",
            keep=True,
        ),
    )


def test_materialized_markdown_written_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spy pada penulis berkas menghitung tepat satu serialisasi materialized."""
    source = _write_source(tmp_path)
    output = tmp_path / "out" / "Tugas.docx"
    output.parent.mkdir()
    materialized = _workspace(output) / "Tugas.materialized.md"
    original_write_text = Path.write_text
    writes: list[Path] = []

    def counting_write_text(self: Path, data: str, *args: object, **kwargs: object) -> int:
        """Catat penulisan ke materialized lalu teruskan ke implementasi asli."""
        if Path(self) == materialized:
            writes.append(Path(self))
        return original_write_text(self, data, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "write_text", counting_write_text)

    result = _build(source, output)

    assert len(writes) == 1
    assert result.materialized == materialized
    text = materialized.read_text(encoding="utf-8")
    assert not text.startswith("---")
    assert SECTION_BREAK_MARKER not in text


def test_materialized_content_matches_expected_transform(tmp_path: Path) -> None:
    """Front matter dibuang dan marker section-break dimaterialisasi."""
    source = _write_source(tmp_path)
    output = tmp_path / "out" / "Tugas.docx"
    output.parent.mkdir()

    result = _build(source, output)

    assert result.materialized is not None
    assert result.materialized.read_text(encoding="utf-8") == EXPECTED_MATERIALIZED


def test_materialized_write_failure_reports_pipeline_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Kegagalan menulis materialized menjadi error domain pipeline."""
    source = _write_source(tmp_path)
    output = tmp_path / "out" / "Tugas.docx"
    output.parent.mkdir()
    materialized = _workspace(output) / "Tugas.materialized.md"

    def fail_write(self: Path, data: str, *args: object, **kwargs: object) -> int:
        """Gagalkan penulisan ke materialized tanpa menyentuh berkas lain."""
        if Path(self) == materialized:
            raise OSError("disk penuh")
        raise AssertionError("penulisan tak terduga")

    monkeypatch.setattr(Path, "write_text", fail_write)

    with pytest.raises(PipelineError) as error:
        _build(source, output)

    assert error.value.code == "PIPELINE-OUTPUT"
    assert "disk penuh" in str(error.value)
