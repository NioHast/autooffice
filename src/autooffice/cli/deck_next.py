"""Jembatan CLI ke engine deck v2 untuk build PPTX dan check YAML."""

import sys
from pathlib import Path

from autooffice.deck_next.errors import DeckError

from .outputs import deck_outputs

__all__ = ["build_deck_command", "check_deck_command"]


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
