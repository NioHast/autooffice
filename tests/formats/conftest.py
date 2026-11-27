"""Fixture bersama harness konformasi per direktori format.

Setiap subdirektori ``tests/formats/fixtures`` kecuali yang berawalan garis
bawah dianggap satu format. Fixture ``format_case`` memparametrisasi seluruh
direktori format sehingga oracle yang sama berjalan untuk setiap format yang
tersedia. Nama berawalan garis bawah dipakai untuk template atau catatan yang
tidak dibangun.
"""

import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

from autooffice.docx.engine.pipeline import PipelineOptions, PipelineResult, run_pipeline
from autooffice.docx.package import (
    DocumentPackage,
    apply_heading_numbering,
    apply_sections,
    verify_or_raise,
)

__all__ = [
    "BuiltDocument",
    "FormatFixture",
    "PackageAdapter",
    "built",
    "format_case",
]

FIXTURES_ROOT = Path(__file__).resolve().parent / "fixtures"
PANDOC = "pandoc"
PANDOC_FILTER = "autooffice-pandoc-filter"


@dataclass(frozen=True)
class FormatFixture:
    """Satu direktori format beserta berkas masukan wajibnya."""

    name: str
    directory: Path
    document: Path
    reference: Path
    terms: Path | None
    logo: Path | None


@dataclass(frozen=True)
class BuiltDocument:
    """Hasil build satu format yang dipakai seluruh oracle."""

    case: FormatFixture
    result: PipelineResult
    package: DocumentPackage


def _discover_formats() -> tuple[FormatFixture, ...]:
    """Temukan seluruh direktori format, lewati nama berawalan garis bawah."""
    cases: list[FormatFixture] = []
    for directory in sorted(FIXTURES_ROOT.iterdir()):
        if not directory.is_dir() or directory.name.startswith("_"):
            continue
        document = directory / "document.md"
        reference = directory / "reference.docx"
        if not document.is_file():
            raise pytest.UsageError(f"fixture format tanpa document.md: {directory}")
        if not reference.is_file():
            raise pytest.UsageError(f"fixture format tanpa reference.docx: {directory}")
        terms = directory / "terms.txt"
        logo = directory / "logo.jpg"
        cases.append(
            FormatFixture(
                name=directory.name,
                directory=directory,
                document=document,
                reference=reference,
                terms=terms if terms.is_file() else None,
                logo=logo if logo.is_file() else None,
            )
        )
    if not cases:
        raise pytest.UsageError(f"tidak ada fixture format di {FIXTURES_ROOT}")
    return tuple(cases)


FORMAT_FIXTURES = _discover_formats()


@pytest.fixture(
    scope="session",
    params=FORMAT_FIXTURES,
    ids=[case.name for case in FORMAT_FIXTURES],
)
def format_case(request: pytest.FixtureRequest) -> FormatFixture:
    """Direktori format yang sedang diuji."""
    return request.param


class PackageAdapter:
    """Implementasi minimal ``PackagePort`` untuk harness tanpa lapisan CLI."""

    def __init__(self) -> None:
        self._package: DocumentPackage | None = None
        self._caption_labels: Mapping[str, str] | None = None

    def open(self, path: str | Path) -> None:
        """Buka DOCX mentah hasil Pandoc."""
        self._package = DocumentPackage.load(path)

    def save(self, path: str | Path) -> None:
        """Simpan DOCX final secara atomik."""
        self._require().save(path, caption_labels=self._caption_labels)

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Terapkan peran section pada paket."""
        apply_sections(self._require(), roles)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Pasang numbering heading pilihan pada style Heading1-3."""
        apply_heading_numbering(self._require(), num_id)

    def verify(self, *, caption_labels: Mapping[str, str] | None = None) -> None:
        """Verifikasi paket sebelum disimpan."""
        self._caption_labels = caption_labels
        verify_or_raise(self._require(), caption_labels=caption_labels)

    def _require(self) -> DocumentPackage:
        if self._package is None:
            raise RuntimeError("paket DOCX belum dibuka")
        return self._package


def _require_build_tools() -> None:
    """Lewati build bila Pandoc atau filter belum tersedia di lingkungan."""
    missing = [name for name in (PANDOC, PANDOC_FILTER) if shutil.which(name) is None]
    if missing:
        pytest.skip(f"perkakas build tidak tersedia: {', '.join(missing)}")


@pytest.fixture(scope="session")
def built(
    format_case: FormatFixture,
    tmp_path_factory: pytest.TempPathFactory,
) -> BuiltDocument:
    """Bangun satu format lewat ``run_pipeline`` dan buka paket hasilnya."""
    _require_build_tools()
    workspace = tmp_path_factory.mktemp(f"conformance-{format_case.name}")
    output = workspace / "document.docx"
    result = run_pipeline(
        format_case.document,
        output,
        PackageAdapter(),
        PipelineOptions(reference=format_case.reference),
    )
    return BuiltDocument(
        case=format_case,
        result=result,
        package=DocumentPackage.load(output),
    )
