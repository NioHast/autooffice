#!/usr/bin/env python3
"""Pemeriksa teks tampilan yang di-hardcode pada engine docx_next.

Checker memindai string literal Python pada tiga direktori engine:
``src/autooffice/docx_next/filter``, ``engine``, dan ``package``. Literal
dianggap teks tampilan bila memuat kata label dokumen Indonesia yang dikenali
(``Tabel``, ``Gambar``, ``Lampiran``, ``Persamaan``, ``Pustaka``, ``Daftar``,
``DAFTAR``) atau rangkaian minimal dua kata huruf kapital, misalnya
``DAFTAR TABEL``.

Docstring selalu dilewati karena menjelaskan perilaku, bukan menulis tampilan.
Literal yang menjadi argumen ``re.compile``, ``re.match``, atau
``re.fullmatch`` juga dilewati karena pola regex bukan teks tampilan. Literal
XML/OpenXML, nama style atau identifier CamelCase, instruksi field, dan string
format dikecualikan. Komentar tidak pernah diperiksa karena tidak masuk AST.
Pengecualian lain dapat diberikan lewat allowlist eksplisit
``(path, literal, alasan)`` di :data:`ALLOWLIST` atau komentar ``# display-ok``
pada baris literal.

Pemakaian:
    python tools/quality/check_no_display_literals.py
    python tools/quality/check_no_display_literals.py --json
    python tools/quality/check_no_display_literals.py /path/ke/akar-repo

Kode keluar 0 bila bersih, 1 bila ada pelanggaran, dan 2 bila akar repo atau
direktori target tidak ditemukan.
"""

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

TARGET_RELATIVE = Path("src") / "autooffice" / "docx_next"
SCAN_DIRECTORIES: tuple[str, ...] = ("filter", "engine", "package")
PATTERN_FUNCTIONS: frozenset[str] = frozenset({"compile", "fullmatch", "match"})
PATTERN_MODULE = "re"
DOCSTRING_PARENTS = (
    ast.Module,
    ast.ClassDef,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
)

DISPLAY_WORDS: tuple[str, ...] = (
    "Tabel",
    "Gambar",
    "Lampiran",
    "Persamaan",
    "Pustaka",
    "Daftar",
    "DAFTAR",
)

DISPLAY_WORD_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(word) for word in DISPLAY_WORDS) + r")"
    r"(?![A-Za-z0-9_])"
)
UPPERCASE_SEQUENCE_PATTERN = re.compile(r"(?<![A-Za-z0-9_])(?:[A-Z]+[ \t]+)+[A-Z]+(?![A-Za-z0-9_])")
CAMEL_CASE_PATTERN = re.compile(r"[A-Z][A-Za-z0-9]*(?:[A-Z][a-z0-9]+)+")
FIELD_INSTRUCTION_PATTERN = re.compile(r"^(?:TOC|SEQ|TC|PAGE)(?=\s|\\|$)")
ALLOW_MARKER_PATTERN = re.compile(r"#\s*display-ok\b")


class UnreadableFileError(Exception):
    """Berkas target tidak dapat dibaca atau diparse."""


@dataclass(frozen=True)
class Allowance:
    """Satu pengecualian eksplisit untuk path dan literal tertentu."""

    path: str
    literal: str
    reason: str


# Allowlist sengaja kosong. Isi hanya bila literal tampilan memang harus berada
# di engine dan alasan kontraknya jelas.
ALLOWLIST: tuple[Allowance, ...] = ()


@dataclass(frozen=True)
class Violation:
    """Satu literal teks tampilan yang ditemukan."""

    file: str
    line: int
    literal: str
    matched: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {_one_line(self.literal)}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemindaian."""

    file_count: int = 0
    violations: tuple[Violation, ...] = ()

    @property
    def findings(self) -> tuple[Violation, ...]:
        """Alias nama temuan agar konsisten dengan checker lain."""
        return self.violations


def _one_line(value: str) -> str:
    """Lipat baris baru agar satu temuan tetap satu baris keluaran."""
    return value.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")


def _resolve_root(root: str | Path) -> Path:
    """Kembalikan path akar absolut; path relatif dihitung dari cwd."""
    path = Path(root)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def _target_directory(root: Path) -> Path:
    """Pilih direktori engine: root repo, direktori docx_next, atau root langsung."""
    for candidate in (root / TARGET_RELATIVE, root / "docx_next"):
        if candidate.is_dir():
            return candidate
    if root.name == "docx_next" or any(root.glob("*.py")):
        return root
    return root / TARGET_RELATIVE


def _collect_files(root: Path) -> tuple[list[Path], Path, Path]:
    """Kumpulkan berkas Python target, direktori dasar, dan direktori target."""
    if root.is_file():
        if root.suffix != ".py":
            raise FileNotFoundError(str(root))
        return [root], root.parent, root.parent
    target = _target_directory(root)
    if not target.is_dir():
        raise FileNotFoundError(str(root))
    if target.name in SCAN_DIRECTORIES:
        files = sorted(target.rglob("*.py"), key=lambda item: item.as_posix())
        return files, root, target
    files = sorted(
        (path for name in SCAN_DIRECTORIES for path in (target / name).rglob("*.py")),
        key=lambda item: item.as_posix(),
    )
    return files, root, target


def _display_name(path: Path, base: Path) -> str:
    """Path relatif terhadap akar pemindaian, atau absolut bila di luar akar."""
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()


def _path_keys(path: Path, base: Path, target: Path) -> frozenset[str]:
    """Semua bentuk path yang boleh dipakai pada allowlist."""
    keys = {path.as_posix(), _display_name(path, base)}
    for parent in (base, target):
        try:
            keys.add(path.relative_to(parent).as_posix())
        except ValueError:
            continue
    return frozenset(keys)


def _allowance_parts(entry: Allowance | tuple[str, str, str]) -> tuple[str, str]:
    """Ambil path dan literal dari Allowance atau tuple tiga elemen."""
    if isinstance(entry, Allowance):
        return entry.path, entry.literal
    path, literal, _reason = entry
    return path, literal


def _is_allowed(
    entry: Allowance | tuple[str, str, str],
    keys: frozenset[str],
    literal: str,
) -> bool:
    """True bila entry allowlist cocok dengan path dan literal persis."""
    path, allowed_literal = _allowance_parts(entry)
    return allowed_literal == literal and Path(path).as_posix() in keys


def _allowed_lines(text: str) -> frozenset[int]:
    """Baris yang memuat komentar ``# display-ok``."""
    result: set[int] = set()
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type == tokenize.COMMENT and ALLOW_MARKER_PATTERN.search(token.string):
                result.add(token.start[0])
    except IndentationError, tokenize.TokenError:
        return frozenset()
    return frozenset(result)


def _joined_string_parts(tree: ast.AST) -> frozenset[int]:
    """Id node Constant yang merupakan bagian dari f-string atau format string."""
    result: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.JoinedStr):
            continue
        result.update(id(child) for child in ast.walk(node) if isinstance(child, ast.Constant))
    return frozenset(result)


def _docstring_ids(tree: ast.AST) -> frozenset[int]:
    """Id node Constant yang menjadi docstring modul, kelas, atau fungsi."""
    result: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, DOCSTRING_PARENTS) or not node.body:
            continue
        first = node.body[0]
        if not isinstance(first, ast.Expr):
            continue
        value = first.value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            result.add(id(value))
    return frozenset(result)


def _regex_argument_ids(tree: ast.AST) -> frozenset[int]:
    """Id node argumen literal milik ``re.compile``, ``re.match``, ``re.fullmatch``."""
    result: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        target = node.func
        if not isinstance(target, ast.Attribute):
            continue
        if target.attr not in PATTERN_FUNCTIONS:
            continue
        if not isinstance(target.value, ast.Name) or target.value.id != PATTERN_MODULE:
            continue
        result.update(id(argument) for argument in node.args)
    return frozenset(result)


def _is_ignored_literal(value: str) -> bool:
    """True untuk literal yang bukan teks tampilan menurut aturan checker."""
    if "<" in value:
        return True
    if "{" in value or "}" in value:
        return True
    stripped = value.strip()
    if not stripped:
        return True
    if CAMEL_CASE_PATTERN.fullmatch(stripped):
        return True
    return bool(FIELD_INSTRUCTION_PATTERN.match(stripped))


def _display_text(value: str) -> str | None:
    """Kembalikan teks tampilan pertama yang cocok, atau None."""
    matches = [
        match
        for pattern in (DISPLAY_WORD_PATTERN, UPPERCASE_SEQUENCE_PATTERN)
        if (match := pattern.search(value)) is not None
    ]
    if not matches:
        return None
    first = min(matches, key=lambda match: (match.start(), -len(match.group(0))))
    return first.group(0)


def _scan_source(
    source: str,
    display: str,
    keys: frozenset[str],
    allowlist: Sequence[Allowance | tuple[str, str, str]],
) -> list[Violation]:
    """Periksa satu sumber Python dan kembalikan pelanggaran literal."""
    tree = ast.parse(source, filename=display)
    allowed_lines = _allowed_lines(source)
    ignored = _joined_string_parts(tree) | _docstring_ids(tree) | _regex_argument_ids(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if id(node) in ignored:
            continue
        line = node.lineno
        end_line = node.end_lineno or line
        if allowed_lines.intersection({line, end_line}):
            continue
        if _is_ignored_literal(node.value):
            continue
        matched = _display_text(node.value)
        if matched is None:
            continue
        if any(_is_allowed(entry, keys, node.value) for entry in allowlist):
            continue
        violations.append(Violation(display, line, node.value, matched))
    return violations


def _read_source(path: Path, display: str) -> str:
    """Baca berkas UTF-8; kegagalan IO dilaporkan sebagai berkas tidak terbaca."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UnreadableFileError(f"{display}: {exc.__class__.__name__}") from exc


def check(
    root: str | Path | None = None,
    allowlist: Sequence[Allowance | tuple[str, str, str]] | None = None,
) -> Result:
    """Pindai target dan kembalikan seluruh pelanggaran secara deterministik."""
    root_path = _resolve_root(Path.cwd() if root is None else root)
    if not root_path.exists():
        raise FileNotFoundError(str(root))
    files, base, target = _collect_files(root_path)
    entries = tuple(ALLOWLIST if allowlist is None else allowlist)
    violations: list[Violation] = []
    seen: set[tuple[str, int, str]] = set()
    for path in files:
        display = _display_name(path, base)
        source = _read_source(path, display)
        try:
            found = _scan_source(source, display, _path_keys(path, base, target), entries)
        except SyntaxError as exc:
            raise UnreadableFileError(f"{display}:{exc.lineno}: {exc.msg}") from exc
        for item in found:
            key = (item.file, item.line, item.literal)
            if key in seen:
                continue
            seen.add(key)
            violations.append(item)
    violations.sort(key=lambda item: (item.file, item.line, item.literal))
    return Result(file_count=len(files), violations=tuple(violations))


def render_json(result: Result) -> str:
    """Render hasil sebagai JSON yang stabil dan mudah dibaca mesin."""
    payload = {
        "files": result.file_count,
        "findings": len(result.violations),
        "violations": [
            {
                "file": item.file,
                "line": item.line,
                "literal": item.literal,
                "matched": item.matched,
            }
            for item in result.violations
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser CLI tanpa menjalankan pemeriksaan."""
    parser = argparse.ArgumentParser(
        prog="check_no_display_literals.py",
        description=(
            "Periksa literal teks dokumen yang di-hardcode pada engine src/autooffice/docx_next."
        ),
    )
    parser.add_argument(
        "root",
        nargs="?",
        type=Path,
        default=None,
        help="akar repo atau direktori docx_next; default direktori kerja",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="cetak hasil dalam JSON",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = check(args.root)
    except FileNotFoundError as exc:
        print(f"akar tidak ditemukan: {exc}", file=sys.stderr)
        return 2
    except UnreadableFileError as exc:
        print(f"berkas tidak dapat diperiksa: {exc}", file=sys.stderr)
        return 2
    if args.json_output:
        print(render_json(result))
    else:
        for item in result.violations:
            print(item)
    return 1 if result.violations else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
