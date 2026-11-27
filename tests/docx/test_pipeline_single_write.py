"""Tes materialized Markdown dihitung lebih dulu lalu ditulis satu kali."""

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.section_break import SECTION_BREAK_MARKER
from autooffice.docx.plantuml import PlantUmlError, render_hash

CODE_SEQUENCE = "@startuml\nAlice -> Bob: Halo\n@enduml"
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)

SOURCE_TEXT = """---
title: "Uji single write"
toc: false
captions:
  enabled: false
structure: thesis
---

# Bab

```{.plantuml caption="Diagram alur"}
@startuml
Alice -> Bob: Halo
@enduml
```

<!-- section-break -->

## Sub

Teks setelah diagram.
"""

# Teks materialized yang dihasilkan pipeline lama (tiga serialisasi) untuk
# SOURCE_TEXT. Nilainya dikunci agar refactor tidak menggeser satu byte pun.
PRE_REFACTOR_MATERIALIZED = (
    "\n# Bab\n\n"
    "![Diagram alur](gambar/plantuml-f0435a8ee54f.png)\n\n"
    "```{=openxml}\n"
    '<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/>'
    '<w:pgSz w:w="11906" w:h="16838"/>'
    '<w:pgMar w:top="2268" w:right="1701" w:bottom="1701" w:left="2268" '
    'w:header="720" w:footer="720" w:gutter="0"/>'
    "</w:sectPr></w:pPr></w:p>\n"
    "```\n\n"
    "## Sub\n\n"
    "Teks setelah diagram.\n"
)


class _FakePackage:
    """Package port yang menulis byte DOCX sintetis tanpa membaca intermediate."""

    def open(self, path: str | Path) -> None:
        """Abaikan DOCX mentah karena runner palsu tidak menulis berkas."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan rencana peran section."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading."""

    def apply_update_fields(self) -> None:
        """Abaikan update field."""

    def verify(self) -> None:
        """Abaikan verifikasi package."""

    def save(self, path: str | Path) -> None:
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


def _seed_png(output: Path) -> None:
    """Sediakan PNG valid agar tahap PlantUML tidak memanggil engine."""
    image = _workspace(output) / "gambar" / f"plantuml-{render_hash(CODE_SEQUENCE)}.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(PNG_1X1)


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
            plantuml=output.parent / "tidak-ada-plantuml",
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
    _seed_png(output)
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
    assert "```{.plantuml" not in text


def test_materialized_content_matches_pre_refactor_output(tmp_path: Path) -> None:
    """Front matter, PlantUML, dan marker menghasilkan teks yang sama seperti sebelumnya."""
    source = _write_source(tmp_path)
    output = tmp_path / "out" / "Tugas.docx"
    output.parent.mkdir()
    _seed_png(output)

    result = _build(source, output)

    assert result.materialized is not None
    assert result.materialized.read_text(encoding="utf-8") == PRE_REFACTOR_MATERIALIZED


def test_plantuml_error_reports_line_in_original_document(tmp_path: Path) -> None:
    """Nomor baris error tetap dihitung dari sumber lengkap, bukan body tanpa front matter."""
    source_text = (
        "---\n"
        'title: "Uji baris"\n'
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "---\n"
        "\n"
        "# Bab\n"
        "\n"
        '```{.plantuml caption="Diagram rusak"}\n'
        "@startuml\n"
        "Alice -> Bob: Halo\n"
    )
    source = _write_source(tmp_path, source_text)
    expected_line = source_text[: source_text.index("```{.plantuml")].count("\n") + 1

    with pytest.raises(PlantUmlError) as error:
        _build(source, tmp_path / "out" / "Tugas.docx")

    assert error.value.code == "PLANTUML-INPUT"
    assert f"{source}:{expected_line}:" in str(error.value)
    assert expected_line == 10
