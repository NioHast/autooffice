#!/usr/bin/env python3
"""Pemeriksa struktur kontrak kerja AutoOffice.

Checker memeriksa struktur, bukan mutu: heading wajib, isi bagian, hitungan
baris kasus, keberadaan path kepemilikan, duplikasi kepemilikan, dan ID register
pada kolom tabel. Kelengkapan dan kebenaran isi tetap tanggung jawab reviewer.

Pemakaian:
    python tools/quality/check_lane_contracts.py [akar-repo]

Kode keluar 0 bila bersih, 1 bila ada temuan, dan 2 bila akar repo tidak
ditemukan atau tidak dapat dibaca. Skrip tidak mengakses jaringan dan tidak
menulis berkas.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = Path("docs/dev/lanes")
REGISTER_FILE = Path("docs/dev/audit-register.md")
ARCHIVED_REGISTER_FILE = Path("docs/dev/archive/audit-register.md")
REGISTER_CANDIDATES = (REGISTER_FILE, ARCHIVED_REGISTER_FILE)
INDEX_NAME = "README.md"
TEMPLATE_NAME = "_template.md"
MIN_CASES = 6
CASE_KEYWORDS: tuple[str, ...] = ("gagal", "error", "ditolak", "raise")
ROOT_OWNERSHIP_FILES: frozenset[str] = frozenset({"pyproject.toml", "AGENTS.md", "README.md"})
REQUIRED_SECTIONS: tuple[str, ...] = (
    "Tujuan",
    "Input",
    "Output",
    "Jaminan",
    "Error mode",
    "Matriks kasus",
    "Acceptance",
    "Kepemilikan",
    "Di luar scope",
)
EMPTY_SECTIONS: tuple[str, ...] = (
    "Input",
    "Output",
    "Jaminan",
    "Error mode",
    "Acceptance",
    "Kepemilikan",
    "Di luar scope",
)
VALID_STATUSES: frozenset[str] = frozenset({"aktif", "selesai"})

HEADING_PATTERN = re.compile(r"^ {0,3}(?P<marks>#{1,6})[ \t]+(?P<title>.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE_PATTERN = re.compile(r"^[ \t]*(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
INLINE_CODE_PATTERN = re.compile(r"`([^`\n]+)`")
ID_TOKEN_PATTERN = re.compile(r"(?<![A-Za-z0-9-])([A-FT]-?\d{2})(?![A-Za-z0-9-])")
REGISTER_ID_PATTERN = re.compile(r"[A-FT]-?\d{2}")
SEPARATOR_CELL_PATTERN = re.compile(r"^[:\-]+$")
CASE_ITEM_PATTERN = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
SUFFIX_PATTERN = re.compile(r":\d+$")
SHA_PATTERN = re.compile(r"(?<![0-9A-Za-z])[0-9a-fA-F]{7,40}(?![0-9A-Za-z])")
KNOWN_ID_LIMIT = 20


@dataclass(frozen=True)
class Problem:
    """Satu temuan checker dengan lokasi berkas dan baris."""

    file: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.message}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemeriksaan."""

    file_count: int = 0
    case_count: int = 0
    problems: tuple[Problem, ...] = ()


@dataclass(frozen=True)
class Section:
    """Satu heading level dua dan isi di bawahnya."""

    title: str
    heading_line: int
    lines: tuple[str, ...]


@dataclass(frozen=True)
class LaneEntry:
    """Satu baris tabel indeks kontrak."""

    name: str
    reference: str
    file: str | None
    status: str
    commit: str | None
    line: int


def _table_columns(line: str) -> list[str] | None:
    """Pecah satu baris tabel Markdown menjadi kolom, atau None."""

    content = line.strip()
    if "|" not in content:
        return None
    columns = content.split("|")
    if columns and not columns[0].strip():
        columns = columns[1:]
    if columns and not columns[-1].strip():
        columns = columns[:-1]
    return [column.strip() for column in columns]


def _is_separator(columns: list[str]) -> bool:
    """True bila setiap sel hanya tanda hubung/titik dua, minimal dua hubung."""

    if not columns:
        return False
    return all(
        SEPARATOR_CELL_PATTERN.fullmatch(cell) is not None and cell.count("-") >= 2
        for cell in columns
    )


def _strip_fences(text: str) -> str:
    """Kosongkan isi code fence tanpa mengubah jumlah baris."""

    rows = text.splitlines(keepends=True)
    active: tuple[str, int] | None = None
    for index, line in enumerate(rows):
        match = FENCE_PATTERN.match(line)
        if active is None:
            if match is not None:
                active = (match.group("fence")[0], len(match.group("fence")))
                rows[index] = "\n" if line.endswith("\n") else ""
            continue
        if (
            match is not None
            and match.group("fence")[0] == active[0]
            and len(match.group("fence")) >= active[1]
            and not match.group("info").strip()
        ):
            rows[index] = "\n" if line.endswith("\n") else ""
            active = None
        else:
            rows[index] = "\n" if line.endswith("\n") else ""
    return "".join(rows)


def _split_sections(text: str) -> list[Section]:
    """Kembalikan heading level dua beserta isi sampai heading berikutnya."""

    rows = text.splitlines()
    headings: list[tuple[str, int]] = []
    for index, line in enumerate(rows):
        match = HEADING_PATTERN.match(line)
        if match is not None and len(match.group("marks")) == 2:
            headings.append((match.group("title").strip(), index))
    sections: list[Section] = []
    for position, (title, index) in enumerate(headings):
        stop = headings[position + 1][1] if position + 1 < len(headings) else len(rows)
        sections.append(Section(title, index + 1, tuple(rows[index + 1 : stop])))
    return sections


def _register_path(root: Path) -> Path | None:
    """Pilih register aktif bila ada, lalu register arsip, atau ``None``."""

    for relative in REGISTER_CANDIDATES:
        candidate = root / relative
        if candidate.is_file():
            return candidate
    return None


def _register_missing_message() -> str:
    """Pesan error yang menyebut setiap path register yang dicari."""

    searched = ", ".join(path.as_posix() for path in REGISTER_CANDIDATES)
    return f"register audit tidak ditemukan; dicari: {searched}"


def _register_ids(text: str) -> set[str]:
    """Ambil kumpulan ID dari kolom pertama tabel register audit."""

    ids: set[str] = set()
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        columns = _table_columns(line)
        if not columns:
            continue
        candidate = columns[0].strip().strip("`").strip()
        ids.update(match.group(0) for match in REGISTER_ID_PATTERN.finditer(candidate))
    return ids


def _format_known(ids: set[str]) -> str:
    """Rangkum ID yang dikenal dengan batas jumlah agar pesan tetap wajar."""

    ordered = sorted(ids)
    if len(ordered) <= KNOWN_ID_LIMIT:
        return ", ".join(ordered)
    shown = ", ".join(ordered[:KNOWN_ID_LIMIT])
    return f"{shown}, ... (+{len(ordered) - KNOWN_ID_LIMIT} ID lain)"


def _case_rows(lines: tuple[str, ...]) -> list[str]:
    """Hitung baris kasus dari daftar atau tabel pada bagian Matriks kasus."""

    cases: list[str] = []
    header_seen = False
    for line in lines:
        content = line.strip()
        if not content:
            continue
        if "|" in content:
            columns = _table_columns(content)
            if columns is None or _is_separator(columns):
                continue
            if not header_seen:
                header_seen = True
                continue
            cases.append(content)
            continue
        if CASE_ITEM_PATTERN.match(content):
            cases.append(content)
    return cases


def _check_headings(sections: list[Section], name: str) -> list[Problem]:
    """Pastikan heading wajib lengkap dan berurutan."""

    problems: list[Problem] = []
    titles = [section.title for section in sections]
    seen: set[str] = set()
    for title in titles:
        if title in seen:
            problems.append(Problem(name, 0, f"heading ganda: ## {title}"))
        seen.add(title)
    found = [title for title in titles if title in REQUIRED_SECTIONS]
    missing = [title for title in REQUIRED_SECTIONS if title not in titles]
    for title in missing:
        problems.append(Problem(name, 0, f"heading wajib tidak ditemukan: ## {title}"))
    if not missing and found != list(REQUIRED_SECTIONS):
        problems.append(Problem(name, 0, "urutan heading wajib salah: " + " -> ".join(found)))
    return problems


def _check_empty_sections(by_title: dict[str, Section], name: str) -> list[Problem]:
    """Pastikan bagian tertentu tidak kosong."""

    problems: list[Problem] = []
    for title in EMPTY_SECTIONS:
        section = by_title.get(title)
        if section is None:
            continue
        if not any(line.strip() for line in section.lines):
            problems.append(Problem(name, section.heading_line, f"bagian {title} wajib memuat isi"))
    return problems


def _id_column_values(section: Section) -> list[str] | None:
    """Ambil seluruh sel kolom ID register pada tabel Tujuan."""

    for index, line in enumerate(section.lines):
        columns = _table_columns(line)
        if columns is None:
            continue
        lowered = [column.casefold() for column in columns]
        if "id register" not in lowered:
            continue
        position = lowered.index("id register")
        values: list[str] = []
        for row in section.lines[index + 1 :]:
            cells = _table_columns(row)
            if cells is None:
                break
            if _is_separator(cells):
                continue
            if position < len(cells):
                values.append(cells[position])
        return values
    return None


def _check_ids(section: Section, register: set[str], name: str) -> list[Problem]:
    """Pastikan semua ID di kolom ID register dikenal."""

    values = _id_column_values(section)
    if values is None:
        return [
            Problem(
                name,
                section.heading_line,
                "bagian Tujuan wajib memuat tabel dengan kolom ID register",
            )
        ]
    tokens = sorted(
        {match.group(0) for value in values for match in REGISTER_ID_PATTERN.finditer(value)}
    )
    if not tokens:
        return [
            Problem(
                name,
                section.heading_line,
                "kolom ID register tidak memuat ID",
            )
        ]
    unknown = [token for token in tokens if token not in register]
    if not unknown:
        return []
    return [
        Problem(
            name,
            section.heading_line,
            f"ID register tidak dikenal: {', '.join(unknown)}; "
            f"dikenal di register: {_format_known(register)}",
        )
    ]


def _marker_after(line: str, position: int) -> str | None:
    """Baca penanda (baru) atau (dihapus) setelah satu code span."""

    tail = line[position:].lstrip()
    if tail.startswith("(baru)"):
        return "baru"
    if tail.startswith("(dihapus)"):
        return "dihapus"
    return None


def _strip_suffix(value: str) -> str:
    """Buang akhiran :baris atau ::nama_test sebelum memeriksa path."""

    if "::" in value:
        value = value.split("::", 1)[0]
    return SUFFIX_PATTERN.sub("", value)


def _check_ownership(
    section: Section,
    root: Path,
    name: str,
) -> tuple[list[Problem], list[tuple[str, int]]]:
    """Periksa bentuk path kepemilikan, bukan keberadaan penanda khusus."""

    problems: list[Problem] = []
    owned: list[tuple[str, int]] = []
    has_path = False
    for offset, line in enumerate(section.lines):
        for match in INLINE_CODE_PATTERN.finditer(line):
            value = _strip_suffix(match.group(1).strip())
            if "/" not in value and value not in ROOT_OWNERSHIP_FILES:
                continue
            has_path = True
            marker = _marker_after(line, match.end())
            line_number = section.heading_line + offset + 1
            owned.append((value, line_number))
            if marker in {"baru", "dihapus"}:
                continue
            if "/**" in value:
                prefix = value.split("/**", 1)[0]
                if not prefix or not (root / prefix).is_dir():
                    problems.append(
                        Problem(name, line_number, f"glob kepemilikan bukan direktori: {value}")
                    )
                continue
            if not (root / value).exists():
                problems.append(
                    Problem(
                        name,
                        line_number,
                        f"path kepemilikan tidak ditemukan: {value}; tambahkan (baru) "
                        "bila file akan dibuat lane ini, atau (dihapus) bila akan dihapus",
                    )
                )
    if not has_path:
        problems.append(
            Problem(
                name,
                section.heading_line,
                "bagian Kepemilikan wajib memuat minimal satu path",
            )
        )
    return problems, owned


def _check_contract(
    text: str,
    name: str,
    root: Path,
    register: set[str],
) -> tuple[list[Problem], int, list[tuple[str, int]]]:
    """Periksa satu kontrak dan kembalikan temuan, kasus, serta kepemilikan."""

    sections = _split_sections(_strip_fences(text))
    by_title: dict[str, Section] = {}
    for section in sections:
        by_title.setdefault(section.title, section)
    problems = _check_headings(sections, name)
    problems.extend(_check_empty_sections(by_title, name))
    cases = 0
    matrix = by_title.get("Matriks kasus")
    if matrix is not None:
        rows = _case_rows(matrix.lines)
        cases = len(rows)
        has_keyword = any(keyword in "\n".join(rows).casefold() for keyword in CASE_KEYWORDS)
        if cases < MIN_CASES or not has_keyword:
            problems.append(
                Problem(
                    name,
                    matrix.heading_line,
                    f"bagian Matriks kasus memuat {cases} baris; syarat minimal "
                    f"{MIN_CASES} baris dan minimal satu baris memuat "
                    "'gagal', 'error', 'ditolak', atau 'raise'",
                )
            )
    objective = by_title.get("Tujuan")
    if objective is not None:
        problems.extend(_check_ids(objective, register, name))
    ownership = by_title.get("Kepemilikan")
    owned: list[tuple[str, int]] = []
    if ownership is not None:
        findings, owned = _check_ownership(ownership, root, name)
        problems.extend(findings)
    return problems, cases, owned


def _entry_path(contracts: Path, file: str) -> Path:
    """Ubah kolom file indeks menjadi path di direktori kontrak."""

    relative = Path(file)
    if relative.parts[:3] == ("docs", "dev", "lanes"):
        return contracts.parents[2] / relative
    return contracts / relative


def _read_index(
    path: Path,
    root: Path,
) -> tuple[list[LaneEntry], list[Problem]]:
    """Baca tabel indeks kontrak beserta status dan commit merge."""

    entries: list[LaneEntry] = []
    problems: list[Problem] = []
    name = path.relative_to(root).as_posix()
    saw_header = False
    content = _strip_fences(path.read_text(encoding="utf-8"))
    for number, line in enumerate(content.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        columns = _table_columns(line)
        if not columns or _is_separator(columns):
            continue
        if columns[0].strip().casefold() == "lane":
            saw_header = True
            continue
        if len(columns) < 3:
            problems.append(Problem(name, number, "baris indeks kontrak tidak lengkap"))
            continue
        reference = columns[1].strip()
        span = INLINE_CODE_PATTERN.search(reference)
        file: str | None = None
        if span is not None:
            file = span.group(1).strip()
        elif reference.endswith(".md") and "/" not in reference:
            file = reference
        status = columns[2].strip().casefold()
        if status not in VALID_STATUSES:
            problems.append(
                Problem(
                    name,
                    number,
                    f"status tidak dikenal: {status or '(kosong)'}; pilih aktif atau selesai",
                )
            )
        sha = SHA_PATTERN.search(reference)
        entries.append(
            LaneEntry(
                columns[0].strip(),
                reference,
                file,
                status,
                sha.group(0) if sha is not None else None,
                number,
            )
        )
    if not entries:
        problems.append(Problem(name, 0, "indeks kontrak tidak memuat baris tabel"))
    if not saw_header:
        problems.append(Problem(name, 0, "indeks kontrak wajib memuat kolom Lane"))
    return entries, problems


def check(root: Path = REPO_ROOT) -> Result:
    """Periksa indeks dan seluruh kontrak kerja aktif di bawah akar repo.

    Register audit hanya wajib bila indeks memuat kontrak aktif; kontrak selesai
    tidak merujuk ID register.
    """

    root = root.resolve()
    contracts = root / CONTRACTS_DIR
    if not contracts.is_dir():
        return Result(
            problems=(Problem(CONTRACTS_DIR.as_posix(), 0, "direktori kontrak tidak ditemukan"),)
        )
    index_path = contracts / INDEX_NAME
    if not index_path.is_file():
        return Result(
            problems=(
                Problem(
                    (CONTRACTS_DIR / INDEX_NAME).as_posix(),
                    0,
                    "indeks kontrak tidak ditemukan",
                ),
            )
        )
    entries, problems = _read_index(index_path, root)
    register: set[str] = set()
    if any(entry.status != "selesai" for entry in entries):
        register_path = _register_path(root)
        if register_path is None:
            return Result(
                problems=(
                    Problem(
                        REGISTER_FILE.as_posix(),
                        0,
                        _register_missing_message(),
                    ),
                )
            )
        register = _register_ids(register_path.read_text(encoding="utf-8"))
    file_count = 0
    case_count = 0
    listed: set[str] = set()
    owners: dict[str, tuple[str, int]] = {}
    for entry in entries:
        if entry.file is not None:
            listed.add(Path(entry.file).name)
        if entry.status == "selesai":
            if entry.commit is None:
                problems.append(
                    Problem(
                        (CONTRACTS_DIR / INDEX_NAME).as_posix(),
                        entry.line,
                        "baris selesai wajib mencantumkan commit merge "
                        "(`main @ <sha>` atau `<sha>`)",
                    )
                )
            continue
        if entry.file is None:
            problems.append(
                Problem(
                    (CONTRACTS_DIR / INDEX_NAME).as_posix(),
                    entry.line,
                    "baris aktif wajib mencantumkan file kontrak",
                )
            )
            continue
        path = _entry_path(contracts, entry.file)
        if not path.is_file():
            problems.append(
                Problem(
                    (CONTRACTS_DIR / INDEX_NAME).as_posix(),
                    entry.line,
                    f"kontrak aktif tidak ditemukan: {entry.file}",
                )
            )
            continue
        name = path.relative_to(root).as_posix()
        findings, cases, owned = _check_contract(
            path.read_text(encoding="utf-8"),
            name,
            root,
            register,
        )
        file_count += 1
        case_count += cases
        problems.extend(findings)
        for value, line_number in owned:
            previous = owners.get(value)
            if previous is not None and previous[0] != name:
                problems.append(
                    Problem(
                        name,
                        line_number,
                        f"kepemilikan ganda: {value} dimiliki {previous[0]} dan {name}",
                    )
                )
            else:
                owners[value] = (name, line_number)
    for path in sorted(contracts.glob("*.md")):
        if path.name in {TEMPLATE_NAME, INDEX_NAME} or path.name in listed:
            continue
        problems.append(
            Problem(
                path.relative_to(root).as_posix(),
                0,
                "kontrak tidak terdaftar di indeks kontrak",
            )
        )
    return Result(file_count, case_count, tuple(problems))


def main(argv: list[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""

    parser = argparse.ArgumentParser(
        prog="check_lane_contracts.py",
        description=(
            "Periksa struktur kontrak kerja: heading, kasus, kepemilikan, dan ID register."
        ),
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    try:
        result = check(root)
    except OSError as exc:
        print(f"check_lane_contracts: {exc}", file=sys.stderr)
        return 2
    print(f"Kontrak diperiksa: {result.file_count}")
    print(f"Kasus matriks diperiksa: {result.case_count}")
    print(f"Pelanggaran: {len(result.problems)}")
    for problem in sorted(result.problems, key=lambda item: (item.file, item.line, item.message)):
        print(f"- {problem}")
    return 1 if result.problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
