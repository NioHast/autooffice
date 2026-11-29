#!/usr/bin/env python3
"""Generator dan pemeriksa blok tabel dokumentasi AutoOffice.

Generator menulis ulang isi blok di antara penanda ``<!-- generated: NAMA -->``
dan ``<!-- /generated -->`` pada dokumen target. Sumber setiap blok adalah kode
dan data nyata: parser argparse CLI, konstanta target, kode ``CliError``, skema
konfigurasi front matter, daftar langkah gate, spec template deck, manifest
hash template, baseline deck, pin reference DOCX, dan registry kode error dari
``ERROR_CODES`` atau ``iter_error_codes()``.
Keluaran memakai urutan yang stabil tanpa timestamp atau path absolut.

Pemakaian:
    python tools/quality/gen_docs.py
    python tools/quality/gen_docs.py --check
    python tools/quality/gen_docs.py --print deck-catalog

Mode ``--check`` tidak menulis berkas dan mengembalikan kode keluar 1 bila ada
blok yang hilang, duplikat, atau tidak sinkron. Mode ``--print`` mencetak satu
blok lengkap ke stdout tanpa menulis berkas. Blok baru bersifat opsional sampai
penanda dokumennya ditambahkan; setelah penanda ada, blok ikut diperiksa.
Skrip tidak mengakses jaringan dan tidak memakai dependensi baru.
"""

import argparse
import ast
import hashlib
import importlib.util
import inspect
import json
import re
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

from autooffice.docx.config import schema

if TYPE_CHECKING:
    from autooffice.deck.template.spec import Area, Spec

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATOR_COMMAND = "uv run python tools/quality/gen_docs.py"
AUTOMATIC_ACTIONS = frozenset({"_HelpAction", "_VersionAction"})
CAPTION_MAPPING_KEYS = frozenset({"equation", "figure", "table"})
SHA256_HEX = re.compile(rf"[0-9a-f]{{{hashlib.sha256().digest_size * 2}}}")
CLI_CODE_PREFIX = "CLI-"


@dataclass(frozen=True)
class GeneratedBlock:
    """Satu blok Markdown beserta generator tabelnya.

    ``document`` menunjuk dokumen integrasi. Blok baru memakai
    ``required=False`` sampai penanda dokumennya ditambahkan; blok opsional
    hanya diperiksa bila penandanya sudah ada.
    """

    name: str
    document: str | None
    table: Callable[[], str]
    required: bool = True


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
    for name in ("table_label", "figure_label", "equation_label"):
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


def _deck_spec() -> Spec:
    """Muat spec template deck dari package data."""
    from autooffice.deck.template.spec import default_spec
    from autooffice.errors import AutoOfficeError

    try:
        return default_spec()
    except (AutoOfficeError, OSError, ValueError) as error:
        raise BlockError(f"spec template deck tidak tersedia: {error}") from error


def _area_cell(area: Area) -> str:
    """Render satu area sebagai nama dan koordinat grid atau frame."""
    if area.rect is not None:
        values = ", ".join(f"{value / 914400:.2f}" for value in area.rect)
        return f"`{area.name}` ({values})"
    return f"`{area.name}` ({area.row}, {area.column}, {area.column_span}, {area.row_span})"


def deck_catalog_table(spec: Spec | None = None) -> str:
    """Bangun tabel layout dan slot dari spec template deck."""
    current = spec if spec is not None else _deck_spec()
    layout_rows = [
        (
            f"`{layout.layout_id}`",
            "frame" if layout.frame else str(len(layout.rows)),
            "; ".join(_area_cell(area) for area in layout.areas),
        )
        for layout in current.layouts
    ]
    slot_rows = []
    for name in sorted(current.slots):
        slot = current.slots[name]
        slot_rows.append(
            (
                f"`{name}`",
                _code_list(slot.accepted_kinds),
                "ya" if slot.required else "tidak",
                f"`{slot.min_one}`" if slot.min_one is not None else "-",
            )
        )
    summary = f"Spec versi `{current.version}`, grid `{current.columns}` kolom."
    return "\n\n".join(
        (
            summary,
            "**Layout**",
            _table(
                ("Layout", "Row / frame", "Area (nama, koordinat)"),
                layout_rows,
            ),
            "**Slot**",
            _table(("Slot", "Kind diterima", "Required", "min_one"), slot_rows),
        )
    )


def _sha256(value: object, label: str) -> str:
    """Validasi nilai sha256 heksadesimal lowercase."""
    text = str(value).strip()
    if SHA256_HEX.fullmatch(text) is None:
        raise BlockError(f"{label}: sha256 bukan {SHA256_HEX.pattern}")
    return text


def _template_hashes() -> dict[str, str]:
    """Baca manifest hash template dari package data deck."""
    path = resources.files("autooffice.deck").joinpath(
        "data",
        "templates",
        "templates.sha256",
    )
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise BlockError(f"tidak dapat membaca templates.sha256: {error}") from error
    hashes: dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2:
            raise BlockError(f"templates.sha256:{line_number}: baris tidak valid")
        digest, name = parts
        name = name.lstrip("*").strip()
        if not name:
            raise BlockError(f"templates.sha256:{line_number}: nama artefak kosong")
        if name in hashes:
            raise BlockError(f"templates.sha256:{line_number}: artefak duplikat: {name}")
        hashes[name] = _sha256(digest, f"templates.sha256:{line_number}")
    if not hashes:
        raise BlockError("templates.sha256 tidak memuat artefak")
    return hashes


def _deck_baseline_entries() -> dict[str, Mapping[str, object]]:
    """Baca baseline deck dari docs/dev/deck-baseline.json."""
    path = REPO_ROOT / "docs" / "dev" / "deck-baseline.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise BlockError(f"tidak dapat membaca docs/dev/deck-baseline.json: {error}") from error
    except json.JSONDecodeError as error:
        raise BlockError(f"docs/dev/deck-baseline.json bukan JSON valid: {error}") from error
    if not isinstance(payload, Mapping):
        raise BlockError("docs/dev/deck-baseline.json wajib berupa mapping")
    if "artifacts" not in payload:
        if "demo" in payload:
            raise BlockError(
                'docs/dev/deck-baseline.json memakai bentuk lama dengan kunci "demo"; '
                'migrasikan ke {"artifacts": {"demo": {...}}}'
            )
        raise BlockError("docs/dev/deck-baseline.json.artifacts wajib berupa mapping")
    artifacts = payload["artifacts"]
    if not isinstance(artifacts, Mapping) or not artifacts:
        raise BlockError("docs/dev/deck-baseline.json.artifacts wajib memuat minimal satu entri")
    entries: dict[str, Mapping[str, object]] = {}
    for name, entry in artifacts.items():
        if not isinstance(name, str) or not name:
            raise BlockError("docs/dev/deck-baseline.json memuat nama entri tidak valid")
        if not isinstance(entry, Mapping):
            raise BlockError(f"docs/dev/deck-baseline.json:{name} wajib berupa mapping")
        source = entry.get("source")
        if not isinstance(source, str) or not source:
            raise BlockError(f"docs/dev/deck-baseline.json:{name}.source wajib diisi")
        _sha256(entry.get("sha256"), f"docs/dev/deck-baseline.json:{name}.sha256")
        entries[name] = entry
    return entries


def _reference_pin() -> tuple[str, str]:
    """Ambil path dan pin sha256 reference DOCX dari kontrak package."""
    try:
        from autooffice.docx.contracts.package import REFERENCE, REFERENCE_SHA256
    except ImportError as error:
        raise BlockError(f"pin REFERENCE_SHA256 tidak tersedia: {error}") from error
    try:
        label = REFERENCE.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        label = REFERENCE.name
    return label, _sha256(REFERENCE_SHA256, "REFERENCE_SHA256")


def _template_description(name: str) -> str:
    """Keterangan template diturunkan dari nama artefaknya."""
    match = re.fullmatch(r"template-(.+)\.pptx", name)
    if match is None:
        return "Template deck"
    return f"Template deck tema `{match.group(1)}`"


def _baseline_description(name: str, entry: Mapping[str, object]) -> str:
    """Keterangan baseline dari field JSON, bukan prosa dokumen."""
    parts = [f"Baseline `{name}`: output PPTX dari `{entry['source']}`"]
    slides = entry.get("slides")
    if isinstance(slides, int) and not isinstance(slides, bool):
        parts.append(f"{slides} slide")
    theme = entry.get("theme")
    if isinstance(theme, str) and theme:
        parts.append(f"tema `{theme}`")
    return ", ".join(parts)


def baseline_hashes_table() -> str:
    """Bangun tabel artefak, hash, dan keterangan dari sumber hash nyata."""
    rows: list[tuple[str, str, str]] = []
    reserved: set[str] = set()
    for name, digest in _template_hashes().items():
        if name in reserved:
            raise BlockError(f"artefak hash duplikat: {name}")
        reserved.add(name)
        rows.append((f"`{name}`", f"`{digest}`", _template_description(name)))
    deck_keys: set[tuple[str, str]] = set()
    for name, entry in _deck_baseline_entries().items():
        artifact = str(entry["source"])
        if artifact in reserved:
            raise BlockError(f"artefak hash duplikat: {artifact}")
        theme = str(entry.get("theme", ""))
        key = (artifact, theme)
        if key in deck_keys:
            raise BlockError(f"artefak hash duplikat: {artifact} tema {theme}")
        deck_keys.add(key)
        digest = _sha256(entry["sha256"], f"deck-baseline.json:{name}.sha256")
        rows.append((f"`{artifact}`", f"`{digest}`", _baseline_description(name, entry)))
    reference, reference_digest = _reference_pin()
    if reference in reserved or any(reference == artifact for artifact, _theme in deck_keys):
        raise BlockError(f"artefak hash duplikat: {reference}")
    rows.append(
        (
            f"`{reference}`",
            f"`{reference_digest}`",
            "Pin `REFERENCE_SHA256` kontrak package DOCX",
        )
    )
    rows.sort(key=lambda row: row[0])
    return _table(("Artefak", "sha256", "Keterangan"), rows)


def _cli_parser() -> argparse.ArgumentParser:
    """Bangun parser CLI yang dipakai produk."""
    try:
        from autooffice.cli.main import build_parser
    except ImportError as error:
        raise BlockError(f"parser CLI tidak tersedia: {error}") from error

    return build_parser()


def _command_flags(subparser: argparse.ArgumentParser) -> tuple[str, ...]:
    """Label flag satu perintah dari parser argparse nyata."""
    return tuple(
        _flag_label(action)
        for action in subparser._actions
        if action.option_strings and type(action).__name__ not in AUTOMATIC_ACTIONS
    )


def _cli_exit_codes() -> tuple[int, ...]:
    """Kode keluar dari handler main dan default CliError."""
    try:
        import autooffice.cli.main as cli_main
        from autooffice.cli import CliError
    except ImportError as error:
        raise BlockError(f"handler CLI tidak tersedia: {error}") from error

    default = inspect.signature(CliError).parameters["exit_code"].default
    if isinstance(default, bool) or not isinstance(default, int):
        raise BlockError("default exit_code CliError bukan bilangan bulat")
    path = Path(cli_main.__file__)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeError) as error:
        raise BlockError(f"tidak dapat membaca handler CLI {path.name}: {error}") from error
    codes = {default}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Constant):
            continue
        value = node.value.value
        if isinstance(value, int) and not isinstance(value, bool):
            codes.add(value)
    return tuple(sorted(codes))


def _module_constants(tree: ast.Module) -> dict[str, object]:
    """Konstanta literal tingkat modul untuk resolusi nama sederhana."""
    values: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
        else:
            continue
        if not isinstance(node.value, ast.Constant):
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                values[target.id] = node.value.value
    return values


def _literal_value(node: ast.expr | None, constants: Mapping[str, object]) -> object:
    """Nilai literal dari Constant atau nama konstanta modul."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    return None


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    """Node keyword bernama dari satu pemanggilan."""
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _cli_error_registry() -> tuple[tuple[str, tuple[int, ...], tuple[str, ...]], ...]:
    """Kumpulkan kode dan exit code CliError dari sumber autooffice.cli."""
    try:
        import autooffice.cli as cli_package
        from autooffice.cli import CliError
    except ImportError as error:
        raise BlockError(f"registry CliError tidak tersedia: {error}") from error

    default = inspect.signature(CliError).parameters["exit_code"].default
    if isinstance(default, bool) or not isinstance(default, int):
        raise BlockError("default exit_code CliError bukan bilangan bulat")
    root = Path(cli_package.__file__).resolve().parent
    records: dict[str, tuple[set[int], set[str]]] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeError) as error:
            raise BlockError(f"tidak dapat membaca modul CLI {path.name}: {error}") from error
        constants = _module_constants(tree)
        module = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            code = _literal_value(_keyword(node, "code"), constants)
            if not isinstance(code, str) or not code.startswith(CLI_CODE_PREFIX):
                continue
            exit_value = _literal_value(_keyword(node, "exit_code"), constants)
            if isinstance(exit_value, bool) or not isinstance(exit_value, int):
                exit_value = default
            exits, modules = records.setdefault(code, (set(), set()))
            exits.add(exit_value)
            modules.add(module)
    if not records:
        raise BlockError("registry CliError kosong: tidak ada kode CLI-* di autooffice.cli")
    return tuple(
        (code, tuple(sorted(records[code][0])), tuple(sorted(records[code][1])))
        for code in sorted(records)
    )


def _target_summary() -> str:
    """Ringkas target valid per jenis input dari konstanta target CLI."""
    from autooffice.cli.targets import InputKind, canonical_targets

    parts = []
    for kind, suffix in ((InputKind.MARKDOWN, ".md"), (InputKind.DECK, ".yaml")):
        parts.append(f"{_code_list(canonical_targets(kind))} (`{suffix}`)")
    return "; ".join(parts)


def _command_targets(command: str) -> str:
    """Target valid satu perintah dari konstanta target CLI."""
    from autooffice.cli.targets import DOCTOR_TARGETS

    if command == "doctor":
        return _code_list(DOCTOR_TARGETS)
    if command in {"build", "check"}:
        return _target_summary()
    return "-"


def _command_output(command: str) -> str:
    """Jenis keluaran satu perintah dari perilaku permukaan CLI."""
    if command == "build":
        return "DOCX (`.md`); PPTX atau Slides (`.yaml`)"
    if command == "check":
        return "stdout (tanpa menulis berkas)"
    if command == "doctor":
        return "stdout; JSON dengan `--json`"
    return "-"


def cli_surface_table() -> str:
    """Bangun tabel permukaan perintah dan registry kode CliError."""
    commands = tuple(_command_parsers(_cli_parser()))
    if not commands:
        raise BlockError("parser CLI tidak memuat subperintah")
    exit_codes = _code_list(_cli_exit_codes())
    registry = _cli_error_registry()
    rows = [
        (
            f"`{command}`",
            ", ".join(_command_flags(subparser)) or "-",
            _command_targets(command),
            _command_output(command),
            exit_codes,
        )
        for command, subparser in commands
    ]
    code_rows = [
        (f"`{code}`", _code_list(exits), _code_list(modules)) for code, exits, modules in registry
    ]
    return "\n\n".join(
        (
            "**Permukaan perintah**",
            _table(("Perintah", "Flag", "Target", "Output", "Exit"), rows),
            "**Kode `CliError`**",
            _table(("Kode", "Exit", "Modul"), code_rows),
        )
    )


def _error_codes_module() -> ModuleType:
    """Modul AutoOffice yang menyediakan registry kode error gabungan."""
    try:
        import autooffice.errors as errors
    except ImportError as error:
        raise BlockError(
            f"modul registry ERROR_CODES/iter_error_codes tidak tersedia: {error}"
        ) from error

    return errors


def _error_code_mapping_items(registry: object) -> tuple[tuple[object, object], ...]:
    """Pasangan kode dan entri dari ERROR_CODES berbentuk mapping atau urutan."""
    if isinstance(registry, Mapping):
        return tuple(registry.items())
    if isinstance(registry, (str, bytes)) or not isinstance(registry, Iterable):
        raise BlockError("ERROR_CODES wajib mapping atau urutan entri")
    return tuple((getattr(entry, "code", None), entry) for entry in registry)


def _error_code_iter_items(
    iterator: Callable[[], Iterable[object]],
) -> tuple[tuple[object, object], ...]:
    """Pasangan kode dan keterangan dari hasil iter_error_codes()."""
    items: list[tuple[object, object]] = []
    for entry in iterator():
        if not isinstance(entry, (tuple, list)) or len(entry) < 2:
            raise BlockError("iter_error_codes() wajib menghasilkan pasangan (kode, keterangan)")
        items.append((entry[0], entry[1]))
    return tuple(items)


def _error_code_items(module: ModuleType) -> tuple[tuple[object, object], ...]:
    """Pasangan kode dan entri dari ERROR_CODES atau iter_error_codes()."""
    if hasattr(module, "ERROR_CODES"):
        return _error_code_mapping_items(module.ERROR_CODES)
    iterator = getattr(module, "iter_error_codes", None)
    if not callable(iterator):
        raise BlockError(
            "autooffice.errors tidak menyediakan ERROR_CODES maupun iter_error_codes(); "
            "blok error-codes belum dapat dibuat"
        )
    return _error_code_iter_items(iterator)


def _error_codes_registry() -> tuple[tuple[str, object], ...]:
    """Baca registry dari ERROR_CODES atau iter_error_codes(), lalu validasi."""
    items = _error_code_items(_error_codes_module())
    if not items:
        raise BlockError("registry error kosong: ERROR_CODES/iter_error_codes tanpa entri")
    result: list[tuple[str, object]] = []
    seen: set[str] = set()
    for code, entry in items:
        if not isinstance(code, str) or not code.strip():
            raise BlockError("entri ERROR_CODES/iter_error_codes tanpa kode teks")
        if code in seen:
            raise BlockError(f"ERROR_CODES/iter_error_codes memuat kode duplikat: {code}")
        seen.add(code)
        result.append((code, entry))
    result.sort(key=lambda item: item[0])
    return tuple(result)


def _error_code_description(code: str, entry: object) -> str:
    """Ambil keterangan teks dari satu entri registry error."""
    candidates: tuple[object, ...]
    if isinstance(entry, str):
        candidates = (entry,)
    elif isinstance(entry, Mapping):
        candidates = tuple(entry.get(key) for key in ("description", "message", "meaning"))
    elif isinstance(entry, (tuple, list)) and len(entry) >= 2:
        candidates = (entry[1],)
    else:
        candidates = tuple(
            getattr(entry, key, None) for key in ("description", "message", "meaning")
        )
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.strip():
            return candidate
    raise BlockError(f"entri registry error[{code!r}] tidak memuat keterangan teks")


def error_codes_table() -> str:
    """Bangun tabel kode error dari registry gabungan autooffice.errors."""
    rows = [
        (f"`{code}`", _error_code_description(code, entry))
        for code, entry in _error_codes_registry()
    ]
    return _table(("Kode", "Keterangan"), rows)


BLOCKS: tuple[GeneratedBlock, ...] = (
    GeneratedBlock("cli-flags", "docs/user/cli.md", cli_flags_table),
    GeneratedBlock("config-keys", "docs/user/document-format.md", config_keys_table),
    GeneratedBlock("gate-steps", "docs/dev/quality-gates.md", gate_steps_table),
    GeneratedBlock(
        "deck-catalog",
        "docs/contracts/layout-spec.md",
        deck_catalog_table,
        required=False,
    ),
    GeneratedBlock(
        "baseline-hashes",
        "docs/dev/baseline.md",
        baseline_hashes_table,
        required=False,
    ),
    GeneratedBlock(
        "cli-surface",
        "docs/contracts/cli.md",
        cli_surface_table,
        required=False,
    ),
    GeneratedBlock("error-codes", "docs/dev/error-codes.md", error_codes_table),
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
    document = _block_document(block)
    matches = _block_matches(text, block)
    if len(matches) != 1:
        raise BlockError(
            f"{document}: blok {block.name}: penanda harus tepat satu, ditemukan {len(matches)}"
        )
    match = matches[0]
    return f"{text[: match.start()]}{render_block(block)}{text[match.end() :]}"


def check_block(text: str, block: GeneratedBlock) -> Problem | None:
    """Periksa satu blok dan kembalikan temuan bila ada."""
    document = _block_document(block)
    matches = _block_matches(text, block)
    if not matches:
        return Problem(
            document,
            block.name,
            f"penanda <!-- generated: {block.name} --> tidak ditemukan",
        )
    if len(matches) > 1:
        return Problem(
            document,
            block.name,
            f"penanda ditemukan {len(matches)} kali; harus tepat satu",
        )
    if matches[0].group("body") != f"{block.table()}\n":
        return Problem(
            document,
            block.name,
            f"isi blok tidak sinkron; jalankan {GENERATOR_COMMAND}",
        )
    return None


def _block_document(block: GeneratedBlock) -> str:
    """Nama dokumen integrasi yang wajib tersedia untuk blok aktif."""
    if block.document is None:
        raise BlockError(f"blok {block.name} tidak memiliki dokumen integrasi")
    return block.document


def _resolved_blocks(root: Path) -> tuple[tuple[GeneratedBlock, str | None], ...]:
    """Blok yang diperiksa: wajib selalu, opsional hanya bila penandanya ada."""
    root = root.resolve()
    resolved: list[tuple[GeneratedBlock, str | None]] = []
    for block in BLOCKS:
        if block.document is None:
            continue
        path = root / block.document
        if not path.is_file():
            if block.required:
                resolved.append((block, None))
            continue
        text = path.read_text(encoding="utf-8")
        if not block.required and not _block_matches(text, block):
            continue
        resolved.append((block, text))
    return tuple(resolved)


def check_documents(root: Path = REPO_ROOT) -> tuple[Problem, ...]:
    """Periksa semua blok generated yang sudah diintegrasikan."""
    problems: list[Problem] = []
    for block, text in _resolved_blocks(root):
        document = _block_document(block)
        if text is None:
            problems.append(Problem(document, block.name, "berkas tidak ditemukan"))
            continue
        try:
            problem = check_block(text, block)
        except BlockError as error:
            problems.append(Problem(document, block.name, str(error)))
            continue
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
    for block, text in _resolved_blocks(root):
        document = _block_document(block)
        if text is None:
            raise BlockError(f"{document}: berkas tidak ditemukan")
        path = root / document
        updated = apply_block(text, block)
        if updated == text:
            continue
        pending.append((path, updated))
        changed.append(f"{document} ({block.name})")
    for path, updated in pending:
        _write_text(path, updated)
    return tuple(changed)


def build_argument_parser() -> argparse.ArgumentParser:
    """Bangun parser perintah generator dokumentasi."""
    parser = argparse.ArgumentParser(
        prog="gen_docs.py",
        description="Tulis ulang atau periksa blok tabel dokumentasi dari sumber kode.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="periksa tanpa menulis berkas")
    mode.add_argument(
        "--print",
        dest="print_block",
        metavar="NAMA",
        help="cetak satu blok generated ke stdout tanpa menulis berkas",
    )
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="akar repo yang memuat docs/")
    return parser


def _print_block(name: str) -> int:
    """Cetak satu blok generated ke stdout tanpa menyentuh dokumen."""
    block = next((item for item in BLOCKS if item.name == name), None)
    if block is None:
        choices = ", ".join(item.name for item in BLOCKS)
        print(f"[ERROR] blok tidak dikenal: {name}; pilihan: {choices}", file=sys.stderr)
        return 1
    try:
        print(render_block(block))
    except BlockError as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Jalankan generator, pemeriksa, atau pencetak blok dan kembalikan kode keluar."""
    args = build_argument_parser().parse_args(argv)
    if args.print_block is not None:
        return _print_block(args.print_block)
    if args.check:
        try:
            targets = _resolved_blocks(args.root)
            problems = check_documents(args.root)
        except BlockError as error:
            print(f"[ERROR] {error}", file=sys.stderr)
            return 1
        if not problems:
            print(f"Blok generated sinkron: {len(targets)}")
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
