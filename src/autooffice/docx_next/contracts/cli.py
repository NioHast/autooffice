"""Kontrak antarmuka CLI untuk engine, output, dan intermediate build.

Kasus di modul ini memanggil parser dan validator CLI nyata. Kasus yang
menyentuh berkas memakai direktori sementara agar tidak menulis ke repo.

Intermediate engine baru, termasuk yang dipertahankan ``--keep``, ditulis di
direktori output sebagai ``<stem>.pandoc.docx``; lokasinya tidak mengikuti
direktori ``document.md``.
"""

import contextlib
import importlib.metadata
import io
import tempfile
from pathlib import Path

from autooffice.cli import CliError
from autooffice.cli.main import _run_build, _validate_engine_flags, build_parser
from autooffice.cli.targets import InputKind
from autooffice.docx_next.contracts import Case, Contract, Invariant

FILTER_ENTRY_POINT = "autooffice-pandoc-filter"
FILTER_ENTRY_VALUE = "autooffice.docx_next.filter.__main__:main"


def _engine_default() -> str:
    """Engine bawaan diterima untuk input Markdown."""
    args = build_parser().parse_args(["build", "document.md"])
    engine = str(args.engine)
    _validate_engine_flags(engine, InputKind.MARKDOWN, keep=False, terms=False)
    return engine


def _engine_next() -> str:
    """Nilai engine ``next`` diterima untuk input Markdown."""
    args = build_parser().parse_args(["build", "document.md", "--engine", "next"])
    engine = str(args.engine)
    _validate_engine_flags(engine, InputKind.MARKDOWN, keep=False, terms=False)
    return engine


def _unknown_engine() -> None:
    """Nilai engine asing ditolak dengan ``CLI-ENGINE``."""
    args = build_parser().parse_args(["build", "document.md", "--engine", "turbo"])
    _validate_engine_flags(str(args.engine), InputKind.MARKDOWN, keep=False, terms=False)


def _next_engine_for_deck() -> None:
    """Engine ``next`` ditolak untuk input deck YAML."""
    args = build_parser().parse_args(["build", "deck.yaml", "--target", "pptx", "--engine", "next"])
    _validate_engine_flags(str(args.engine), InputKind.DECK, keep=False, terms=False)


def _keep_for_deck() -> None:
    """``--keep`` ditolak untuk input deck YAML."""
    args = build_parser().parse_args(["build", "deck.yaml", "--target", "pptx", "--keep"])
    _validate_engine_flags(
        str(args.engine),
        InputKind.DECK,
        keep=bool(args.keep),
        terms=bool(args.terms),
    )


def _out_for_file() -> None:
    """``--out`` yang menunjuk berkas ditolak sebelum build."""
    with tempfile.TemporaryDirectory(prefix="cli-contract-") as directory:
        root = Path(directory)
        source = root / "document.md"
        source.write_text("# Bab\n", encoding="utf-8")
        out = root / "Laporan.docx"
        out.write_text("bukan direktori", encoding="utf-8")
        args = build_parser().parse_args(
            ["build", str(source), "--target", "docx", "--out", str(out)]
        )
        _run_build(args)


def _reject_unknown_flags() -> bool:
    """Parser menolak setiap flag yang tidak dikenal, bukan mengabaikannya."""
    for argv in (
        ["build", "document.md", "--flag-asing"],
        ["doctor", "--flag-asing"],
    ):
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                build_parser().parse_args(argv)
        except SystemExit as error:
            if error.code != 2:
                return False
        else:
            return False
    return True


def _filter_entry_point() -> bool:
    """Entry point filter Pandoc terpasang dan menunjuk fungsi ``main``."""
    entries = [
        entry
        for entry in importlib.metadata.entry_points(group="console_scripts")
        if entry.name == FILTER_ENTRY_POINT
    ]
    if len(entries) != 1:
        return False
    entry = entries[0]
    return entry.value == FILTER_ENTRY_VALUE and callable(entry.load())


CONTRACT = Contract(
    lane="1.3-cli-engine",
    scope=("src/autooffice/cli/**", "docs/contracts/cli.md"),
    implemented=True,
    invariants=(Invariant("no_unknown_flag_silent", _reject_unknown_flags),),
    error_codes=(
        "CLI-ENGINE",
        "CLI-FLAG",
        "CLI-OUT-NOT-DIR",
        "CLI-OUTPUT",
    ),
    budget_ms=None,
    config=(),
    literals=(),
    cases=(
        Case("engine_default_is_accepted", _engine_default, "legacy"),
        Case("engine_next_is_accepted", _engine_next, "next"),
        Case("unknown_engine_is_rejected", _unknown_engine, CliError, "CLI-ENGINE"),
        Case("next_engine_rejects_deck_input", _next_engine_for_deck, CliError, "CLI-ENGINE"),
        Case("keep_rejects_deck_input", _keep_for_deck, CliError, "CLI-FLAG"),
        Case("out_rejects_unsafe_name", _out_for_file, CliError, "CLI-OUT-NOT-DIR"),
        Case("filter_entry_point_resolves", _filter_entry_point, True),
    ),
)
