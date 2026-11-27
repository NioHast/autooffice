"""Jembatan CLI ke engine deck v2 untuk build, dry-run, dan check YAML."""

from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autooffice.deck.copy import Diagnostic
from autooffice.deck.errors import DeckError
from autooffice.deck.model.ir import DeckIR
from autooffice.deck.validation import ValidationIssue, validate_deck_inputs

from .outputs import validate_deck_input, validate_deck_outputs
from .report import BuildReport, CheckReport, CliIssue, issue_from_exception

__all__ = [
    "DeckValidation",
    "build_deck_command",
    "build_slides_command",
    "check_deck_command",
    "dry_run_deck_command",
    "validate_deck",
]


@dataclass(frozen=True, slots=True)
class DeckValidation:
    """Hasil validasi satu deck v2 tanpa menulis output, state, atau remote."""

    deck: DeckIR
    theme: str
    issues: tuple[ValidationIssue, ...]
    diagnostics: tuple[Diagnostic, ...]
    warnings: tuple[str, ...]
    transcript_file: Path | None

    @property
    def has_errors(self) -> bool:
        """True bila engine menemukan minimal satu issue error."""
        return any(issue.severity == "error" for issue in self.issues)


@dataclass(frozen=True, slots=True)
class DeckCounts:
    """Jumlah aset visual yang ditampilkan pada ringkasan build."""

    charts: int
    tables: int
    images: int


def validate_deck(input: Path, theme: str | None) -> DeckValidation:
    """Muat deck v2 lalu validasi input lewat satu jalur engine.

    ``load_deck`` tetap dilakukan di CLI karena ``validate_deck_inputs``
    menerima IR, bukan path. Sisanya (template, copy, transkrip, aset) memakai
    ``autooffice.deck.validation`` sehingga urutan issue identik dengan build.
    Tidak ada direktori, state, atau berkas output yang dibuat.
    """
    from autooffice.deck import load_deck

    deck = load_deck(input)
    result = validate_deck_inputs(deck, input, theme=theme)
    return DeckValidation(
        deck=deck,
        theme=theme if theme is not None else deck.theme_name,
        issues=result.issues,
        diagnostics=result.diagnostics,
        warnings=result.warnings,
        transcript_file=result.transcript_file,
    )


def build_deck_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    keep: bool,
) -> BuildReport:
    """Bangun PPTX dengan engine deck v2 dan kembalikan hasil terstruktur."""
    from autooffice.deck import build_deck

    try:
        outputs = validate_deck_outputs(input, out)
        validation = validate_deck(input, theme)
        if validation.has_errors:
            return _validation_failure(validation, input, targets=("pptx",))
        result = build_deck(input, outputs.pptx, theme=theme, keep=keep)
    except DeckError as exc:
        return _deck_failure(exc, input, targets=("pptx",))
    counts = deck_counts(validation.deck)
    return BuildReport(
        kind="deck",
        source=str(input),
        output=str(result.output),
        manifest=str(result.manifest),
        slides=result.slide_count,
        warnings=result.warnings,
        targets=("pptx",),
        notes=_deck_notes(result),
        charts=counts.charts,
        tables=counts.tables,
        images=counts.images,
    )


def build_slides_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    keep: bool,
    *,
    clients: object | None = None,
) -> BuildReport:
    """Bangun variant Slides dan publish ke Google; tanpa traceback ke pengguna."""
    from autooffice.deck.slides.build_slides import (
        SlidesClients,
        SlidesOptions,
        build_slides,
    )
    from autooffice.google import GoogleError

    try:
        # Urutan: output/state → validasi deck (engine) → kredensial Google →
        # build. Deck yang tidak valid tidak boleh memicu load_credentials atau
        # menulis token, dan state harus dapat ditulis sebelum publish Slides.
        outputs = validate_deck_outputs(input, out, require_writable_state=True)
        validation = validate_deck(input, theme)
        if validation.has_errors:
            return _validation_failure(validation, input, targets=("slides",))
        selected = _google_clients() if clients is None else clients
        result = build_slides(
            input,
            outputs.output_dir,
            SlidesOptions(
                theme=theme,
                keep=keep,
                state_path=outputs.state,
                clients=cast("SlidesClients", selected),
            ),
        )
    except DeckError as exc:
        return _deck_failure(exc, input, targets=("slides",))
    except GoogleError as exc:
        issue = CliIssue(
            code="CLI-GOOGLE",
            path=str(input),
            severity="error",
            message=f"kredensial atau akses Google gagal: {exc}",
        )
        return BuildReport(
            kind="deck",
            source=str(input),
            issues=(issue,),
            exit_code=1,
            targets=("slides",),
        )
    except OSError as exc:
        issue = issue_from_exception(exc, default_code="CLI-IO", path=str(input))
        return BuildReport(
            kind="deck",
            source=str(input),
            issues=(issue,),
            exit_code=1,
            targets=("slides",),
        )
    counts = deck_counts(validation.deck)
    notes = [f"state: {result.state_path}"]
    if result.work_dir is not None:
        notes.append(f"intermediate dipertahankan: {result.work_dir}")
    return BuildReport(
        kind="deck",
        source=str(input),
        output=result.presentation_url,
        slides=len(validation.deck.slides),
        warnings=result.warnings,
        targets=("slides",),
        notes=tuple(notes),
        charts=counts.charts,
        tables=counts.tables,
        images=counts.images,
    )


def check_deck_command(input: Path, theme: str | None) -> CheckReport:
    """Validasi deck v2, template, copy, transkrip, dan aset tanpa menulis output."""
    validate_deck_input(input)
    try:
        validation = validate_deck(input, theme)
    except DeckError as exc:
        return CheckReport(
            kind="deck",
            source=str(input),
            issues=(issue_from_exception(exc),),
            exit_code=1,
        )
    notes = (
        (f"transkrip: {validation.transcript_file}",)
        if validation.transcript_file is not None
        else ()
    )
    return CheckReport(
        kind="deck",
        source=str(input),
        issues=_validation_issues(validation, input),
        warnings=validation.warnings,
        exit_code=1 if validation.has_errors else 0,
        notes=notes,
    )


def dry_run_deck_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    targets: tuple[str, ...],
) -> BuildReport:
    """Validasi penuh deck tanpa menulis output atau memanggil Google."""
    try:
        outputs = validate_deck_outputs(
            input,
            out,
            require_writable_state="slides" in targets,
        )
        validation = validate_deck(input, theme)
    except DeckError as exc:
        return _deck_failure(exc, input, targets=targets)
    if validation.has_errors:
        return _validation_failure(validation, input, targets=targets, dry_run=True)
    counts = deck_counts(validation.deck)
    output = str(outputs.pptx) if "pptx" in targets else None
    notes = (
        (f"transkrip: {validation.transcript_file}",)
        if validation.transcript_file is not None
        else ()
    )
    return BuildReport(
        kind="deck",
        source=str(input),
        output=output,
        slides=len(validation.deck.slides),
        warnings=validation.warnings,
        targets=targets,
        notes=notes,
        dry_run=True,
        charts=counts.charts,
        tables=counts.tables,
        images=counts.images,
    )


def deck_counts(deck: DeckIR) -> DeckCounts:
    """Hitung chart, tabel, dan gambar dari IR untuk ringkasan manusia."""
    blocks = [block for slide in deck.slides for block in slide.blocks]
    return DeckCounts(
        charts=sum(1 for block in blocks if block.kind == "chart"),
        tables=sum(1 for block in blocks if block.kind == "table"),
        images=sum(1 for block in blocks if block.kind in {"image", "diagram"}),
    )


def _deck_notes(result: object) -> tuple[str, ...]:
    """Catatan manusia yang tidak tercakup output dan manifest."""
    notes: list[str] = []
    transcript = getattr(result, "transcript_path", None)
    if transcript is not None:
        notes.append(f"transkrip: {transcript}")
    work_dir = getattr(result, "work_dir", None)
    if work_dir is not None:
        notes.append(f"intermediate dipertahankan: {work_dir}")
    return tuple(notes)


def _deck_failure(
    error: DeckError,
    source: Path,
    *,
    targets: tuple[str, ...],
) -> BuildReport:
    return BuildReport(
        kind="deck",
        source=str(source),
        issues=(issue_from_exception(error),),
        exit_code=1,
        targets=targets,
    )


def _validation_failure(
    validation: DeckValidation,
    source: Path,
    *,
    targets: tuple[str, ...],
    dry_run: bool = False,
) -> BuildReport:
    return BuildReport(
        kind="deck",
        source=str(source),
        issues=_validation_issues(validation, source),
        warnings=validation.warnings,
        exit_code=1,
        targets=targets,
        dry_run=dry_run,
    )


def _validation_issues(
    validation: DeckValidation,
    source: Path,
) -> tuple[CliIssue, ...]:
    return tuple(
        CliIssue(
            code=issue.code,
            path=issue.path or str(source),
            severity="error" if issue.severity == "error" else "warning",
            message=issue.message,
        )
        for issue in validation.issues
    )


def _google_clients() -> object:
    """Bangun bundle client Drive, Sheets, dan Slides dari kredensial pengguna."""
    from autooffice.deck.slides.google_clients import build_google_clients

    return build_google_clients()
