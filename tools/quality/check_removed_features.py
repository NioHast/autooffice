#!/usr/bin/env python3
"""Pemeriksa fitur yang sudah dihapus dan tidak boleh kembali ke AutoOffice.

Checker memakai AST untuk mendeteksi import nyata pada ``src/``, ``tests/``, dan
``tools/``, memeriksa keberadaan path terlarang, menelusuri worktree untuk berkas
sumber Mermaid (``.mmd``), memeriksa isi direktori aset font terhadap allowlist,
lalu membaca ``pyproject.toml`` untuk dependency, extra, kontrak import-linter,
dan rujukan paket yang sudah dihapus. Path terlarang hanya dilaporkan bila
memuat berkas sumber/konfigurasi atau dilacak git; direktori yang hanya berisi
artefak cache tidak dilaporkan. Modul lama ``autooffice.deck_next``,
``autooffice.google.{charts,extract,slides,sync,state,sheets,fake}``, dan
``autooffice.common.zip`` ikut ditolak. Dokumen aktif ``AGENTS.md``, ``README.md`` akar, dan
``docs/**/*.md`` juga dipindai untuk istilah lama yang sudah dihapus: flag
``--terms`` dan ``--keep-intermediate``, berkas ``format.yaml`` dan
``structure.yaml``, package ``docx_next`` dan ``adeu``, serta manifest
``.laporan/manifest.json``. Isi ADR di ``docs/decisions/`` dan arsip
``docs/dev/archive/`` dikecualikan karena keduanya adalah catatan historis yang
tidak boleh ditulis ulang; indeks aktif ``docs/decisions/README.md`` tetap
dipindai. Kalimat yang menegaskan ketiadaan istilah lama, termasuk negasi
postfix seperti ``tidak lagi didukung``, tidak dilaporkan. Literal string,
assertion negatif, dan penyebutan ``.mmd`` sebagai teks tidak dipindai.
Index git dibaca lewat ``git ls-files`` dengan timeout. Kegagalan git menjadi
pelanggaran eksplisit; tanpa ``.git`` pemindaian index dilewati dengan satu
catatan. Pemeriksaan bersifat read-only, deterministik, dan tanpa jaringan.

Pemakaian:
    python tools/quality/check_removed_features.py
    python tools/quality/check_removed_features.py --list
    python tools/quality/check_removed_features.py --format json

Kode keluar 0 bila bersih, 1 bila ada pelanggaran, dan 2 bila akar repo atau
``pyproject.toml`` tidak dapat dibaca.
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GIT_EXECUTABLE = "git"
GIT_TIMEOUT_SECONDS = 30.0
SCAN_DIRECTORIES: tuple[str, ...] = ("src", "tests", "tools")


def _package_pattern(module: str) -> re.Pattern[str]:
    """Bangun pola rujukan modul dalam bentuk bertitik maupun path."""
    body = r"[.\\/]".join(re.escape(part) for part in module.split("."))
    return re.compile(rf"(?<![A-Za-z0-9_])(?:src[\\/])?{body}(?![A-Za-z0-9_])")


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
FORBIDDEN_IMPORT_ROOTS: tuple[str, ...] = (
    "autooffice.pdf",
    "win32com",
    "pythoncom",
    "pywin32",
    *REMOVED_MODULES,
)
COM_MEASUREMENT_FILE = "tools/quality/measure_table_style.py"
COM_IMPORT_ALLOWANCES = {
    COM_MEASUREMENT_FILE: frozenset({"win32com", "pythoncom", "pywin32"}),
}
REMOVED_MODULE_PATHS: tuple[str, ...] = tuple(
    path
    for module in REMOVED_MODULES
    for base in (module.replace(".", "/"),)
    for path in (f"src/{base}", f"src/{base}.py")
)
FORBIDDEN_PATHS: tuple[str, ...] = (
    "src/autooffice/pdf",
    "src/autooffice/deck/media/mermaid.py",
    "src/autooffice/deck/media/plantuml.py",
    "src/autooffice/docx/stages/office.py",
    "src/autooffice/docx/stages/pdf.py",
    "src/autooffice/docx/stages/mermaid.py",
    "src/autooffice/docx/plantuml",
    "src/autooffice/assets/fonts/plus-jakarta-sans",
    "tests/pdf",
    "tests/visual",
    "tests/deck/media/test_mermaid.py",
    "tests/deck/media/test_mermaid_security.py",
    "tests/deck/test_plantuml.py",
    "tests/deck/test_plantuml_integration.py",
    "tests/docx/test_plantuml_stage.py",
    "tests/docx/test_mermaid_docx.py",
    "examples/showcase-deck",
    "examples/design-probe",
    "docs/user/mermaid.md",
    "docs/contracts/mermaid.md",
    "tools/visual",
    "tools/install_fonts.py",
    *REMOVED_MODULE_PATHS,
)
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
MERMAID_SOURCE_SUFFIX = ".mmd"
FONT_ASSETS_DIRECTORY = "src/autooffice/assets/fonts"
ALLOWED_FONT_DIRECTORIES: frozenset[str] = frozenset({"liberation-sans"})
FORBIDDEN_DEPENDENCIES: tuple[str, ...] = ("pywin32", "pypdf")
FORBIDDEN_EXTRAS: tuple[str, ...] = ("windows",)
FORBIDDEN_CONTRACT_MODULE = "autooffice.pdf"
FORBIDDEN_PACKAGE_MENTIONS: tuple[str, ...] = (*REMOVED_MODULES, FORBIDDEN_CONTRACT_MODULE)
PACKAGE_MENTIONS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (module, _package_pattern(module)) for module in FORBIDDEN_PACKAGE_MENTIONS
)
DEPENDENCY_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

MARKDOWN_ROOT_DOCUMENTS: tuple[Path, ...] = (Path("AGENTS.md"), Path("README.md"))
MARKDOWN_DOCS_DIRECTORY = Path("docs")
MARKDOWN_HISTORICAL_DIRECTORIES: tuple[Path, ...] = (
    Path("docs/dev/archive"),
    Path("docs/decisions"),
)
MARKDOWN_HISTORICAL_INDEX = Path("docs/decisions/README.md")
NEGATION_PREFIX_MARKERS: tuple[str, ...] = (
    "tidak ada",
    "tidak lagi",
    "tidak memakai",
    "tidak memuat",
    "tidak mempertahankan",
    "tidak mendukung",
    "belum ada",
    "tanpa",
    "bukan",
)
NEGATION_SUFFIX_MARKERS: tuple[str, ...] = (
    "tidak ada",
    "tidak lagi",
    "tidak didukung",
    "tidak dipakai",
    "tidak digunakan",
    "tidak berlaku",
    "tidak dipertahankan",
    "sudah dihapus",
    "dihapus",
    "dihilangkan",
    "hilang",
    "bukan lagi",
)
SENTENCE_BOUNDARIES: tuple[str, ...] = (".", "!", "?", ";")


@dataclass(frozen=True, slots=True)
class MarkdownRule:
    """Satu istilah lama yang tidak boleh muncul di dokumen aktif."""

    rule: str
    term: str
    pattern: re.Pattern[str]

    def labels(self) -> str:
        return f"`{self.term}`"


MARKDOWN_RULES: tuple[MarkdownRule, ...] = (
    MarkdownRule(
        "removed-term",
        "--terms",
        re.compile(r"(?<![\w-])--terms(?![\w-])"),
    ),
    MarkdownRule(
        "removed-term",
        "--keep-intermediate",
        re.compile(r"(?<![\w-])--keep-intermediate(?![\w-])"),
    ),
    MarkdownRule(
        "removed-term",
        "format.yaml",
        re.compile(r"(?<![\w.-])format\.yaml(?![\w.-])"),
    ),
    MarkdownRule(
        "removed-term",
        "structure.yaml",
        re.compile(r"(?<![\w.-])structure\.yaml(?![\w.-])"),
    ),
    MarkdownRule(
        "removed-term",
        "docx_next",
        re.compile(r"(?<![A-Za-z0-9_])docx_next(?![A-Za-z0-9_])"),
    ),
    MarkdownRule(
        "removed-term",
        "adeu",
        re.compile(r"(?<![A-Za-z0-9_])adeu(?![A-Za-z0-9_])", re.IGNORECASE),
    ),
    MarkdownRule(
        "removed-term",
        ".laporan/manifest.json",
        re.compile(r"(?:\.laporan/)?manifest\.json"),
    ),
)

SKIPPED_DIRECTORIES: frozenset[str] = frozenset(
    {
        ".cache",
        ".eggs",
        ".git",
        ".hypothesis",
        ".import_linter_cache",
        ".mypy_cache",
        ".nox",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        ".venv315",
        "__pycache__",
        "build",
        "dist",
        "htmlcov",
    }
)


class RemovedFeatureError(Exception):
    """Akar repo atau konfigurasi tidak dapat dibaca."""


@dataclass(frozen=True, slots=True)
class Violation:
    """Satu temuan checker dengan lokasi berkas dan baris."""

    file: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.rule}: {self.message}"


@dataclass(frozen=True, slots=True)
class TrackedIndex:
    """Isi index git atau alasan index tidak dapat dibaca."""

    files: frozenset[str] = frozenset()
    error: str | None = None
    skipped: bool = False


@dataclass(frozen=True, slots=True)
class Result:
    """Ringkasan hasil pemindaian."""

    file_count: int = 0
    violations: tuple[Violation, ...] = ()
    notes: tuple[str, ...] = ()


def _is_skipped_directory(name: str) -> bool:
    """True untuk cache, artefak build, dan metadata package yang diabaikan."""
    folded = name.casefold()
    return folded in SKIPPED_DIRECTORIES or folded.endswith(".egg-info")


def _python_files(root: Path) -> list[Path]:
    """Kumpulkan berkas Python dari direktori kode secara deterministik."""
    selected: dict[Path, None] = {}
    for directory in SCAN_DIRECTORIES:
        base = root / directory
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            if not path.is_file():
                continue
            relative_parts = path.relative_to(base).parts[:-1]
            if any(_is_skipped_directory(part) for part in relative_parts):
                continue
            selected[path] = None
    return sorted(selected, key=lambda item: item.relative_to(root).as_posix())


def _markdown_files(root: Path) -> list[Path]:
    """Kumpulkan dokumen Markdown aktif di luar arsip dan isi ADR historis.

    ``docs/decisions/README.md`` adalah indeks aktif sehingga tetap dipindai;
    berkas ADR lain dikecualikan karena keputusan yang sudah diterima adalah
    catatan historis yang tidak boleh ditulis ulang.
    """
    historical = tuple(
        (root / directory).resolve() for directory in MARKDOWN_HISTORICAL_DIRECTORIES
    )
    index = (root / MARKDOWN_HISTORICAL_INDEX).resolve()
    candidates: list[Path] = []
    for document in MARKDOWN_ROOT_DOCUMENTS:
        path = root / document
        if path.is_file():
            candidates.append(path)
    directory = root / MARKDOWN_DOCS_DIRECTORY
    if directory.is_dir():
        candidates.extend(sorted(directory.rglob("*.md")))
    selected: dict[Path, None] = {}
    for path in candidates:
        if not path.is_file():
            continue
        if path.resolve() != index and any(path.is_relative_to(item) for item in historical):
            continue
        selected[path] = None
    return sorted(selected, key=lambda item: item.relative_to(root).as_posix())


def _negated(line: str, start: int, end: int) -> bool:
    """True bila istilah berada dalam kalimat yang menegaskan ketiadaannya.

    Konteks dibatasi pada kalimat di baris yang sama. Baris sebelumnya tidak
    dipakai karena negasi di sana dapat bocor ke istilah positif di baris
    berikutnya. Penegasan postfix seperti ``tidak lagi didukung`` juga diterima.
    """
    left = max(line.rfind(mark, 0, start) for mark in SENTENCE_BOUNDARIES)
    right_marks = [line.find(mark, end) for mark in SENTENCE_BOUNDARIES]
    right = min((position for position in right_marks if position >= 0), default=len(line))
    prefix = line[left + 1 : start].casefold()
    suffix = line[end:right].casefold()
    return any(marker in prefix for marker in NEGATION_PREFIX_MARKERS) or any(
        marker in suffix for marker in NEGATION_SUFFIX_MARKERS
    )


def _scan_markdown_file(path: Path, display: str) -> list[Violation]:
    """Baca satu dokumen dan laporkan istilah fitur yang sudah dihapus."""
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [
            Violation(
                display,
                0,
                "unreadable",
                f"tidak dapat diperiksa: {exc.__class__.__name__}",
            )
        ]
    findings: list[Violation] = []
    for number, line in enumerate(source.splitlines(), 1):
        for rule in MARKDOWN_RULES:
            for match in rule.pattern.finditer(line):
                if _negated(line, match.start(), match.end()):
                    continue
                findings.append(
                    Violation(
                        display,
                        number,
                        rule.rule,
                        f"{rule.labels()} sudah dihapus dan tidak boleh dirujuk dokumen aktif",
                    )
                )
    return findings


def _forbidden_root(module: str) -> str | None:
    """Kembalikan akar import terlarang yang cocok, atau None."""
    folded = module.casefold()
    for root in FORBIDDEN_IMPORT_ROOTS:
        if folded == root or folded.startswith(f"{root}."):
            return root
    return None


def _package_parts(display: str) -> tuple[str, ...]:
    """Turunkan bagian package dari path relatif berkas Python."""
    parts = list(Path(display).with_suffix("").parts)
    parts.pop()
    if parts and parts[0] == "src":
        parts.pop(0)
    return tuple(parts)


def _relative_module(node: ast.ImportFrom, package: tuple[str, ...]) -> str | None:
    """Resolve modul import relatif terhadap package berkas."""
    if node.level == 0:
        return node.module or ""
    remaining = len(package) - (node.level - 1)
    if remaining < 0:
        return None
    parts = list(package[:remaining])
    if node.module:
        parts.extend(node.module.split("."))
    return ".".join(parts)


def _import_violations(
    node: ast.Import | ast.ImportFrom,
    display: str,
    package: tuple[str, ...],
) -> list[Violation]:
    """Periksa satu statement import dan kembalikan temuan."""
    allowed = COM_IMPORT_ALLOWANCES.get(display, frozenset())
    if isinstance(node, ast.Import):
        findings: list[Violation] = []
        for alias in node.names:
            root = _forbidden_root(alias.name)
            if root is not None and root not in allowed:
                findings.append(
                    Violation(
                        display,
                        node.lineno,
                        "forbidden-import",
                        f"import {root} dilarang; modul {root} sudah dihapus",
                    )
                )
        return findings
    base = _relative_module(node, package)
    if base is None:
        return []
    candidates = [base]
    candidates.extend(
        f"{base}.{alias.name}" if base else alias.name for alias in node.names if alias.name != "*"
    )
    for candidate in candidates:
        root = _forbidden_root(candidate)
        if root is not None and root not in allowed:
            return [
                Violation(
                    display,
                    node.lineno,
                    "forbidden-import",
                    f"import {candidate} dilarang; modul {candidate} sudah dihapus",
                )
            ]
    return []


def _scan_file(path: Path, display: str) -> list[Violation]:
    """Baca satu berkas dan periksa import nyata lewat AST."""
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=display)
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        return [
            Violation(
                display,
                0,
                "unreadable",
                f"tidak dapat diperiksa: {exc.__class__.__name__}",
            )
        ]
    package = _package_parts(display)
    findings: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            findings.extend(_import_violations(node, display, package))
    return findings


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


def _path_violations(root: Path, tracked: frozenset[str]) -> list[Violation]:
    """Laporkan path terlarang yang ada di worktree atau masih dilacak git."""
    findings: list[Violation] = []
    for relative in FORBIDDEN_PATHS:
        path = root / relative
        tracked_match = _matches_tracked(relative, tracked)
        exists = os.path.lexists(path)
        if not tracked_match and not (exists and _has_guard_evidence(path, relative, tracked)):
            continue
        message = (
            f"path {relative} dilarang; masih dilacak git"
            if tracked_match
            else f"path {relative} dilarang; modul atau path sudah dihapus"
        )
        findings.append(Violation(relative, 0, "forbidden-path", message))
    return findings


def _mermaid_source_violations(root: Path) -> list[Violation]:
    """Laporkan setiap berkas sumber Mermaid (``.mmd``) di worktree.

    Penelusuran hanya memakai nama berkas, sehingga penyebutan ``.mmd`` di dalam
    dokumen historis tidak pernah dianggap temuan. Direktori cache, artefak
    build, ``.git``, ``.venv``, dan ``dist`` dilewati.
    """
    suffix = MERMAID_SOURCE_SUFFIX.casefold()
    findings: list[Violation] = []
    for current, directories, names in os.walk(root):
        directories[:] = sorted(name for name in directories if not _is_skipped_directory(name))
        base = Path(current)
        for name in sorted(names):
            if not name.casefold().endswith(suffix):
                continue
            relative = (base / name).relative_to(root).as_posix()
            findings.append(
                Violation(
                    relative,
                    0,
                    "mermaid-source",
                    f"berkas sumber Mermaid {relative} dilarang; dukungan mmdc sudah dihapus",
                )
            )
    return findings


def _font_directory_violations(root: Path) -> list[Violation]:
    """Laporkan direktori font di luar allowlist pada direktori aset font.

    Path yang sudah tercantum di ``FORBIDDEN_PATHS`` dilewati agar satu direktori
    terlarang tidak dilaporkan dua kali oleh aturan yang berbeda.
    """
    base = root / FONT_ASSETS_DIRECTORY
    if not base.is_dir():
        return []
    allowed = ", ".join(sorted(ALLOWED_FONT_DIRECTORIES))
    findings: list[Violation] = []
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        if not child.is_dir():
            continue
        relative = f"{FONT_ASSETS_DIRECTORY}/{child.name}"
        if child.name.casefold() in ALLOWED_FONT_DIRECTORIES or relative in FORBIDDEN_PATHS:
            continue
        findings.append(
            Violation(
                relative,
                0,
                "forbidden-font",
                f"direktori font {relative} dilarang; aset font hanya boleh {allowed}",
            )
        )
    return findings


def _as_mapping(value: object) -> dict[object, object]:
    """Kembalikan dict bila nilai TOML berbentuk tabel, selain itu dict kosong."""
    return value if isinstance(value, dict) else {}


def _normalize_name(value: str) -> str:
    """Normalisasi nama dependency mengikuti gaya PEP 503."""
    match = DEPENDENCY_NAME.match(value.strip())
    if match is None:
        return ""
    return re.sub(r"[-_.]+", "-", match.group(0)).casefold()


def _dependency_sections(config: dict[object, object]) -> list[tuple[str, list[object]]]:
    """Kumpulkan semua daftar dependency yang dideklarasikan."""
    project = _as_mapping(config.get("project"))
    sections: list[tuple[str, list[object]]] = []
    dependencies = project.get("dependencies")
    if isinstance(dependencies, list):
        sections.append(("project.dependencies", dependencies))
    optional = _as_mapping(project.get("optional-dependencies"))
    for extra, entries in optional.items():
        if isinstance(entries, list):
            sections.append((f"project.optional-dependencies.{extra}", entries))
    groups = _as_mapping(config.get("dependency-groups"))
    for group, entries in groups.items():
        if isinstance(entries, list):
            sections.append((f"dependency-groups.{group}", entries))
    return sections


def _iter_strings(value: object) -> Iterator[str]:
    """Hasilkan semua string dan kunci pada struktur TOML secara rekursif."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                yield key
            yield from _iter_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_strings(item)


def _without_importlinter(config: dict[object, object]) -> dict[object, object]:
    """Salin konfigurasi tanpa tabel import-linter agar tidak diperiksa dua kali."""
    clone = dict(config)
    tool = dict(_as_mapping(clone.get("tool")))
    tool.pop("importlinter", None)
    clone["tool"] = tool
    return clone


def _package_mentions(
    config: dict[object, object],
    rule: str,
    message: str,
) -> list[Violation]:
    """Laporkan setiap string konfigurasi yang merujuk paket yang dihapus."""
    findings: list[Violation] = []
    for text in _iter_strings(config):
        for module, pattern in PACKAGE_MENTIONS:
            if pattern.search(text):
                findings.append(Violation("pyproject.toml", 0, rule, f"{message} {module}"))
    return findings


def _config_violations(config: dict[object, object]) -> list[Violation]:
    """Periksa dependency, extra, kontrak, dan rujukan paket import-linter."""
    findings: list[Violation] = []
    optional = _as_mapping(_as_mapping(config.get("project")).get("optional-dependencies"))
    for extra in optional:
        if _normalize_name(str(extra)) in FORBIDDEN_EXTRAS:
            findings.append(
                Violation(
                    "pyproject.toml",
                    0,
                    "forbidden-extra",
                    f"extra {extra} dilarang; fitur PDF/COM sudah dihapus",
                )
            )
    for section, entries in _dependency_sections(config):
        for entry in entries:
            if not isinstance(entry, str):
                continue
            name = _normalize_name(entry)
            if name in FORBIDDEN_DEPENDENCIES:
                findings.append(
                    Violation(
                        "pyproject.toml",
                        0,
                        "forbidden-dependency",
                        f"dependency {name} dilarang di {section}",
                    )
                )
    findings.extend(
        _package_mentions(
            _without_importlinter(config),
            "forbidden-package",
            "pyproject.toml memuat rujukan paket yang sudah dihapus:",
        )
    )
    importlinter = _as_mapping(_as_mapping(config.get("tool")).get("importlinter"))
    for text in _iter_strings(importlinter):
        for module, pattern in PACKAGE_MENTIONS:
            if pattern.search(text):
                findings.append(
                    Violation(
                        "pyproject.toml",
                        0,
                        "forbidden-contract",
                        f"kontrak import-linter menyebut {module}",
                    )
                )
    return findings


def _read_pyproject(root: Path) -> dict[object, object]:
    """Baca pyproject.toml; berkas yang tidak ada dianggap tanpa konfigurasi."""
    path = root / "pyproject.toml"
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise RemovedFeatureError(f"gagal membaca {path}: {exc}") from exc


def check(root: Path = REPO_ROOT) -> Result:
    """Pindai kode, test, tools, dokumen aktif, aset font, dan konfigurasi."""
    root = root.resolve()
    files = _python_files(root)
    documents = _markdown_files(root)
    index = _read_tracked_index(root)
    violations = _path_violations(root, index.files)
    if index.error is not None:
        violations.append(
            Violation(
                ".git",
                0,
                "git-index",
                f"index git tidak dapat dibaca: {index.error}",
            )
        )
    violations.extend(_mermaid_source_violations(root))
    violations.extend(_font_directory_violations(root))
    for path in files:
        display = path.relative_to(root).as_posix()
        violations.extend(_scan_file(path, display))
    for path in documents:
        display = path.relative_to(root).as_posix()
        violations.extend(_scan_markdown_file(path, display))
    violations.extend(_config_violations(_read_pyproject(root)))
    unique: dict[tuple[str, int, str, str], Violation] = {}
    for item in violations:
        unique.setdefault((item.file, item.line, item.rule, item.message), item)
    ordered = tuple(
        sorted(unique.values(), key=lambda item: (item.file, item.line, item.rule, item.message))
    )
    notes: tuple[str, ...] = ()
    if index.skipped:
        notes = ("pemindaian index git dilewati: .git tidak ditemukan",)
    return Result(file_count=len(files) + len(documents), violations=ordered, notes=notes)


def format_targets() -> str:
    """Render daftar target terlarang untuk ``--list``."""
    lines = [f"{'import':10} {module}" for module in FORBIDDEN_IMPORT_ROOTS]
    lines.extend(f"{'path':10} {path}" for path in FORBIDDEN_PATHS)
    lines.append(f"{'mermaid-source':10} berkas berakhiran {MERMAID_SOURCE_SUFFIX}")
    allowed_fonts = ", ".join(sorted(ALLOWED_FONT_DIRECTORIES))
    lines.append(f"{'font-dir':10} {FONT_ASSETS_DIRECTORY}: hanya {allowed_fonts}")
    lines.extend(f"{'dependency':10} {name}" for name in FORBIDDEN_DEPENDENCIES)
    lines.extend(f"{'extra':10} {name}" for name in FORBIDDEN_EXTRAS)
    lines.extend(f"{'package':10} {name}" for name in REMOVED_MODULES)
    lines.append(f"{'contract':10} {FORBIDDEN_CONTRACT_MODULE}")
    lines.extend(f"{'term':10} {rule.term}" for rule in MARKDOWN_RULES)
    historical = ", ".join(path.as_posix() for path in MARKDOWN_HISTORICAL_DIRECTORIES)
    lines.append(f"{'history':10} {historical} (kecuali {MARKDOWN_HISTORICAL_INDEX.as_posix()})")
    return "\n".join(lines)


def _report_payload(result: Result) -> dict[str, object]:
    """Representasi JSON hasil pemindaian."""
    return {
        "files": result.file_count,
        "total": len(result.violations),
        "passed": not result.violations,
        "notes": list(result.notes),
        "violations": [
            {
                "file": item.file,
                "line": item.line,
                "rule": item.rule,
                "message": item.message,
            }
            for item in result.violations
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser CLI tanpa menjalankan pemeriksaan."""
    parser = argparse.ArgumentParser(
        prog="check_removed_features.py",
        description=(
            "Periksa import, path, berkas .mmd, istilah dokumen, aset font, dan konfigurasi "
            "fitur PDF/COM/Mermaid yang dihapus."
        ),
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    parser.add_argument(
        "--list",
        action="store_true",
        dest="list_targets",
        help="cetak target terlarang dan keluar tanpa memindai",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="format keluaran; default text",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.list_targets:
        print(format_targets())
        return 0
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    try:
        result = check(root)
    except RemovedFeatureError as exc:
        print(f"check_removed_features: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(_report_payload(result), ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"Berkas diperiksa: {result.file_count}")
        print(f"Pelanggaran aktif: {len(result.violations)}")
        for note in result.notes:
            print(f"Catatan: {note}")
        for item in result.violations:
            print(f"- {item}")
    return 1 if result.violations else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
