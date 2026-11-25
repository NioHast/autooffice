"""Jembatan CLI ke engine deck v2 untuk build PPTX, Slides, dan check YAML."""

import importlib
import sys
from pathlib import Path
from typing import cast

from autooffice.deck_next.errors import DeckError

from . import CliError
from .outputs import deck_outputs

__all__ = ["build_deck_command", "build_slides_command", "check_deck_command"]


def build_deck_command(
    input: Path,
    out: Path | None,
    theme: str | None,
    keep: bool,
) -> int:
    """Bangun PPTX dengan engine deck v2 dan kembalikan kode keluar CLI."""
    from autooffice.deck_next import build_deck

    try:
        outputs = deck_outputs(input, out)
        result = build_deck(input, outputs.pptx, theme=theme, keep=keep)
    except DeckError as exc:
        print(f"[ERROR] {exc.code}: {exc.message}", file=sys.stderr)
        return 1
    for warning in result.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    print(f"[OK] Keluaran: {result.output}")
    print(f"[INFO] manifest: {result.manifest}")
    print(f"[INFO] slide: {result.slide_count}")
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
    from autooffice.deck_next.slides.build_slides import (
        SlidesClients,
        SlidesOptions,
        build_slides,
    )
    from autooffice.google import GoogleError

    try:
        outputs = deck_outputs(input, out)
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
        print(f"[ERROR] {exc.code}: {exc.message}", file=sys.stderr)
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


def _google_clients() -> object:
    """Bangun bundle client lewat adapter lane Google atau kredensial OAuth."""
    try:
        module = importlib.import_module(
            "autooffice.deck_next.slides.google_clients"
        )
    except ImportError as exc:
        # Tanpa adapter, auth tetap dijalankan lebih dulu agar pengguna melihat
        # akar masalah kredensial, bukan modul yang belum tersedia.
        _google_credentials()
        raise CliError(
            "adapter Google Slides belum tersedia (slides/google_clients.py)",
            code="CLI-GOOGLE-CLIENT",
            exit_code=1,
        ) from exc
    factory = getattr(module, "build_google_clients", None)
    if callable(factory):
        return factory()
    credentials = _google_credentials()
    return _clients_from_module(module, credentials)


def _google_credentials() -> object:
    """Muat token OAuth pengguna dari path environment atau lokasi default."""
    from autooffice.google.auth import TokenStore, load_credentials

    return load_credentials(None, TokenStore.from_environment())


def _clients_from_module(module: object, credentials: object) -> object:
    """Panggil factory atau class adapter selain ``build_google_clients``."""
    for name in (
        "create_clients",
        "create_google_clients",
        "create_slides_clients",
        "create_google_slides_clients",
        "build_clients",
        "clients_from_credentials",
    ):
        factory = getattr(module, name, None)
        if callable(factory):
            return factory(credentials)
    for name in ("GoogleSlidesClients", "SlidesClients", "GoogleClients"):
        client_class = getattr(module, name, None)
        factory = getattr(client_class, "from_credentials", None)
        if callable(factory):
            return factory(credentials)
    raise CliError(
        "adapter Google Slides tidak menyediakan factory client",
        code="CLI-GOOGLE-CLIENT",
        exit_code=1,
    )


def check_deck_command(input: Path, theme: str | None) -> int:
    """Validasi deck v2 dan kontrak template tanpa menulis output."""
    from autooffice.deck_next import assert_template, load_deck

    try:
        deck = load_deck(input)
        selected_theme = theme if theme is not None else deck.theme_name
        assert_template(selected_theme)
    except DeckError as exc:
        print(f"[ERROR] {exc.code}: {exc.message}", file=sys.stderr)
        return 1
    print(f"[OK] check {input}: bersih")
    return 0
