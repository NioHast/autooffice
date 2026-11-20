#!/usr/bin/env python3
"""Pemeriksa referensi path dan kode error di dokumentasi AutoOffice.

Checker memindai ``AGENTS.md``, ``README.md`` akar, dan ``docs/**/*.md`` di luar
``docs/dev/archive`` serta di luar code fence. Dua kelas referensi diperiksa:

1. Path repo yang ditulis di dalam inline code. Sebuah span hanya dianggap path
   repo bila diawali ``src/``, ``docs/``, ``tests/``, ``tools/``, ``examples/``,
   ``archive/``, atau persis ``AGENTS.md``, ``README.md``, ``pyproject.toml``,
   ``uv.lock``, ``pytest.ini``, ``LICENSE``, ``AUTO_OFFICE_PLAN.md``, dan
   ``AUTO_OFFICE_EXECUTION_LOG.md``. Path diresolusi relatif terhadap direktori
   dokumen dan akar repo; referensi hidup bila salah satu lokasi ada. Akhiran
   ``:baris``, anchor ``#...``, dan pemilih pytest ``::test...`` dilepas sebelum
   awalan diperiksa. Path contoh seperti ``gambar/logo.png`` atau
   ``out/Tugas.docx`` tidak memakai awalan repo sehingga tidak diperiksa.
2. Kode error berbentuk ``^[A-Z][A-Z0-9]*-[A-Z0-9-]+$``. Kode nyata dikumpulkan
   dari literal string di ``src/**/*.py`` dengan pola yang sama. Setiap kode di
   dokumen wajib ada di kode; kode yang hanya ada di kode tidak wajib
   terdokumentasi.

Pemakaian:
    python tools/quality/check_doc_refs.py [akar-repo]

Kode keluar 0 bila bersih, 1 bila ada pelanggaran, dan 2 bila akar repo tidak
ditemukan. Skrip tidak mengakses jaringan dan tidak menulis berkas.
"""

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT_DOCUMENTS: tuple[Path, ...] = (Path("AGENTS.md"), Path("README.md"))
DOCS_DIR = Path("docs")
ARCHIVE_DIR = Path("docs/dev/archive")
PATH_PREFIXES: tuple[str, ...] = (
    "src/",
    "docs/",
    "tests/",
    "tools/",
    "examples/",
    "archive/",
)
EXACT_PATHS: frozenset[str] = frozenset(
    {
        "AGENTS.md",
        "README.md",
        "pyproject.toml",
        "uv.lock",
        "pytest.ini",
        "LICENSE",
        "AUTO_OFFICE_PLAN.md",
        "AUTO_OFFICE_EXECUTION_LOG.md",
    }
)
FENCE_PATTERN = re.compile(r"^[ \t]*(?P<pagar>`{3,}|~{3,})(?P<info>.*)$")
INLINE_CODE_PATTERN = re.compile(r"(?P<ticks>`+)(?P<code>[^\n]+?)(?P=ticks)")
ERROR_CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*-[A-Z0-9-]+$")
LINE_SUFFIX_PATTERN = re.compile(r":\d+(?:-\d+)?$")
GLOB_TOKENS: frozenset[str] = frozenset("*?[]{}<>")


@dataclass(frozen=True)
class Violation:
    """Satu referensi mati dengan lokasi berkas dan baris."""

    file: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.message}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemindaian."""

    file_count: int = 0
    violations: tuple[Violation, ...] = ()


def _document_files(root: Path) -> list[Path]:
    """Daftar dokumen aktif yang diperiksa secara deterministik."""
    archive = (root / ARCHIVE_DIR).resolve()
    candidates = [root / document for document in ROOT_DOCUMENTS]
    directory = root / DOCS_DIR
    if directory.is_dir():
        candidates.extend(sorted(directory.rglob("*.md")))
    selected: dict[Path, None] = {}
    for path in candidates:
        if not path.is_file() or path.is_relative_to(archive):
            continue
        selected[path] = None
    return sorted(selected, key=lambda item: item.relative_to(root).as_posix())


def _outside_fence_lines(text: str) -> list[tuple[int, str]]:
    """Kembalikan baris di luar code fence beserta nomor baris aslinya."""
    result: list[tuple[int, str]] = []
    active: tuple[str, int] | None = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE_PATTERN.match(line)
        if active is None:
            if match is not None:
                active = (match.group("pagar")[0], len(match.group("pagar")))
                continue
            result.append((number, line))
            continue
        if (
            match is not None
            and match.group("pagar")[0] == active[0]
            and len(match.group("pagar")) >= active[1]
            and not match.group("info").strip()
        ):
            active = None
    return result


def _path_candidate(span: str) -> str | None:
    """Kembalikan path repo dari isi inline code, atau None bila bukan path.

    Akhiran baris (``:12`` atau ``:12-18``), anchor Markdown, dan pemilih node
    pytest (``::test_nama``) dilepas karena semuanya merujuk berkas yang sama.
    Path yang memuat segmen ``out/`` dilewati: direktori itu berisi artefak
    build yang memang belum ada di pohon kerja.
    """
    candidate = span.strip()
    if not candidate or any(character.isspace() for character in candidate):
        return None
    candidate = candidate.split("::", 1)[0].split("#", 1)[0]
    candidate = LINE_SUFFIX_PATTERN.sub("", candidate)
    if not candidate:
        return None
    if candidate not in EXACT_PATHS and not candidate.startswith(PATH_PREFIXES):
        return None
    if any(token in candidate for token in GLOB_TOKENS) or "..." in candidate:
        return None
    if "out" in Path(candidate).parts:
        return None
    return candidate


def _path_exists(root: Path, document: Path, candidate: str) -> bool:
    """True bila path ada relatif terhadap dokumen atau akar repo."""
    try:
        if (document.parent / candidate).exists():
            return True
        return (root / candidate).exists()
    except OSError:
        return False


def _source_error_codes(root: Path) -> frozenset[str]:
    """Kumpulkan kode error dari literal string di ``src/**/*.py``."""
    codes: set[str] = set()
    source = root / "src"
    if not source.is_dir():
        return frozenset()
    for path in sorted(source.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        except OSError, SyntaxError, UnicodeDecodeError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            if ERROR_CODE_PATTERN.fullmatch(node.value):
                codes.add(node.value)
    return frozenset(codes)


def _scan_document(
    root: Path,
    document: Path,
    known_codes: frozenset[str],
) -> list[Violation]:
    """Periksa path dan kode error pada satu dokumen Markdown."""
    display = document.relative_to(root).as_posix()
    try:
        text = document.read_text(encoding="utf-8")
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
    for number, line in _outside_fence_lines(text):
        for match in INLINE_CODE_PATTERN.finditer(line):
            span = match.group("code").strip()
            candidate = _path_candidate(span)
            if candidate is not None and not _path_exists(root, document, candidate):
                findings.append(
                    Violation(
                        display,
                        number,
                        "dead-path",
                        f"path repo tidak ditemukan: `{candidate}`",
                    )
                )
            if ERROR_CODE_PATTERN.fullmatch(span) and span not in known_codes:
                findings.append(
                    Violation(
                        display,
                        number,
                        "unknown-error-code",
                        f"kode error tidak ada di src/**/*.py: `{span}`",
                    )
                )
    return findings


def check(root: Path = REPO_ROOT) -> Result:
    """Pindai dokumen aktif dan kembalikan semua referensi mati."""
    root = root.resolve()
    documents = _document_files(root)
    known_codes = _source_error_codes(root)
    findings: list[Violation] = []
    for document in documents:
        findings.extend(_scan_document(root, document, known_codes))
    unique: dict[tuple[str, int, str, str], Violation] = {}
    for item in findings:
        unique.setdefault((item.file, item.line, item.rule, item.message), item)
    ordered = tuple(
        sorted(unique.values(), key=lambda item: (item.file, item.line, item.rule, item.message))
    )
    return Result(file_count=len(documents), violations=ordered)


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser CLI tanpa menjalankan pemeriksaan."""
    parser = argparse.ArgumentParser(
        prog="check_doc_refs.py",
        description="Periksa path repo dan kode error yang dirujuk dokumentasi.",
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    result = check(root)
    print(f"Dokumen diperiksa: {result.file_count}")
    if result.violations:
        print(f"Referensi mati: {len(result.violations)}")
        for item in result.violations:
            print(f"- {item}")
        return 1
    print("Referensi mati: 0")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
