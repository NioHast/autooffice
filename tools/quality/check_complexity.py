#!/usr/bin/env python3
"""Pemeriksa kompleksitas fungsi AutoOffice berbasis AST.

Checker mengukur setiap fungsi dan method pada berkas Python target, lalu
melaporkan fungsi yang melewati ambang berikut:

- ``statements`` maksimal 50, plafon keras 80;
- ``effective_lines`` maksimal 80;
- ``branches`` maksimal 10, plafon keras 12;
- ``depth`` maksimal 4;
- ``params`` maksimal 5.

``statements`` menghitung node ``ast.stmt`` di badan fungsi tanpa menelusuri
badan fungsi atau kelas bersarang, sehingga setiap fungsi diukur terpisah.
``effective_lines`` menghitung baris dalam rentang fungsi yang memuat token
selain komentar dan baris kosong. ``branches`` menghitung node ``if``, ``for``,
``while``, ``try``, ``with``, dan ``match`` (termasuk bentuk async serta
``try*``) dan setiap operand tambahan pada ekspresi ``and`` atau ``or``.
``depth`` menghitung blok senyawa bersarang dengan badan fungsi sebagai level
nol; ``elif`` tidak menambah kedalaman. ``params`` menghitung seluruh parameter
bernama, ``*args``, dan ``**kwargs``, termasuk ``self`` dan ``cls``.

Pemakaian:
    python tools/quality/check_complexity.py
    python tools/quality/check_complexity.py src/autooffice/docx
    python tools/quality/check_complexity.py --json src/autooffice/docx
    python tools/quality/check_complexity.py src/autooffice/docx src/autooffice/deck_next

Target default adalah ``src/autooffice/docx/**/*.py`` dan
``src/autooffice/deck_next/**/*.py``. Argumen path boleh berupa berkas,
direktori, atau pola glob; beberapa path digabung dan berkas yang sama tidak
dihitung dua kali. Kode keluar 0 bila tidak ada pelanggaran, 1 bila ada
pelanggaran, dan 2 bila path eksplisit tidak ditemukan atau berkas tidak dapat
dibaca atau diparse.
"""

import argparse
import ast
import glob
import io
import json
import sys
import tokenize
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATTERNS: tuple[str, ...] = (
    "src/autooffice/docx/**/*.py",
    "src/autooffice/deck_next/**/*.py",
)
GLOB_CHARACTERS = frozenset("*?[")


@dataclass(frozen=True)
class Limit:
    """Satu ambang metrik dengan plafon keras opsional."""

    metric: str
    threshold: int
    hard_ceiling: int | None = None


LIMITS: tuple[Limit, ...] = (
    Limit("statements", 50, 80),
    Limit("effective_lines", 80),
    Limit("branches", 10, 12),
    Limit("depth", 4),
    Limit("params", 5),
)

METRIC_ORDER: dict[str, int] = {limit.metric: index for index, limit in enumerate(LIMITS)}
SCOPE_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
CONTAINER_NODES = (ast.ExceptHandler, ast.match_case)
BRANCH_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.Try,
    ast.TryStar,
    ast.With,
    ast.AsyncWith,
    ast.Match,
)
IGNORED_TOKEN_TYPES = frozenset(
    {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENCODING,
        tokenize.ENDMARKER,
    }
)


class UnreadableFileError(Exception):
    """Berkas target tidak dapat dibaca atau diparse."""


@dataclass(frozen=True)
class FunctionComplexity:
    """Metrik kompleksitas satu fungsi atau method."""

    file: str
    line: int
    name: str
    statements: int
    effective_lines: int
    branches: int
    depth: int
    params: int

    def value(self, metric: str) -> int:
        """Kembalikan nilai metrik berdasarkan namanya."""
        return int(getattr(self, metric))


@dataclass(frozen=True)
class Violation:
    """Satu pelanggaran ambang pada satu fungsi."""

    file: str
    line: int
    function: str
    metric: str
    value: int
    threshold: int
    hard_ceiling: bool = False

    @property
    def location(self) -> str:
        """Lokasi ringkas untuk keluaran teks."""
        return f"{self.file}:{self.line}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemeriksaan satu kumpulan berkas."""

    file_count: int = 0
    function_count: int = 0
    violations: tuple[Violation, ...] = ()


def _count_statements(nodes: Iterable[ast.AST]) -> int:
    """Hitung statement tanpa menelusuri badan fungsi atau kelas bersarang."""
    total = 0
    for node in nodes:
        if isinstance(node, ast.stmt):
            total += 1
            if isinstance(node, SCOPE_NODES):
                continue
        if isinstance(node, (ast.stmt, *CONTAINER_NODES)):
            total += _count_statements(ast.iter_child_nodes(node))
    return total


def _count_branches(nodes: Iterable[ast.AST]) -> int:
    """Hitung node bercabang dan operand boolean tambahan."""
    total = 0
    for node in nodes:
        if isinstance(node, SCOPE_NODES):
            continue
        if isinstance(node, BRANCH_NODES):
            total += 1
        if isinstance(node, ast.BoolOp):
            total += len(node.values) - 1
        total += _count_branches(ast.iter_child_nodes(node))
    return total


def _descend(nodes: Sequence[ast.stmt], depth: int) -> int:
    """Kedalaman maksimum badan blok; blok kosong tidak menambah kedalaman."""
    if not nodes:
        return depth
    return _depth_of(nodes, depth)


def _if_depth(node: ast.If, depth: int) -> int:
    """Kedalaman satu ``if``; ``elif`` diperlakukan sebagai cabang sejajar."""
    maximum = _descend(node.body, depth + 1)
    if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
        return max(maximum, _depth_of(node.orelse, depth))
    return max(maximum, _descend(node.orelse, depth + 1))


def _try_depth(node: ast.Try | ast.TryStar, depth: int) -> int:
    """Kedalaman badan ``try``, setiap handler, ``else``, dan ``finally``."""
    blocks: list[Sequence[ast.stmt]] = [node.body, node.orelse, node.finalbody]
    blocks.extend(handler.body for handler in node.handlers)
    maximum = depth
    for block in blocks:
        maximum = max(maximum, _descend(block, depth + 1))
    return maximum


def _depth_of(nodes: Iterable[ast.AST], depth: int) -> int:
    """Hitung kedalaman blok senyawa bersarang."""
    maximum = depth
    for node in nodes:
        if isinstance(node, SCOPE_NODES):
            continue
        if isinstance(node, ast.If):
            maximum = max(maximum, _if_depth(node, depth))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            maximum = max(maximum, _descend(node.body, depth + 1))
            maximum = max(maximum, _descend(node.orelse, depth + 1))
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            maximum = max(maximum, _descend(node.body, depth + 1))
        elif isinstance(node, (ast.Try, ast.TryStar)):
            maximum = max(maximum, _try_depth(node, depth))
        elif isinstance(node, ast.Match):
            for case in node.cases:
                maximum = max(maximum, _descend(case.body, depth + 1))
    return maximum


def _parameter_count(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Hitung semua parameter bernama beserta ``*args`` dan ``**kwargs``."""
    arguments = node.args
    return (
        len(arguments.posonlyargs)
        + len(arguments.args)
        + len(arguments.kwonlyargs)
        + (arguments.vararg is not None)
        + (arguments.kwarg is not None)
    )


def _fallback_effective_lines(text: str) -> set[int]:
    """Hitung baris efektif tanpa tokenize: tidak kosong dan bukan komentar."""
    result: set[int] = set()
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            result.add(number)
    return result


def _effective_line_numbers(text: str) -> frozenset[int]:
    """Kumpulkan nomor baris yang memuat token selain komentar."""
    result: set[int] = set()
    try:
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        for token in tokens:
            if token.type in IGNORED_TOKEN_TYPES:
                continue
            result.update(range(token.start[0], token.end[0] + 1))
    except SyntaxError, tokenize.TokenError:
        return frozenset(_fallback_effective_lines(text))
    return frozenset(result)


def _effective_lines_in_span(effective: frozenset[int], start: int, end: int) -> int:
    """Hitung baris efektif di dalam rentang baris fungsi."""
    return sum(1 for line in range(start, end + 1) if line in effective)


def measure(source: str, file: str = "<string>") -> tuple[FunctionComplexity, ...]:
    """Ukur semua fungsi pada satu sumber Python."""
    tree = ast.parse(source, filename=file)
    effective = _effective_line_numbers(source)
    functions: list[FunctionComplexity] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        end = node.end_lineno or node.lineno
        functions.append(
            FunctionComplexity(
                file=file,
                line=node.lineno,
                name=node.name,
                statements=_count_statements(node.body),
                effective_lines=_effective_lines_in_span(effective, node.lineno, end),
                branches=_count_branches(node.body),
                depth=_depth_of(node.body, 0),
                params=_parameter_count(node),
            )
        )
    functions.sort(key=lambda item: (item.line, item.name))
    return tuple(functions)


def _violations(function: FunctionComplexity) -> list[Violation]:
    """Bandingkan satu fungsi dengan semua ambang."""
    result: list[Violation] = []
    for limit in LIMITS:
        value = function.value(limit.metric)
        if value <= limit.threshold:
            continue
        hard = limit.hard_ceiling is not None and value > limit.hard_ceiling
        result.append(
            Violation(
                file=function.file,
                line=function.line,
                function=function.name,
                metric=limit.metric,
                value=value,
                threshold=limit.threshold,
                hard_ceiling=hard,
            )
        )
    return result


def _display_name(path: Path, cwd: Path) -> str:
    """Path relatif terhadap cwd bila memungkinkan, selain itu path absolut."""
    try:
        return path.resolve().relative_to(cwd.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _iter_files(
    patterns: Sequence[str],
    cwd: Path,
    *,
    ignore_missing: bool = False,
) -> list[Path]:
    """Kumpulkan berkas Python dari path, direktori, atau pola glob."""
    selected: dict[Path, None] = {}
    for raw in patterns:
        target = Path(raw)
        if not target.is_absolute():
            target = cwd / target
        if GLOB_CHARACTERS.intersection(raw):
            matched = [Path(item) for item in glob.glob(str(target), recursive=True)]
            if not matched:
                if ignore_missing:
                    continue
                raise FileNotFoundError(raw)
            candidates = matched
        elif not target.exists():
            if ignore_missing:
                continue
            raise FileNotFoundError(raw)
        elif target.is_file():
            candidates = [target]
        else:
            candidates = sorted(target.rglob("*.py"))
        for item in candidates:
            resolved = item.resolve()
            if resolved.is_file() and resolved.suffix == ".py":
                selected[resolved] = None
    return sorted(selected, key=lambda item: _display_name(item, cwd))


def _read_source(path: Path, display: str) -> str:
    """Baca satu berkas dan ubah kegagalan IO menjadi error yang dilaporkan."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UnreadableFileError(f"{display}: {exc.__class__.__name__}") from exc


def check(paths: Sequence[str] | None = None, cwd: Path | None = None) -> Result:
    """Pindai path dan kembalikan fungsi beserta pelanggarannya.

    Tanpa ``paths``, semua pola pada :data:`DEFAULT_PATTERNS` dipakai dan pola
    yang tidak ada dilewati. Path eksplisit yang tidak ditemukan tetap error.
    """
    root = (cwd or Path.cwd()).resolve()
    if paths:
        files = _iter_files(list(paths), root)
    else:
        files = _iter_files(DEFAULT_PATTERNS, root, ignore_missing=True)
    functions: list[FunctionComplexity] = []
    violations: list[Violation] = []
    for path in files:
        display = _display_name(path, root)
        source = _read_source(path, display)
        try:
            measured = measure(source, display)
        except SyntaxError as exc:
            raise UnreadableFileError(f"{display}:{exc.lineno}: {exc.msg}") from exc
        for function in measured:
            functions.append(function)
            violations.extend(_violations(function))
    violations.sort(
        key=lambda item: (
            item.file,
            item.line,
            METRIC_ORDER[item.metric],
            item.function,
        )
    )
    return Result(
        file_count=len(files),
        function_count=len(functions),
        violations=tuple(violations),
    )


def _pad(row: Sequence[str], widths: Sequence[int]) -> list[str]:
    """Pad setiap sel agar kolom tabel sejajar."""
    return [value.ljust(widths[index]) for index, value in enumerate(row)]


def render_text(result: Result) -> str:
    """Render tabel pelanggaran dengan lima kolom yang stabil."""
    headers = ("FILE:LINE", "FUNCTION", "METRIC", "VALUE", "LIMIT")
    rows = [
        (
            item.location,
            item.function,
            f"{item.metric}*" if item.hard_ceiling else item.metric,
            str(item.value),
            str(item.threshold),
        )
        for item in result.violations
    ]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(len(headers))
    ]
    lines = ["  ".join(_pad(headers, widths)).rstrip()]
    for row in rows:
        lines.append("  ".join(_pad(row, widths)).rstrip())
    if any(item.hard_ceiling for item in result.violations):
        lines.append("")
        lines.append("* melewati plafon keras: statements 80, branches 12")
    lines.append("")
    lines.append(
        f"{len(result.violations)} pelanggaran pada {result.function_count} fungsi "
        f"di {result.file_count} berkas"
    )
    return "\n".join(lines)


def render_json(result: Result) -> str:
    """Render hasil sebagai JSON yang stabil dan mudah dibaca mesin."""
    payload = {
        "files": result.file_count,
        "functions": result.function_count,
        "findings": len(result.violations),
        "limits": {limit.metric: limit.threshold for limit in LIMITS},
        "hard_ceiling": {
            limit.metric: limit.hard_ceiling for limit in LIMITS if limit.hard_ceiling is not None
        },
        "violations": [
            {
                "file": item.file,
                "line": item.line,
                "function": item.function,
                "metric": item.metric,
                "value": item.value,
                "threshold": item.threshold,
                "hard_ceiling": item.hard_ceiling,
            }
            for item in result.violations
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser CLI tanpa menjalankan pemeriksaan."""
    parser = argparse.ArgumentParser(
        prog="check_complexity.py",
        description="Periksa kompleksitas fungsi Python dengan AST tanpa menjalankan kode.",
        epilog=(
            "Ambang default: statements 50 (plafon keras 80), effective lines 80, "
            "branches 10 (plafon keras 12), depth 4, params 5. "
            "Kode keluar: 0 bersih, 1 ada pelanggaran, 2 path tidak ditemukan "
            "atau berkas tidak dapat diparse."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help=(
            "berkas, direktori, atau pola glob Python; boleh lebih dari satu dan "
            f"default {' dan '.join(DEFAULT_PATTERNS)}"
        ),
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
        result = check(args.paths or None)
    except FileNotFoundError as exc:
        print(f"path tidak ditemukan: {exc}", file=sys.stderr)
        return 2
    except UnreadableFileError as exc:
        print(f"berkas tidak dapat diperiksa: {exc}", file=sys.stderr)
        return 2
    if args.json_output:
        print(render_json(result))
    elif result.violations:
        print(render_text(result))
    return 1 if result.violations else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
