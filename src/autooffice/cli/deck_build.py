"""Jembatan CLI ke engine deck v2 untuk build, dry-run, dan check YAML."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from autooffice.deck.copy import Diagnostic, has_errors
from autooffice.deck.errors import DECK_INPUT, DeckError
from autooffice.deck.model.ir import DeckIR

from . import CliError
from .deck_assets import MissingAsset, format_missing_assets, missing_deck_assets
from .outputs import validate_deck_outputs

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
    diagnostics: tuple[Diagnostic, ...]
    transcript_file: Path | None
    missing_assets: tuple[MissingAsset, ...]

    @property
    def has_errors(self) -> bool:
        """True bila copy checker atau deteksi aset menemukan error."""
        return bool(self.missing_assets) or has_errors(self.diagnostics)


def validate_deck(input: Path, theme: str | None) -> DeckValidation:
    """Muat deck v2 dan validasi template, copy, transkrip, serta aset.

    Semua langkah bersifat baca saja: tidak ada direktori, state, atau berkas
    output yang dibuat. Error domain dilempar sebagai ``DeckError`` agar build,
    dry-run, dan check memakai kode error yang sama.
    """
    from autooffice.deck import assert_template, load_deck
    from autooffice.deck.copy import check_copy, load_copy_config_for_deck
    from autooffice.deck.transcript import load_transcript, transcript_path

    deck = load_deck(input)
    selected_theme = theme if theme is not None else deck.theme_name
    assert_template(selected_theme)
    copy_config = load_copy_config_for_deck(input)
    transcript_file = transcript_path(input)
    transcript = None
    if transcript_file.exists():
        transcript = load_transcript(
            transcript_file,
            [slide.slide_id for slide in deck.slides],
        )
    diagnostics = check_copy(deck, copy_config, transcript=transcript)
    return DeckValidation(
        deck=deck,
        theme=selected_theme,
        diagnostics=diagnostics,
        transcript_file=transcript_file if transcript is not None else None,
        missing_assets=missing_deck_assets(deck, input.parent),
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
        _require_assets(input)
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
        # Validasi output dan state lebih dulu agar error penggunaan sama dengan
        # dry-run; kredensial baru diperiksa setelah path build pasti valid.
        outputs = validate_deck_outputs(input, out)
        selected = _google_clients() if clients is None else clients
        _require_assets(input)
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
    try:
        validation = validate_deck(input, theme)
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    _print_diagnostics(validation.diagnostics)
    if validation.missing_assets:
        _print_deck_error(_deck_asset_error(input, validation.missing_assets))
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
        validate_deck_outputs(input, out)
        validation = validate_deck(input, theme)
    except DeckError as exc:
        _print_deck_error(exc)
        return 1
    for diagnostic in validation.diagnostics:
        if diagnostic.severity == "error":
            print(f"[ERROR] {diagnostic.format()}", file=sys.stderr)
    if validation.missing_assets:
        _print_deck_error(_deck_asset_error(input, validation.missing_assets))
    if validation.has_errors:
        return 1
    for diagnostic in validation.diagnostics:
        if diagnostic.severity == "warning":
            print(f"[PERINGATAN] {diagnostic.format()}")
    if validation.transcript_file is not None:
        print(f"[INFO] transkrip: {validation.transcript_file}")
    print(f"[OK] dry-run {input}: valid")
    print(f"[INFO] slide: {len(validation.deck.slides)}")
    print(f"[INFO] target: {', '.join(targets)}")
    return 0


def _require_assets(input: Path) -> None:
    """Gagalkan build sebelum render bila ada aset yang tidak valid."""
    from autooffice.deck import load_deck

    missing = missing_deck_assets(load_deck(input), input.parent)
    if missing:
        raise _deck_asset_error(input, missing)


def _deck_asset_error(source: Path, missing: tuple[MissingAsset, ...]) -> DeckError:
    """Bangun error domain ``DECK-INPUT`` untuk aset deck yang tidak valid.

    Dipakai build, check, dan dry-run agar ketiganya memakai kode, path, dan
    rangkuman pesan yang sama.
    """
    return DeckError(
        DECK_INPUT,
        f"aset deck tidak valid: {format_missing_assets(missing)}",
        path=str(source),
    )


def _print_deck_error(error: DeckError) -> None:
    """Cetak error domain deck dengan format ``[ERROR] KODE: path: pesan``."""
    print(f"[ERROR] {error.code}: {error.path}: {error.message}", file=sys.stderr)


def _print_diagnostics(diagnostics: tuple[Diagnostic, ...]) -> None:
    """Cetak temuan copy checker dengan label severity."""
    for diagnostic in diagnostics:
        label = "[ERROR]" if diagnostic.severity == "error" else "[PERINGATAN]"
        print(f"{label} {diagnostic.format()}", file=sys.stderr)


def _google_clients() -> object:
    """Bangun bundle client Drive, Sheets, dan Slides dari kredensial pengguna."""
    from autooffice.deck.slides.google_clients import build_google_clients

    return build_google_clients()
