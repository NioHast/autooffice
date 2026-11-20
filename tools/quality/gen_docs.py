#!/usr/bin/env python3
"""Generator dan pemeriksa blok tabel dokumentasi AutoOffice.

Generator menulis ulang isi blok di antara penanda ``<!-- generated: NAMA -->``
dan ``<!-- /generated -->`` pada dokumen target. Sumber setiap blok adalah kode
nyata: parser argparse CLI, skema konfigurasi front matter, dan daftar langkah
gate. Keluaran memakai urutan yang stabil tanpa timestamp atau path absolut.

Pemakaian:
    python tools/quality/gen_docs.py
    python tools/quality/gen_docs.py --check

Mode ``--check`` tidak menulis berkas dan mengembalikan kode keluar 1 bila ada
blok yang hilang, duplikat, atau tidak sinkron. Skrip tidak mengakses jaringan
dan tidak memakai dependensi baru.
"""

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from autooffice.docx.config import schema

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATOR_COMMAND = "uv run python tools/quality/gen_docs.py"
AUTOMATIC_ACTIONS = frozenset({"_HelpAction", "_VersionAction"})
CAPTION_MAPPING_KEYS = frozenset({"figure", "table"})


@dataclass(frozen=True)
class GeneratedBlock:
    """Satu blok Markdown beserta generator tabelnya."""

    name: str
    document: str
    table: Callable[[], str]


class BlockError(Exception):
    """Blok generated tidak dapat ditulis karena penanda atau berkasnya salah."""


@dataclass(frozen=True)
class Problem:
    """Satu blok yang hilang atau tidak sinkron."""

    document: str
    block: str
    detail: str

    def __str__(self) -> str:
        return f"{self.document}: blok {self.block}: {self.detail}"


def _md_cell(value: object) -> str:
    """Rapikan satu sel tabel agar tidak merusak pemisah kolom."""
    return " ".join(str(value).split()).replace("|", r"\|")


def _table(header: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> str:
    """Susun tabel Markdown deterministik dari header dan baris."""
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend("| " + " | ".join(_md_cell(cell) for cell in row) + " |" for row in rows)
    return "\n".join(lines)


def _code_list(values: Iterable[object]) -> str:
    """Tulis daftar nilai sebagai sel berisi inline code."""
    return ", ".join(f"`{value}`" for value in values)


def _flag_label(action: argparse.Action) -> str:
    """Render opsi dan metavar seperti tampilan bantuan argparse."""
    option = action.option_strings[-1]
    if action.nargs == 0:
        return f"`{option}`"
    metavar = action.metavar or action.dest.upper()
    if isinstance(metavar, tuple):
        metavar = " ".join(str(item) for item in metavar)
    return f"`{option} {metavar}`"


def _command_parsers(
    parser: argparse.ArgumentParser,
) -> Iterable[tuple[str, argparse.ArgumentParser]]:
    """Hasilkan pasangan nama perintah dan subparser-nya."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            yield from action.choices.items()


def cli_flags_table() -> str:
    """Bangun tabel flag dari parser argparse CLI."""
    from autooffice.cli.main import build_parser as build_cli_parser

    rows: list[tuple[str, ...]] = []
    for command, subparser in _command_parsers(build_cli_parser()):
        for action in subparser._actions:
            if not action.option_strings or type(action).__name__ in AUTOMATIC_ACTIONS:
                continue
            rows.append((f"`{command}`", _flag_label(action), action.help or "-"))
    return _table(("Perintah", "Flag", "Arti"), rows)


def _caption_subkeys() -> list[str]:
    """Daftar subkunci caption, termasuk label di dalam mapping."""
    keys: list[str] = []
    for key in sorted(schema.CAPTION_KEYS):
        if key in CAPTION_MAPPING_KEYS:
            keys.extend(f"{key}.{label}" for label in sorted(schema.CAPTION_KIND_KEYS))
        else:
            keys.append(key)
    return keys


def _config_values(key: str) -> str:
    """Nilai yang diterima satu kunci konfigurasi."""
    if key == "captions":
        return _code_list(_caption_subkeys())
    if key == "titles":
        return _code_list(sorted(schema.TITLE_KEYS))
    if key == "heading_numbering":
        return _code_list(schema.HEADING_NUMBERING_VALUES)
    if key == "toc":
        return "boolean"
    return "teks"


def _yaml_scalar(value: object) -> str:
    """Render skalar YAML sederhana untuk kolom default."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "-"
    return str(value)


def _caption_default() -> str:
    """Default CaptionConfig sebagai pasangan kunci dan nilai."""
    default = schema.CaptionConfig()
    parts = [f"`enabled: {_yaml_scalar(default.enabled)}`"]
    for name in ("table_label", "figure_label"):
        value = getattr(default, name)
        if value is not None:
            parts.append(f"`{name.replace('_', '.')}: {value}`")
    parts.append(f"`separator: {json.dumps(default.separator)}`")
    return ", ".join(parts)


def _titles_default() -> str:
    """Default TitleConfig; tanda hubung bila semua nilai kosong."""
    default = schema.TitleConfig()
    values = [
        f"`{key}: {getattr(default, key)}`"
        for key in sorted(schema.TITLE_KEYS)
        if getattr(default, key) is not None
    ]
    return ", ".join(values) or "-"


def _effective_defaults() -> dict[str, str]:
    """Default efektif dari konstanta engine, bukan salinan di generator."""
    from autooffice.docx.config.resolve import DEFAULT_FORMAT
    from autooffice.docx.engine.assets import DEFAULT_BIBLIOGRAPHY, DEFAULT_CSL
    from autooffice.docx.engine.pipeline import DEFAULT_GLOSSARY

    return {
        "bibliography": DEFAULT_BIBLIOGRAPHY,
        "csl": DEFAULT_CSL,
        "format": DEFAULT_FORMAT,
        "glossary": DEFAULT_GLOSSARY,
    }


def _config_default(key: str, effective: Mapping[str, str]) -> str:
    """Default satu kunci: konstanta engine atau dataclass skema."""
    if key in effective:
        return f"`{effective[key]}`"
    if key == "captions":
        return _caption_default()
    if key == "titles":
        return _titles_default()
    if key == "heading_numbering":
        return f"`{schema.DocumentConfig().heading_numbering}`"
    if key == "toc":
        return f"`{_yaml_scalar(schema.DocumentConfig().toc)}`"
    return "-"


def config_keys_table() -> str:
    """Bangun tabel kunci konfigurasi dari skema dan konstanta default engine."""
    effective = _effective_defaults()
    rows: list[tuple[str, ...]] = []
    for key in sorted(schema.CONFIG_KEYS):
        rows.append((f"`{key}`", _config_values(key), _config_default(key, effective)))
    for key in sorted(schema.METADATA_KEYS):
        rows.append((f"`{key}`", _config_values(key), _config_default(key, effective)))
    return _table(("Kunci", "Subkunci atau nilai", "Default"), rows)


def _load_gate() -> ModuleType:
    """Muat modul gate dari path tanpa mengubah sys.path."""
    path = REPO_ROOT / "tools" / "quality" / "gate.py"
    spec = importlib.util.spec_from_file_location("autooffice_quality_gate", path)
    if spec is None or spec.loader is None:
        raise BlockError(f"tidak dapat memuat modul gate: {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gate_steps_table() -> str:
    """Bangun tabel langkah gate dari daftar langkah kanonik."""
    gate = _load_gate()
    rows = [
        (f"`{step.name}`", f"`{gate.format_command(step)}`", step.description)
        for step in gate.build_steps()
    ]
    return _table(("Nama", "Perintah", "Tujuan"), rows)


BLOCKS: tuple[GeneratedBlock, ...] = (
    GeneratedBlock("cli-flags", "docs/user/cli.md", cli_flags_table),
    GeneratedBlock("config-keys", "docs/user/document-format.md", config_keys_table),
    GeneratedBlock("gate-steps", "docs/dev/quality-gates.md", gate_steps_table),
)


def _block_pattern(name: str) -> re.Pattern[str]:
    """Pola penanda blok untuk satu nama generator."""
    return re.compile(
        rf"^<!-- generated: {re.escape(name)} -->\n(?P<body>.*?)^<!-- /generated -->$",
        re.MULTILINE | re.DOTALL,
    )


def _block_matches(text: str, block: GeneratedBlock) -> list[re.Match[str]]:
    """Semua kemunculan penanda satu blok dalam teks."""
    return list(_block_pattern(block.name).finditer(text))


def render_block(block: GeneratedBlock) -> str:
    """Render penanda pembuka, tabel, dan penanda penutup."""
    return f"<!-- generated: {block.name} -->\n{block.table()}\n<!-- /generated -->"


def apply_block(text: str, block: GeneratedBlock) -> str:
    """Ganti isi satu blok dengan tabel hasil generator."""
    matches = _block_matches(text, block)
    if len(matches) != 1:
        raise BlockError(
            f"{block.document}: blok {block.name}: "
            f"penanda harus tepat satu, ditemukan {len(matches)}"
        )
    match = matches[0]
    return f"{text[: match.start()]}{render_block(block)}{text[match.end() :]}"


def check_block(text: str, block: GeneratedBlock) -> Problem | None:
    """Periksa satu blok dan kembalikan temuan bila ada."""
    matches = _block_matches(text, block)
    if not matches:
        return Problem(
            block.document,
            block.name,
            f"penanda <!-- generated: {block.name} --> tidak ditemukan",
        )
    if len(matches) > 1:
        return Problem(
            block.document,
            block.name,
            f"penanda ditemukan {len(matches)} kali; harus tepat satu",
        )
    if matches[0].group("body") != f"{block.table()}\n":
        return Problem(
            block.document,
            block.name,
            f"isi blok tidak sinkron; jalankan {GENERATOR_COMMAND}",
        )
    return None


def check_documents(root: Path = REPO_ROOT) -> tuple[Problem, ...]:
    """Periksa semua blok generated di bawah akar repo."""
    root = root.resolve()
    problems: list[Problem] = []
    for block in BLOCKS:
        path = root / block.document
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            problems.append(Problem(block.document, block.name, "berkas tidak ditemukan"))
            continue
        problem = check_block(text, block)
        if problem is not None:
            problems.append(problem)
    return tuple(problems)


def _write_text(path: Path, text: str) -> None:
    """Tulis teks dengan gaya akhir baris berkas asli."""
    newline = "\r\n" if b"\r\n" in path.read_bytes() else "\n"
    path.write_text(text, encoding="utf-8", newline=newline)


def write_documents(root: Path = REPO_ROOT) -> tuple[str, ...]:
    """Validasi semua blok, lalu tulis yang berubah dan kembalikan daftar berkasnya."""
    root = root.resolve()
    pending: list[tuple[Path, str]] = []
    changed: list[str] = []
    for block in BLOCKS:
        path = root / block.document
        if not path.is_file():
            raise BlockError(f"{block.document}: berkas tidak ditemukan")
        text = path.read_text(encoding="utf-8")
        updated = apply_block(text, block)
        if updated == text:
            continue
        pending.append((path, updated))
        changed.append(f"{block.document} ({block.name})")
    for path, updated in pending:
        _write_text(path, updated)
    return tuple(changed)


def build_argument_parser() -> argparse.ArgumentParser:
    """Bangun parser perintah generator dokumentasi."""
    parser = argparse.ArgumentParser(
        prog="gen_docs.py",
        description="Tulis ulang atau periksa blok tabel dokumentasi dari sumber kode.",
    )
    parser.add_argument("--check", action="store_true", help="periksa tanpa menulis berkas")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="akar repo yang memuat docs/")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Jalankan generator atau pemeriksa dan kembalikan kode keluar."""
    args = build_argument_parser().parse_args(argv)
    if args.check:
        problems = check_documents(args.root)
        if not problems:
            print(f"Blok generated sinkron: {len(BLOCKS)}")
            return 0
        print(f"Blok generated tidak sinkron: {len(problems)}")
        for problem in problems:
            print(f"- {problem}")
        return 1
    try:
        changed = write_documents(args.root)
    except BlockError as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
    if not changed:
        print("Tidak ada blok generated yang berubah.")
        return 0
    for item in changed:
        print(f"diperbarui: {item}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
