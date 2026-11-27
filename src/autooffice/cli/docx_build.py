"""Build DOCX melalui engine ``autooffice.docx``.

Modul ini menjembatani permukaan CLI ke pipeline DOCX: menyiapkan path
keluaran, membungkus :class:`~autooffice.docx.package.DocumentPackage`
sebagai ``PackagePort``, meneruskan ``--keep`` ke ``PipelineOptions``, lalu
membersihkan intermediate sesuai nilai yang sama. Impor domain dilakukan di
dalam fungsi agar ``autooffice --help`` tetap ringan.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from . import CliError
from .build import BuildOutcome
from .outputs import docx_output_path, ensure_directory
from .targets import InputKind

if TYPE_CHECKING:
    from autooffice.docx.package import DocumentPackage

__all__ = ["DocumentPackageAdapter", "build_document"]

DOCX_ERROR = "CLI-DOCX"
OUTPUT_ERROR = "CLI-OUTPUT"


class DocumentPackageAdapter:
    """Implementasi ``PackagePort`` di atas paket DOCX berbasis ``lxml``."""

    def __init__(self) -> None:
        self._package: DocumentPackage | None = None
        self._caption_labels: Mapping[str, str] | None = None

    def open(self, path: str | Path) -> None:
        """Buka DOCX mentah hasil Pandoc dari ``path``."""
        from autooffice.docx.package import DocumentPackage

        self._package = DocumentPackage.load(path)

    def save(self, path: str | Path) -> None:
        """Simpan paket final secara atomik ke ``path``."""
        self._require().save(path, caption_labels=self._caption_labels)

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Terapkan ``sectPr`` dan footer untuk setiap peran section."""
        from autooffice.docx.package import apply_sections

        apply_sections(self._require(), roles)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Pasang ``numId`` numbering heading pada style Heading1-3."""
        from autooffice.docx.package import apply_heading_numbering

        apply_heading_numbering(self._require(), num_id)

    def verify(self, *, caption_labels: Mapping[str, str] | None = None) -> None:
        """Verifikasi section, footer, field, dan footnote sebelum simpan."""
        from autooffice.docx.package import verify_or_raise

        self._caption_labels = caption_labels
        verify_or_raise(self._require(), caption_labels=caption_labels)

    def _require(self) -> DocumentPackage:
        if self._package is None:
            raise CliError(
                "package DOCX belum dibuka",
                code=DOCX_ERROR,
                exit_code=1,
            )
        return self._package


def build_document(
    source: Path,
    targets: Sequence[str],
    *,
    out: Path | None = None,
    keep: bool = False,
    dry_run: bool = False,
) -> BuildOutcome:
    """Bangun DOCX dengan engine DOCX dan kembalikan hasil untuk dicetak CLI."""
    from autooffice.docx.config.schema import validate_front_matter
    from autooffice.docx.document import read_document
    from autooffice.docx.engine import pipeline
    from autooffice.docx.errors import DocxNextError
    from autooffice.docx.paths import intermediate_path

    try:
        document = read_document(source)
        if dry_run:
            validate_front_matter(document.front_matter)
    except DocxNextError as error:
        raise _docx_failure(source, error) from error

    output = docx_output_path(source, _report_name(document.front_matter, source), out)
    if dry_run:
        from autooffice.docx.engine.manifest import MANIFEST_NAME

        manifest = output.parent / MANIFEST_NAME
        _require_pipeline(pipeline)
        plan_notes = [f"direktori output: {output.parent}"]
        if keep:
            plan_notes.append(f"intermediate dipertahankan: {intermediate_path(output)}")
        return BuildOutcome(
            source=source,
            kind=InputKind.MARKDOWN,
            targets=tuple(targets),
            files=(output, manifest),
            notes=tuple(plan_notes),
            dry_run=True,
        )

    intermediate = intermediate_path(output)
    warnings: list[str] = []
    ensure_directory(output.parent)
    try:
        result = pipeline.run_pipeline(
            source,
            output,
            DocumentPackageAdapter(),
            pipeline.PipelineOptions(keep=keep),
        )
    except DocxNextError as error:
        raise _docx_failure(source, error) from error
    finally:
        if not keep:
            discarded = _discard_intermediate(intermediate)
            if discarded is not None:
                warnings.append(discarded)

    warnings.extend(result.warnings)
    if not result.output.is_file():
        raise CliError(
            f"engine DOCX tidak menghasilkan DOCX: {result.output}",
            code=OUTPUT_ERROR,
            exit_code=1,
            path=str(result.output),
        )
    notes: list[str] = []
    if keep:
        notes.append(f"intermediate dipertahankan: {result.intermediate}")
    return BuildOutcome(
        source=source,
        kind=InputKind.MARKDOWN,
        targets=tuple(targets),
        files=(result.output, result.manifest),
        warnings=tuple(warnings),
        notes=tuple(notes),
    )


def _report_name(front_matter: Mapping[str, object], source: Path) -> str:
    """Ambil ``report_name`` wajib dari front matter."""
    value = front_matter.get("report_name")
    if not isinstance(value, str) or not value.strip():
        raise CliError(
            "report_name kosong; isi front matter sebelum build",
            code="CLI-REPORT-NAME",
            exit_code=2,
            path=str(source),
        )
    return value.strip()


def _discard_intermediate(path: Path) -> str | None:
    """Hapus intermediate; kembalikan warning bila gagal, bukan menggagalkan build."""
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        return f"intermediate tidak dapat dihapus: {path}: {error}"
    return None


def _require_pipeline(pipeline: object) -> None:
    """Pastikan pipeline DOCX tersedia pada dry-run tanpa menjalankan Pandoc."""
    if not callable(getattr(pipeline, "run_pipeline", None)):
        raise CliError(
            "pipeline DOCX tidak tersedia",
            code=DOCX_ERROR,
            exit_code=1,
        )


def _docx_failure(source: Path, error: Exception) -> CliError:
    """Bungkus pesan engine beserta catatan rollback menjadi error CLI.

    Kode domain asli dipertahankan agar keluaran JSON memakai kode yang sama
    dengan engine, bukan kode pembungkus generik.
    """
    message = getattr(error, "message", None)
    if not isinstance(message, str):
        message = str(error)
    for note in getattr(error, "__notes__", ()):
        message = f"{message}\ncatatan: {note}"
    code = getattr(error, "code", None)
    return CliError(
        message,
        code=code if isinstance(code, str) and code else DOCX_ERROR,
        exit_code=1,
        path=str(source),
    )
