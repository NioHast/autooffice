"""Jembatan CLI ke engine deck v2 untuk build, dry-run, dan check YAML."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autooffice.deck.copy import Diagnostic
from autooffice.deck.errors import DeckError
from autooffice.deck.model.ir import DeckIR
from autooffice.deck.validation import ValidationIssue, validate_deck_inputs

from . import CliError
from .outputs import validate_deck_input, validate_deck_outputs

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
) -> int:
    """Bangun PPTX dengan engine deck v2 dan kembalikan kode keluar CLI."""
    from autooffice.deck import build_deck

    try:
        outputs = validate_deck_outputs(input, out)
        result = build_deck(input, outputs.pptx, theme=theme, keep=keep)
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    for warning in result.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    print(f"[OK] Keluaran: {result.output}")
    print(f"[INFO] manifest: {result.manifest}")
    print(f"[INFO] slide: {result.slide_count}")
    if result.transcript_path is not None:
        print(f"[INFO] transkrip: {result.transcript_path}")
    if result.work_dir is not None:
        print(f"[INFO] intermediate dipertahankan: {result.work_dir}")
    return 0


def build_slides_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    keep: bool,
    *,
    clients: object | None = None,
) -> int:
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
            _print_issues(validation.issues, input)
            return 1
        selected = _google_clients() if clients is None else clients
        result = build_slides(
            input,
            outputs.output_dir,
            SlidesOptions(
                theme=theme,
                keep=keep,
                state_path=outputs.state,
                clients=cast(SlidesClients, selected),
            ),
        )
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    except GoogleError as exc:
        print(f"[ERROR] kredensial atau akses Google gagal: {exc}", file=sys.stderr)
        return 1
    except CliError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return exc.exit_code
    except OSError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    for warning in result.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    print(f"[OK] Presentasi: {result.presentation_url}")
    print(f"[INFO] state: {result.state_path}")
    if result.work_dir is not None:
        print(f"[INFO] intermediate dipertahankan: {result.work_dir}")
    return 0


def check_deck_command(input: Path, theme: str | None) -> int:
    """Validasi deck v2, template, copy, transkrip, dan aset tanpa menulis output."""
    validate_deck_input(input)
    try:
        validation = validate_deck(input, theme)
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    _print_issues(validation.issues, input)
    _print_warnings(validation.warnings)
    if validation.has_errors:
        return 1
    if validation.transcript_file is not None:
        print(f"[INFO] transkrip: {validation.transcript_file}")
    print(f"[OK] check {input}: bersih")
    return 0


def dry_run_deck_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    targets: tuple[str, ...],
) -> int:
    """Validasi penuh deck tanpa menulis output atau memanggil Google.

    Validasi output dan state memakai fungsi yang sama dengan build, sehingga
    stem, direktori output, dan identitas ``.autooffice`` diperiksa identik
    tanpa membuat direktori. Warning copy dan jumlah slide dilaporkan ke
    stdout agar pengguna melihat rencana tanpa efek samping.
    """
    try:
        validate_deck_outputs(
            input,
            out,
            require_writable_state="slides" in targets,
        )
        validation = validate_deck(input, theme)
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    _print_issues(validation.issues, input)
    if validation.has_errors:
        return 1
    _print_warnings(validation.warnings, to_stdout=True)
    if validation.transcript_file is not None:
        print(f"[INFO] transkrip: {validation.transcript_file}")
    print(f"[OK] dry-run {input}: valid")
    print(f"[INFO] slide: {len(validation.deck.slides)}")
    print(f"[INFO] target: {', '.join(targets)}")
    return 0


def _print_deck_error(error: DeckError) -> None:
    """Cetak error domain deck dengan format ``[ERROR] KODE: path: pesan``."""
    print(f"[ERROR] {error.code}: {error.path}: {error.message}", file=sys.stderr)


def _print_issues(issues: tuple[ValidationIssue, ...], source: Path) -> None:
    """Cetak setiap issue engine dengan format error CLI yang sama."""
    for issue in issues:
        path = issue.path if issue.path is not None else str(source)
        print(f"[ERROR] {issue.code}: {path}: {issue.message}", file=sys.stderr)


def _print_warnings(warnings: tuple[str, ...], *, to_stdout: bool = False) -> None:
    """Cetak warning engine dengan label yang sama di check dan dry-run."""
    stream = sys.stdout if to_stdout else sys.stderr
    for warning in warnings:
        print(f"[PERINGATAN] {warning}", file=stream)


def _google_clients() -> object:
    """Bangun bundle client Drive, Sheets, dan Slides dari kredensial pengguna."""
    from autooffice.deck.slides.google_clients import build_google_clients

    return build_google_clients()
