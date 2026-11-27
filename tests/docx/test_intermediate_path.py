"""Tes nama dan path intermediate Pandoc untuk build DOCX."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.engine import pipeline
from autooffice.docx.paths import intermediate_path


class _FakePackage:
    """Package port yang menulis byte DOCX sintetis tanpa membaca intermediate."""

    def __init__(self) -> None:
        self.opened: Path | None = None
        self.saved: Path | None = None

    def open(self, path: str | Path) -> None:
        """Catat path intermediate yang dibuka pipeline."""
        self.opened = Path(path)

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan peran section pada test path."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading pada test path."""

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Abaikan verifikasi package pada test path."""

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        """Tulis byte sintetis agar manifest punya tujuan nyata."""
        self.saved = Path(path)
        self.saved.write_bytes(b"docx")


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


def _source(tmp_path: Path) -> Path:
    """Tulis ``document.md`` minimal yang lolos validasi front matter."""
    path = tmp_path / "document.md"
    path.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n# Pendahuluan\n\nTeks.\n",
        encoding="utf-8",
    )
    return path


def test_intermediate_path_keeps_dots_in_stem() -> None:
    """Titik di dalam ``report_name`` tidak boleh dianggap ekstensi."""
    assert intermediate_path(Path("Tugas.akhir.docx")) == Path("Tugas.akhir.pandoc.docx")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Tugas.docx", "Tugas.pandoc.docx"),
        ("Tugas.akhir.docx", "Tugas.akhir.pandoc.docx"),
        ("Tugas akhir.docx", "Tugas akhir.pandoc.docx"),
        ("Laporan 2026.1.docx", "Laporan 2026.1.pandoc.docx"),
    ],
)
def test_pipeline_uses_shared_intermediate_path(
    tmp_path: Path,
    name: str,
    expected: str,
) -> None:
    source = _source(tmp_path)
    destination = tmp_path / name
    package = _FakePackage()
    runner = _FakeRunner()

    result = pipeline.build_document(
        source,
        destination,
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    assert result.intermediate == intermediate_path(destination)
    assert result.intermediate.name == expected
    assert package.opened == result.intermediate
    assert runner.command[runner.command.index("-o") + 1] == str(result.intermediate)
