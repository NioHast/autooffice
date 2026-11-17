"""Stage ``terms``: italic istilah format dan gate glosarium opsional.

Stage selalu aktif bila direktori format memiliki ``terms.yaml``. Pada mode
default, stage hanya menerapkan istilah dari berkas itu ke paragraf prosa body
dan catatan kaki tanpa menulis review file dan tanpa memverifikasi glosarium.
Dengan ``--terms``, stage menjalankan alur glosarium lengkap: check, apply,
verify, dan review.

Pada mode ``--terms``, marker ``{{?…?}}`` dihapus dari semua paragraf
non-kode, termasuk heading, caption, sel tabel, dan catatan kaki. Style
``IstilahReview`` hanya dipasang pada paragraf prosa; paragraf non-prosa
menyimpan isi marker sebagai teks biasa dan isinya tetap masuk daftar review.
Mode default tidak memproses marker (``handle_markers=False``) dan
mempertahankannya apa adanya. Catatan kaki diproses di part
``word/footnotes.xml`` dengan aturan kode yang sama seperti body pada kedua
mode.
"""

import time
from pathlib import Path

from .. import paths
from ..pipeline import BaseStage, StageName, StageResult, canonical_prefix
from ..terms import (
    Glossary,
    GlossaryError,
    TermsError,
    apply_terms,
    collect_markdown_terms,
    find_format_terms,
    load_format_terms,
    load_glossary,
    merge_glossaries,
    unique_terms,
    verify_terms,
    write_review_file,
)

REVIEW_RELATIVE = Path(".laporan") / "istilah-baru.txt"


def review_path_for(document_path: str | Path) -> Path:
    """Lokasi baku review istilah di samping ``document.md``."""

    return Path(document_path).resolve().parent / REVIEW_RELATIVE


def _same_path(first: Path, second: Path) -> bool:
    try:
        return first.resolve() == second.resolve()
    except OSError:
        return first == second


def _code_detect_styles(ctx: object) -> tuple[str, ...] | None:
    """Daftar style kode dari ``ctx.format.code.detect_styles``."""

    format_value = getattr(ctx, "format", None)
    code_value = getattr(format_value, "code", None) if format_value is not None else None
    styles = getattr(code_value, "detect_styles", None) if code_value is not None else None
    return tuple(styles) if styles is not None else None


def resolve_glossary(
    document_path: str | Path,
    override: str | Path | Glossary | None = None,
) -> Glossary:
    """Muat glosarium package, override eksplisit, lalu user di samping dokumen.

    Urutan merge adalah paket, override eksplisit, lalu
    ``<document_dir>/istilah.tsv`` pengguna. Karena merge dilakukan per frasa
    (casefold), entri pengguna mengalahkan override eksplisit dan paket;
    override eksplisit mengalahkan paket. ``override`` eksplisit (mis.
    ``ctx.glossary``) harus berupa path atau :class:`Glossary`. Glosarium
    package wajib ada: instalasi yang rusak tidak boleh ditutupi oleh
    glosarium user.
    """

    if override is not None and not isinstance(override, str | Path | Glossary):
        raise GlossaryError(
            "glossary eksplisit harus berupa path atau Glossary; "
            f"diterima {type(override).__name__}",
            code="GLOSSARY-TYPE",
            path=Path(document_path),
        )

    document_dir = Path(document_path).resolve().parent
    package_path = paths.glossary_file()
    explicit_glossary: Glossary | None = override if isinstance(override, Glossary) else None
    candidates: list[Path] = []
    if isinstance(override, str | Path):
        candidates.append(Path(override))
    user_path = document_dir / "istilah.tsv"
    if user_path.exists():
        candidates.append(user_path)

    unique_candidates: list[Path] = []
    for candidate in candidates:
        if _same_path(Path(candidate), package_path):
            continue
        if any(_same_path(Path(candidate), known) for known in unique_candidates):
            continue
        unique_candidates.append(Path(candidate))

    glossary = load_glossary(package_path)
    if explicit_glossary is not None:
        glossary = merge_glossaries(glossary, explicit_glossary)
    for candidate in unique_candidates:
        glossary = merge_glossaries(glossary, load_glossary(candidate))
    return glossary


class TermsStage(BaseStage):
    """Check Markdown, apply istilah, verify, dan tulis review file."""

    name = StageName.TERMS
    order = 120
    requires = canonical_prefix(StageName.TERMS)
    mutates = frozenset({"word/document.xml", "word/styles.xml", "word/footnotes.xml"})

    def enabled(self, ctx: object) -> bool:
        options = getattr(ctx, "options", None)
        if bool(getattr(options, "terms", False)):
            return True
        return find_format_terms(getattr(ctx, "format", None)) is not None

    def run(self, ctx: object) -> StageResult:
        """Terapkan istilah format atau jalankan gate glosarium.

        Mode default hanya menerapkan ``terms.yaml`` format ke prosa body dan
        catatan kaki dan tidak menulis review file. Mode ``--terms``
        mempertahankan perilaku glosarium: terapkan, verifikasi, dan tulis
        daftar review. Melempar ``TermsError`` bila package belum tersedia
        atau verifikasi menemukan pelanggaran.
        """

        started = time.monotonic()
        if not self.enabled(ctx):
            return StageResult(
                stage=self.name.value,
                status="skipped",
                changed=False,
                duration_ms=int((time.monotonic() - started) * 1000),
                metrics={"terms": 0},
            )

        package = getattr(ctx, "package", None)
        if package is None:
            raise TermsError(
                "stage terms membutuhkan DocumentPackage hasil Pandoc",
                code="TERMS-NO-PACKAGE",
                path=getattr(getattr(ctx, "document", None), "path", None),
            )

        document = ctx.document  # type: ignore[attr-defined]
        format_terms_path = find_format_terms(getattr(ctx, "format", None))
        detect_styles = _code_detect_styles(ctx)
        options = getattr(ctx, "options", None)
        glossary_mode = bool(getattr(options, "terms", False))

        if not glossary_mode:
            if format_terms_path is None:
                return StageResult(
                    stage=self.name.value,
                    status="skipped",
                    changed=False,
                    duration_ms=int((time.monotonic() - started) * 1000),
                    metrics={"terms": 0},
                )
            format_glossary = load_format_terms(format_terms_path)
            report = apply_terms(
                package,
                format_glossary,
                detect_styles=detect_styles,
                handle_markers=False,
                always_ensure_styles=False,
            )
            return StageResult(
                stage=self.name.value,
                status="ok",
                changed=report.changed,
                duration_ms=int((time.monotonic() - started) * 1000),
                metrics={
                    "applied": report.applied,
                    "mode": "format",
                    "format_terms": len(format_glossary),
                    "skipped_non_body": report.skipped_non_body,
                    "markers_removed_non_body": report.markers_removed_non_body,
                },
                warnings=report.warnings,
            )

        merged_format_terms = (
            load_format_terms(format_terms_path) if format_terms_path is not None else None
        )
        glossary = resolve_glossary(
            document.path,
            getattr(ctx, "glossary", None),
        )
        if merged_format_terms is not None:
            glossary = merge_glossaries(merged_format_terms, glossary)
        markdown_terms = collect_markdown_terms(document.body)

        report = apply_terms(package, glossary, detect_styles=detect_styles)
        verification = verify_terms(package, glossary, detect_styles=detect_styles)

        reviews = unique_terms((*report.reviews, *markdown_terms))
        review_path = review_path_for(document.path)
        write_review_file(review_path, reviews)

        if verification.violations:
            detail = "\n".join(verification.violations)
            raise TermsError(
                "verifikasi istilah gagal:\n" + detail,
                code="TERMS-VERIFY",
                path=review_path,
            )

        artifacts = getattr(ctx, "artifacts", None)
        if artifacts is not None:
            keys = artifacts.keys() if hasattr(artifacts, "keys") else ()
            if "terms_review" not in keys:
                artifacts.put("terms_review", review_path)

        warnings = tuple(report.warnings) + tuple(verification.warnings)
        return StageResult(
            stage=self.name.value,
            status="ok",
            changed=bool(report.changed),
            duration_ms=int((time.monotonic() - started) * 1000),
            metrics={
                "applied": report.applied,
                "reviews": len(reviews),
                "violations": 0,
                "skipped_bibliography": report.skipped_bibliography,
                "skipped_non_body": report.skipped_non_body,
                "markers_removed_non_body": report.markers_removed_non_body,
                "glossary_entries": len(glossary),
                "format_terms": len(merged_format_terms) if merged_format_terms is not None else 0,
                "mode": "glossary",
            },
            warnings=warnings,
            artifacts=(review_path,),
        )


__all__ = [
    "REVIEW_RELATIVE",
    "TermsStage",
    "resolve_glossary",
    "review_path_for",
]
