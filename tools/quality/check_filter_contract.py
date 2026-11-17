#!/usr/bin/env python3
"""Pemeriksa batas modul filter DOCX generasi baru AutoOffice.

Checker memindai AST berkas Python di ``src/autooffice/docx_next/filter`` dan
menolak penulisan ke stdout, impor proses atau jaringan, penulisan berkas, dan
impor paket DOCX lama. Modul ``__main__.py`` dikecualikan dari aturan stdout
karena menjadi entry point filter. Bila direktori filter belum ada, checker
keluar 0 dengan pesan "belum ada modul filter" agar gate tidak gagal sebelum
modul dibuat.

Pemakaian:
    python tools/quality/check_filter_contract.py [akar-repo]
    python tools/quality/check_filter_contract.py --json

Kode keluar 0 bila bersih, 1 bila ada pelanggaran, dan 2 bila akar repo tidak
ditemukan. Skrip tidak mengakses jaringan dan tidak menulis berkas.
"""

import argparse
import ast
import json
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FILTER_DIRECTORY = Path("src/autooffice/docx_next/filter")
MAIN_MODULE = "__main__.py"
OLD_PACKAGE = "autooffice.docx"
STREAM_NAMES = frozenset(
    {
        "sys.__stdin__",
        "sys.__stdout__",
        "sys.stdin",
        "sys.stdout",
    }
)
FORBIDDEN_IMPORT_ROOTS = frozenset({"http", "requests", "socket", "subprocess", "urllib"})
BUILTIN_OPEN_NAMES = frozenset({"open", "builtins.open", "codecs.open", "io.open"})
WRITE_METHOD_PREFIX = "write_"
WRITE_MODE_CHARACTERS = frozenset("wax+")
FILE_WRITE_CALLS = frozenset(
    {
        "os.makedirs",
        "os.mkdir",
        "os.remove",
        "os.rename",
        "os.replace",
        "os.rmdir",
        "os.unlink",
        "shutil.copy",
        "shutil.copy2",
        "shutil.copyfile",
        "shutil.copytree",
        "shutil.move",
        "shutil.rmtree",
    }
)


@dataclass(frozen=True)
class Violation:
    """Satu pelanggaran kontrak dengan lokasi dan jenisnya."""

    file: str
    line: int
    kind: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: [{self.kind}] {self.message}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemindaian modul filter."""

    directory_exists: bool = True
    file_count: int = 0
    violations: tuple[Violation, ...] = ()


def _python_files(directory: Path) -> list[Path]:
    """Kumpulkan berkas Python secara deterministik dan tanpa duplikasi."""
    return sorted(
        (path for path in directory.rglob("*.py") if path.is_file()),
        key=lambda path: path.as_posix(),
    )


def _import_targets(node: ast.Import | ast.ImportFrom) -> Iterator[str]:
    """Hasilkan nama modul absolut yang diimpor satu pernyataan import."""
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield alias.name
        return
    if node.level:
        return
    module = node.module or ""
    if module:
        yield module
    for alias in node.names:
        if alias.name == "*":
            continue
        yield f"{module}.{alias.name}" if module else alias.name


def _collect_aliases(tree: ast.Module) -> dict[str, str]:
    """Peta nama lokal ke nama modul atau atribut absolut."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    root = alias.name.split(".", 1)[0]
                    aliases[root] = root
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return aliases


def _resolve_name(node: ast.AST, aliases: dict[str, str]) -> str | None:
    """Ubah Name atau Attribute menjadi nama absolut bila dapat dilacak."""
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _resolve_name(node.value, aliases)
        if base is None:
            return None
        return f"{base}.{node.attr}"
    return None


def _check_imports(node: ast.Import | ast.ImportFrom, display: str) -> list[Violation]:
    """Tolak impor proses, jaringan, shutil, dan paket DOCX lama."""
    targets = tuple(_import_targets(node))
    roots = {target.split(".", 1)[0] for target in targets}
    violations: list[Violation] = []
    forbidden = sorted(roots & FORBIDDEN_IMPORT_ROOTS)
    if forbidden:
        violations.append(
            Violation(
                display,
                node.lineno,
                "import",
                f"impor {', '.join(forbidden)} dilarang di modul filter",
            )
        )
    if "shutil" in roots:
        violations.append(
            Violation(
                display,
                node.lineno,
                "file-write",
                "impor shutil dilarang karena menulis atau memindahkan berkas",
            )
        )
    if any(target == OLD_PACKAGE or target.startswith(f"{OLD_PACKAGE}.") for target in targets):
        violations.append(
            Violation(
                display,
                node.lineno,
                "legacy-import",
                f"impor {OLD_PACKAGE}.* dilarang di modul filter",
            )
        )
    return violations


def _check_stdout(tree: ast.Module, display: str) -> list[Violation]:
    """Tolak print dan akses sys.stdin/sys.stdout di luar entry point."""
    aliases = _collect_aliases(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _resolve_name(node.func, aliases)
            if name in {"print", "builtins.print"}:
                violations.append(
                    Violation(display, node.lineno, "stdout", "print menulis ke stdout")
                )
        elif isinstance(node, ast.Attribute):
            if _resolve_name(node, aliases) in STREAM_NAMES:
                violations.append(
                    Violation(
                        display,
                        node.lineno,
                        "stdout",
                        "akses sys.stdin/sys.stdout hanya boleh di __main__.py",
                    )
                )
        elif (
            isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and _resolve_name(node, aliases) in STREAM_NAMES
        ):
            violations.append(
                Violation(
                    display,
                    node.lineno,
                    "stdout",
                    "akses sys.stdin/sys.stdout hanya boleh di __main__.py",
                )
            )
    return violations


def _open_mode(node: ast.Call, aliases: dict[str, str]) -> str | None:
    """Kembalikan mode tulis literal dari pemanggilan open, atau None."""
    name = _resolve_name(node.func, aliases)
    if name in BUILTIN_OPEN_NAMES:
        position = 1
    elif isinstance(node.func, ast.Attribute) and node.func.attr == "open":
        position = 0
    else:
        return None
    mode_node: ast.expr | None = node.args[position] if len(node.args) > position else None
    for keyword in node.keywords:
        if keyword.arg == "mode":
            mode_node = keyword.value
    if not isinstance(mode_node, ast.Constant) or not isinstance(mode_node.value, str):
        return None
    mode = mode_node.value
    if any(character in WRITE_MODE_CHARACTERS for character in mode):
        return mode
    return None


def _check_file_writes(tree: ast.Module, display: str) -> list[Violation]:
    """Tolak open mode tulis, metode Path.write_*, dan fungsi penulis berkas."""
    aliases = _collect_aliases(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        mode = _open_mode(node, aliases)
        if mode is not None:
            violations.append(
                Violation(
                    display,
                    node.lineno,
                    "file-write",
                    f"open mode tulis dilarang: {mode!r}",
                )
            )
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr.startswith(WRITE_METHOD_PREFIX):
            violations.append(
                Violation(
                    display,
                    node.lineno,
                    "file-write",
                    f"{node.func.attr} menulis berkas",
                )
            )
            continue
        name = _resolve_name(node.func, aliases)
        if name in FILE_WRITE_CALLS:
            violations.append(
                Violation(
                    display,
                    node.lineno,
                    "file-write",
                    f"{name} menulis atau memindahkan berkas",
                )
            )
    return violations


def _scan_file(path: Path, display: str, is_main: bool) -> list[Violation]:
    """Pindai satu berkas dan kembalikan seluruh pelanggaran kontrak."""
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [Violation(display, 0, "unreadable", f"berkas tidak dapat dibaca: {exc}")]
    try:
        tree = ast.parse(source, filename=display)
    except SyntaxError as exc:
        return [
            Violation(
                display,
                exc.lineno or 0,
                "unreadable",
                f"berkas tidak dapat diparse: {exc.msg}",
            )
        ]
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            violations.extend(_check_imports(node, display))
    if not is_main:
        violations.extend(_check_stdout(tree, display))
    violations.extend(_check_file_writes(tree, display))
    return violations


def check(root: Path = REPO_ROOT) -> Result:
    """Pindai direktori filter di bawah akar repo dan kembalikan temuan."""
    root = root.resolve()
    directory = root / FILTER_DIRECTORY
    if not directory.is_dir():
        return Result(directory_exists=False)
    paths = _python_files(directory)
    violations: list[Violation] = []
    for path in paths:
        display = path.relative_to(root).as_posix()
        is_main = path.parent == directory and path.name == MAIN_MODULE
        violations.extend(_scan_file(path, display, is_main))
    unique: dict[tuple[str, int, str], Violation] = {}
    for item in violations:
        unique.setdefault((item.file, item.line, item.kind), item)
    ordered = tuple(sorted(unique.values(), key=lambda item: (item.file, item.line, item.kind)))
    return Result(directory_exists=True, file_count=len(paths), violations=ordered)


def _payload(result: Result) -> dict[str, object]:
    """Susun hasil checker sebagai objek JSON."""
    payload: dict[str, object] = {
        "directory": FILTER_DIRECTORY.as_posix(),
        "exists": result.directory_exists,
        "file_count": result.file_count,
        "violations": [
            {
                "file": item.file,
                "line": item.line,
                "kind": item.kind,
                "message": item.message,
            }
            for item in result.violations
        ],
    }
    if not result.directory_exists:
        payload["message"] = "belum ada modul filter"
    return payload


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser pemeriksa kontrak modul filter."""
    parser = argparse.ArgumentParser(
        prog="check_filter_contract.py",
        description="Periksa batas modul filter DOCX generasi baru AutoOffice.",
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Cetak hasil sebagai JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    try:
        result = check(root)
    except OSError as exc:
        print(f"check_filter_contract: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(_payload(result), ensure_ascii=False, sort_keys=True))
    elif not result.directory_exists:
        print("belum ada modul filter")
    else:
        print(f"Berkas diperiksa: {result.file_count}")
        print(f"Pelanggaran: {len(result.violations)}")
        for item in result.violations:
            print(f"- {item}")
    return 1 if result.violations else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
