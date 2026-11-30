"""Kontrak antarmuka CLI untuk engine DOCX, output, dan intermediate build.

Kasus di modul ini memanggil parser dan validator CLI nyata. Kasus yang
menyentuh berkas memakai direktori sementara agar tidak menulis ke repo.

Intermediate engine DOCX, termasuk yang dipertahankan ``--keep``, ditulis di
direktori output sebagai ``<stem>.pandoc.docx``; lokasinya tidak mengikuti
direktori ``document.md``.
"""

import contextlib
import importlib.metadata
import io
import tempfile
from pathlib import Path

from autooffice.cli import CliError
from autooffice.cli.main import _run_build, build_parser
from autooffice.docx.contracts import Case, Contract, Invariant

FILTER_ENTRY_POINT = "autooffice-pandoc-filter"
FILTER_ENTRY_VALUE = "autooffice.docx.filter.__main__:main"

DECK_KEEP_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Kontrak keep
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Kontrak keep
    author: Tim AutoOffice
  - id: s02
    layout: table
    kicker: DATA
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
"""


def _markdown_uses_docx_engine() -> bool:
    """Parser Markdown tidak lagi menerima pemilih engine dan bawaan hemat."""
    args = build_parser().parse_args(["build", "document.md"])
    return not hasattr(args, "engine") and args.keep is False


def _rejects_flag(flag: str) -> bool:
    """Parser menolak flag build yang sudah dihapus dengan exit code 2."""
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            build_parser().parse_args(["build", "document.md", flag, "nilai"])
    except SystemExit as error:
        return error.code == 2
    return False


def _engine_flag_is_rejected() -> bool:
    """``--engine`` sudah dihapus dari permukaan CLI."""
    return _rejects_flag("--engine")


def _terms_flag_is_rejected() -> bool:
    """``--terms`` sudah dihapus dari permukaan CLI."""
    return _rejects_flag("--terms")


def _keep_intermediate_flag_is_rejected() -> bool:
    """``--keep-intermediate`` sudah dihapus dari permukaan CLI."""
    return _rejects_flag("--keep-intermediate")


def _keep_for_deck() -> bool:
    """``--keep`` diterima untuk input deck dan mempertahankan workspace antara."""
    with tempfile.TemporaryDirectory(prefix="cli-contract-") as directory:
        root = Path(directory)
        source = root / "deck.yaml"
        source.write_text(DECK_KEEP_YAML, encoding="utf-8")
        args = build_parser().parse_args(["build", str(source), "--target", "pptx", "--keep"])
        code = _run_build(args)
        retained = tuple(root.glob(".deck-*"))
        return (
            code == 0
            and (root / "deck.pptx").is_file()
            and len(retained) == 1
            and any(retained[0].iterdir())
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
        "CLI-DOCX",
        "CLI-OUT-NOT-DIR",
        "CLI-OUTPUT",
    ),
    budget_ms=None,
    config=(),
    literals=(),
    cases=(
        Case("markdown_uses_docx_engine", _markdown_uses_docx_engine, True),
        Case("engine_flag_is_rejected", _engine_flag_is_rejected, True),
        Case("terms_flag_is_rejected", _terms_flag_is_rejected, True),
        Case("keep_intermediate_flag_is_rejected", _keep_intermediate_flag_is_rejected, True),
        Case("keep_accepts_deck_input", _keep_for_deck, True),
        Case("out_rejects_unsafe_name", _out_for_file, CliError, "CLI-OUT-NOT-DIR"),
        Case("filter_entry_point_resolves", _filter_entry_point, True),
    ),
)
