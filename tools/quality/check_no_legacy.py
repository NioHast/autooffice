#!/usr/bin/env python3
"""Pemeriksa path, package, dan teknologi legacy yang dilarang AutoOffice.

Checker memindai pohon kerja secara read-only dan deterministik. Pelanggaran
aktif adalah keberadaan path terlarang, import atau entry point package lama,
rujukan teknologi renderer yang sudah dihapus, dan rujukan modul
``autooffice.deck_next``, ``autooffice.google.*`` lama, atau
``autooffice.common.zip``. Path terlarang hanya dilaporkan bila memuat berkas
sumber/konfigurasi atau dilacak git; direktori yang hanya berisi artefak cache
tidak dilaporkan. Rujukan modul terakhir hanya diperiksa pada ``src/``,
``tests/``, ``tools/``, dan ``pyproject.toml``; dokumen, plan, execution log,
arsip, ADR, kontrak, fixture golden, dan guard negatif diizinkan secara
eksplisit lewat allowlist.

Pemakaian:
    python tools/quality/check_no_legacy.py [akar-repo]
    python tools/quality/check_no_legacy.py --list

Index git dibaca lewat ``git ls-files`` dengan timeout. Kegagalan git menjadi
pelanggaran eksplisit; tanpa ``.git`` pemindaian index dilewati dengan satu
catatan. Kode keluar 0 bila bersih, 1 bila ada pelanggaran aktif, dan 2 bila
akar repo tidak ditemukan. Skrip tidak mengakses jaringan dan tidak menulis
berkas.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GIT_EXECUTABLE = "git"
GIT_TIMEOUT_SECONDS = 30.0
REMOVED_MODULES: tuple[str, ...] = (
    "autooffice.deck_next",
    "autooffice.google.charts",
    "autooffice.google.extract",
    "autooffice.google.slides",
    "autooffice.google.sync",
    "autooffice.google.state",
    "autooffice.google.sheets",
    "autooffice.google.fake",
    "autooffice.common.zip",
)
CODE_SCOPE_PREFIXES: tuple[str, ...] = ("src/", "tests/", "tools/")
CODE_SCOPE_FILES: frozenset[str] = frozenset({"pyproject.toml"})
EVIDENCE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".cfg",
        ".conf",
        ".css",
        ".htm",
        ".html",
        ".ini",
        ".js",
        ".jsx",
        ".json",
        ".md",
        ".otf",
        ".ps1",
        ".pxd",
        ".py",
        ".pyi",
        ".pyx",
        ".rst",
        ".sh",
        ".toml",
        ".ts",
        ".tsx",
        ".ttf",
        ".txt",
        ".woff",
        ".woff2",
        ".yaml",
        ".yml",
    }
)
CACHE_DIRECTORIES: frozenset[str] = frozenset(
    {".hypothesis", ".mypy_cache", ".pytest_cache", ".ruff_cache", "__pycache__"}
)


def _module_pattern(module: str) -> re.Pattern[str]:
    """Bangun pola rujukan modul dalam bentuk bertitik maupun path."""
    body = r"[.\\/]".join(re.escape(part) for part in module.split("."))
    return re.compile(rf"(?<![A-Za-z0-9_])(?:src[\\/])?{body}(?![A-Za-z0-9_])")


@dataclass(frozen=True)
class Rule:
    """Satu pola legacy yang dicari pada berkas teks."""

    name: str
    target: str
    description: str
    pattern: re.Pattern[str]
    code_only: bool = False


REMOVED_MODULE_RULES: tuple[Rule, ...] = tuple(
    Rule(
        "removed-module",
        module,
        f"modul {module} sudah dihapus",
        _module_pattern(module),
        code_only=True,
    )
    for module in REMOVED_MODULES
)

LEGACY_DIRECTORY_RULES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("src", "docgen"), "src-docgen", "path legacy tidak boleh ada"),
    (("src", "autooffice", "legacy"), "src-autooffice-legacy", "path legacy tidak boleh ada"),
)
LEGACY_FILE_RULES: tuple[tuple[str, str, str], ...] = (
    ("scripts/word.ps1", "word-ps1", "adapter PowerShell legacy tidak boleh ada"),
)

RULES: tuple[Rule, ...] = (
    Rule(
        "src-docgen",
        "src/docgen",
        "path package legacy",
        re.compile(r"src[\\/]docgen(?![A-Za-z0-9_])", re.IGNORECASE),
    ),
    Rule(
        "src-autooffice-legacy",
        "src/autooffice/legacy",
        "path shim legacy",
        re.compile(r"src[\\/]autooffice[\\/]legacy(?![A-Za-z0-9_])", re.IGNORECASE),
    ),
    Rule(
        "docgen-import",
        "from docgen / import docgen",
        "import package legacy",
        re.compile(
            r"(?m)^[ \t]*(?:from[ \t]+docgen(?:\.[A-Za-z_]\w*)*[ \t]+import"
            r"|import[ \t]+docgen(?:\.[A-Za-z_]\w*)*)\b"
        ),
    ),
    Rule(
        "docgen-module",
        "docgen.<module>",
        "rujukan modul package legacy",
        re.compile(r"(?<![\w-])docgen(?:\.[A-Za-z_]\w*)+"),
    ),
    Rule(
        "docgen-name",
        "docgen",
        "nama package, entry point, atau perintah legacy",
        re.compile(r"(?<![\w-])docgen(?!\w)"),
    ),
    Rule(
        "word-ps1",
        "scripts/word.ps1",
        "adapter PowerShell legacy",
        re.compile(r"(?i)\bword\.ps1\b"),
    ),
    Rule(
        "package-json",
        "package.json",
        "manifest Node legacy",
        re.compile(r"(?i)\bpackage\.json\b"),
    ),
    Rule(
        "node-modules",
        "node_modules",
        "dependency Node legacy",
        re.compile(r"(?i)\bnode_modules\b"),
    ),
    Rule(
        "pptxgenjs",
        "PptxGenJS",
        "renderer PPTX JavaScript legacy",
        re.compile(r"(?i)\bpptxgenjs\b"),
    ),
    Rule(
        "reveal",
        "Reveal / Reveal.js",
        "renderer HTML legacy",
        re.compile(r"\bReveal(?:\.js)?\b|\breveal\.js\b"),
    ),
    *REMOVED_MODULE_RULES,
)

ALLOWED_FILES: frozenset[str] = frozenset(
    {
        "AUTO_OFFICE_PLAN.md",
        "AUTO_OFFICE_EXECUTION_LOG.md",
        "docs/dev/f3-cleanup.md",
        "tests/cli/test_cli.py",
        "tests/packaging/test_autooffice_package.py",
        "tests/packaging/test_wheel_contents.py",
        "tests/tools/test_no_legacy.py",
        "tests/tools/test_quality_tools.py",
        "tests/tools/test_removed_features.py",
        "tools/quality/check_no_legacy.py",
        "tools/quality/check_removed_features.py",
    }
)

ALLOWED_DIRECTORIES: tuple[str, ...] = (
    "archive/autooffice-history/",
    "docs/contracts/",
    "docs/decisions/",
    "docs/dev/archive/",
    "docs/dev/decisions/",
    "tests/fixtures/golden/",
)

# Literal historis yang hanya boleh muncul di berkas tertentu. Masking ini
# mempertahankan panjang baris sehingga nomor baris temuan lain tidak bergeser.
ALLOWED_LITERALS: dict[str, tuple[str, ...]] = {
    "docs/dev/testing.md": ("docgen-golden",),
}

SKIPPED_DIRECTORIES: frozenset[str] = frozenset(
    {
        ".autooffice",
        ".autooffice-build",
        ".cache",
        ".eggs",
        ".git",
        ".hypothesis",
        ".idea",
        ".import_linter_cache",
        ".laporan",
        ".laporan-build",
        ".mypy_cache",
        ".nox",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        ".venv315",
        ".vscode",
        "__pycache__",
        "acuan",
        "build",
        "dist",
        "htmlcov",
        "out",
        "review",
    }
)


@dataclass(frozen=True)
class Violation:
    """Satu temuan checker dengan lokasi berkas dan baris."""

    file: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.rule}: {self.message}"


@dataclass(frozen=True)
class TrackedIndex:
    """Isi index git atau alasan index tidak dapat dibaca."""

    files: frozenset[str] = frozenset()
    error: str | None = None
    skipped: bool = False


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemindaian."""

    file_count: int = 0
    violations: tuple[Violation, ...] = ()
    notes: tuple[str, ...] = ()


def _is_allowed(relative: str) -> bool:
    """True bila berkas termasuk riwayat migrasi atau guard negatif."""
    if relative in ALLOWED_FILES:
        return True
    return any(relative.startswith(prefix) for prefix in ALLOWED_DIRECTORIES)


def _is_skipped_directory(name: str) -> bool:
    """True untuk cache, artefak build, dan metadata package yang diabaikan."""
    folded = name.casefold()
    return folded in SKIPPED_DIRECTORIES or folded.endswith(".egg-info")


def _in_code_scope(relative: str) -> bool:
    """True untuk kode sumber, test, tools, dan pyproject.toml."""
    return relative in CODE_SCOPE_FILES or relative.startswith(CODE_SCOPE_PREFIXES)


def _is_cache_directory(name: str) -> bool:
    """True untuk direktori cache Python atau test."""
    return name.casefold() in CACHE_DIRECTORIES


def _is_evidence_file(name: str) -> bool:
    """True untuk berkas sumber, konfigurasi, atau aset yang relevan."""
    return Path(name).suffix.casefold() in EVIDENCE_SUFFIXES


def _decode_git_stderr(value: bytes | str | None) -> str:
    """Dekode stderr git secara toleran untuk pesan kegagalan."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").strip()
    return value.strip()


def _read_tracked_index(root: Path) -> TrackedIndex:
    """Baca index git, termasuk alasan kegagalan atau pelewatan."""
    if not (root / ".git").exists():
        return TrackedIndex(skipped=True)
    if shutil.which(GIT_EXECUTABLE) is None:
        return TrackedIndex(error="git tidak ditemukan")
    try:
        completed = subprocess.run(
            [GIT_EXECUTABLE, "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=False,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return TrackedIndex(
            error=f"git ls-files melewati batas waktu {GIT_TIMEOUT_SECONDS:g} detik"
        )
    except OSError as error:
        return TrackedIndex(error=f"git tidak dapat dijalankan: {error}")
    if completed.returncode != 0:
        detail = _decode_git_stderr(completed.stderr)[-1000:]
        suffix = f": {detail}" if detail else ""
        return TrackedIndex(error=f"git ls-files gagal (kode {completed.returncode}){suffix}")
    files = frozenset(
        item.decode("utf-8", "surrogateescape") for item in completed.stdout.split(b"\0") if item
    )
    return TrackedIndex(files=files)


def _tracked_files(root: Path) -> frozenset[str]:
    """Kumpulkan path yang dilacak git pada akar repo."""
    return _read_tracked_index(root).files


def _matches_tracked(relative: str, tracked: frozenset[str]) -> bool:
    """True bila path atau isi direktori masih tercatat di index git."""
    prefix = f"{relative.rstrip('/')}/"
    return any(item == relative or item.startswith(prefix) for item in tracked)


def _has_guard_evidence(path: Path, relative: str, tracked: frozenset[str]) -> bool:
    """True bila path memuat sumber/konfigurasi atau dilacak git.

    Direktori yang hanya memuat artefak cache tidak dianggap bukti, sehingga
    sisa ``__pycache__`` dari build lama tidak membuat gate gagal.
    """
    if _matches_tracked(relative, tracked):
        return True
    if path.is_file() or path.is_symlink():
        return True
    if not path.is_dir():
        return True
    for _root, directories, names in os.walk(path):
        directories[:] = [name for name in directories if not _is_cache_directory(name)]
        if any(_is_evidence_file(name) for name in names):
            return True
    return False


def _mask_literals(line: str, literals: tuple[str, ...]) -> str:
    """Ganti literal historis dengan spasi agar tidak memicu aturan."""
    for item in literals:
        line = line.replace(item, " " * len(item))
    return line


def _read_text(path: Path) -> str | None:
    """Baca berkas UTF-8; kembalikan None untuk biner atau tak terbaca."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _path_rule_matches(
    relative: str,
    *,
    directory: bool,
) -> tuple[tuple[str, str, str], ...]:
    """Cocokkan nama file, komponen direktori, dan prefix legacy pada satu path.

    Fungsi yang sama dipakai pemindaian worktree dan pemindaian index. Path
    direktori hanya memakai aturan direktori; path file juga memakai aturan
    nama file.
    """
    parts = relative.split("/")
    matches: list[tuple[str, str, str]] = []
    if not directory and parts[-1].casefold() == "package.json":
        matches.append((relative, "package-json", "manifest Node legacy tidak boleh ada"))
    if not directory:
        for path, rule, description in LEGACY_FILE_RULES:
            if relative == path:
                matches.append((relative, rule, description))
    for start, component in enumerate(parts):
        if component.casefold() == "node_modules":
            matches.append(
                (
                    "/".join(parts[: start + 1]),
                    "node-modules",
                    "direktori dependency Node legacy tidak boleh ada",
                )
            )
        for sequence, rule, description in LEGACY_DIRECTORY_RULES:
            if tuple(parts[start : start + len(sequence)]) == sequence:
                matches.append(("/".join(parts[: start + len(sequence)]), rule, description))
    ordered: dict[tuple[str, str, str], None] = {}
    for match in matches:
        ordered.setdefault(match, None)
    return tuple(ordered)


def _scan_tree(
    root: Path,
    tracked: frozenset[str],
) -> tuple[list[Path], list[Violation]]:
    """Kumpulkan berkas teks dan pelanggaran path yang ada di worktree."""
    files: list[Path] = []
    violations: list[Violation] = []
    for directory, directory_names, file_names in os.walk(root):
        location = Path(directory)
        directory_names.sort()
        for name in list(directory_names):
            path = location / name
            relative = path.relative_to(root).as_posix()
            matches = _path_rule_matches(relative, directory=True)
            if matches:
                for match_relative, rule, description in matches:
                    candidate = root / match_relative
                    if _has_guard_evidence(candidate, match_relative, tracked):
                        suffix = (
                            "; masih dilacak git"
                            if _matches_tracked(match_relative, tracked)
                            else ""
                        )
                        violations.append(
                            Violation(
                                match_relative,
                                0,
                                rule,
                                f"{description}{suffix}",
                            )
                        )
                directory_names.remove(name)
            elif _is_skipped_directory(name):
                directory_names.remove(name)
        for name in sorted(file_names):
            path = location / name
            relative = path.relative_to(root).as_posix()
            for match_relative, rule, description in _path_rule_matches(
                relative,
                directory=False,
            ):
                candidate = root / match_relative
                if _has_guard_evidence(candidate, match_relative, tracked):
                    suffix = (
                        "; masih dilacak git" if _matches_tracked(match_relative, tracked) else ""
                    )
                    violations.append(
                        Violation(
                            match_relative,
                            0,
                            rule,
                            f"{description}{suffix}",
                        )
                    )
            files.append(path)
    return files, violations


def _tracked_path_violations(root: Path, tracked: frozenset[str]) -> list[Violation]:
    """Laporkan path legacy yang hilang dari worktree tetapi masih di index."""
    findings: dict[tuple[str, str], Violation] = {}

    def add(relative: str, rule: str, description: str) -> None:
        if os.path.lexists(root / relative):
            return
        findings.setdefault(
            (relative, rule),
            Violation(relative, 0, rule, f"{description}; masih dilacak git"),
        )

    for item in sorted(tracked):
        for relative, rule, description in _path_rule_matches(item, directory=False):
            add(relative, rule, description)
    return list(findings.values())


def _scan_text(path: Path, relative: str) -> list[Violation]:
    """Cari aturan legacy pada setiap baris satu berkas teks."""
    text = _read_text(path)
    if text is None:
        return []
    literals = ALLOWED_LITERALS.get(relative, ())
    result: list[Violation] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if literals:
            line = _mask_literals(line, literals)
        for rule in RULES:
            if rule.code_only and not _in_code_scope(relative):
                continue
            if rule.pattern.search(line):
                result.append(Violation(relative, line_number, rule.name, rule.description))
                break
    return result


def check(root: Path = REPO_ROOT) -> Result:
    """Pindai seluruh pohon kerja dan kembalikan temuan deterministik."""
    root = root.resolve()
    index = _read_tracked_index(root)
    files, violations = _scan_tree(root, index.files)
    violations.extend(_tracked_path_violations(root, index.files))
    if index.error is not None:
        violations.append(
            Violation(
                ".git",
                0,
                "git-index",
                f"index git tidak dapat dibaca: {index.error}",
            )
        )
    file_count = 0
    for path in files:
        relative = path.relative_to(root).as_posix()
        if _is_allowed(relative):
            continue
        file_count += 1
        violations.extend(_scan_text(path, relative))
    unique: dict[tuple[str, int], Violation] = {}
    for item in violations:
        unique.setdefault((item.file, item.line), item)
    ordered = sorted(unique.values(), key=lambda item: (item.file, item.line, item.rule))
    notes: tuple[str, ...] = ()
    if index.skipped:
        notes = ("pemindaian index git dilewati: .git tidak ditemukan",)
    return Result(file_count=file_count, violations=tuple(ordered), notes=notes)


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser pemeriksa no-legacy."""
    parser = argparse.ArgumentParser(
        prog="check_no_legacy.py",
        description="Periksa path, package, dan teknologi legacy yang dilarang AutoOffice.",
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    parser.add_argument(
        "--list",
        action="store_true",
        dest="list_targets",
        help="Cetak seluruh target legacy dan keluar tanpa memindai.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list_targets:
        for rule in RULES:
            print(f"{rule.name:22} {rule.target:30} {rule.description}")
        return 0
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    result = check(root)
    print(f"Berkas diperiksa: {result.file_count}")
    print(f"Pelanggaran aktif: {len(result.violations)}")
    for note in result.notes:
        print(f"Catatan: {note}")
    for item in result.violations:
        print(f"- {item}")
    return 0 if not result.violations else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
