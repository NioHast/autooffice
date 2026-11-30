#!/usr/bin/env python3
"""Pemeriksa konsistensi kontrak kode AutoOffice.

Checker memuat setiap modul di ``src/autooffice/docx/contracts`` dan
``src/autooffice/deck/contracts`` kecuali ``__init__``, memastikan modul
mengekspor ``CONTRACT``, lalu memeriksa nama jalur kerja, cakupan berkas,
invarian, kode error, budget, jumlah kasus, dan kesesuaian jumlah kasus dengan
dokumen kontraknya. Invarian kontrak yang sudah implemented dijalankan agar
nilai yang salah menggagalkan gate, bukan hanya dicek callable-nya. Beberapa
modul kontrak boleh berbagi satu jalur kerja; dokumen jalur tersebut memuat
jumlah kasus gabungannya.

Setiap ``ConfigKey`` juga diperiksa terhadap schema nyata ``DocumentConfig``:
path bertitik wajib dikenal validator front matter, dan ``negative_case`` wajib
menamai ``Case`` pada kontrak yang sama. ``literals`` hanya boleh diisi bila
setiap literal punya alasan eksplisit di ``literal_reasons``.

Pemakaian:
    python tools/quality/check_contracts.py [akar-repo]

Kode keluar 0 bila bersih, 1 bila ada pelanggaran, dan 2 bila akar repo atau
direktori kontrak tidak ditemukan. Skrip tidak mengakses jaringan dan tidak
menulis berkas.
"""

import argparse
import importlib.util
import re
import sys
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_DIRS: tuple[Path, ...] = (
    Path("src/autooffice/docx/contracts"),
    Path("src/autooffice/deck/contracts"),
)
DOCS_DIR = Path("docs/dev/lanes")
ARCHIVE_DOCS_DIR = Path("docs/dev/archive/lanes")
MODULE_INIT = "__init__.py"
MIN_CASES = 6
CONFIG_PROBE = ("probe",)
BASE_FRONT_MATTER: dict[str, object] = {
    "titles": {"toc": "DAFTAR ISI"},
    "captions": {"enabled": False},
}

HEADING_PATTERN = re.compile(r"^(?P<marks>#{1,6})[ \t]+(?P<title>.+?)[ \t]*$")
FENCE_PATTERN = re.compile(r"^[ \t]*(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
SEPARATOR_CELL_PATTERN = re.compile(r"^:?-{2,}:?$")
CASE_ITEM_PATTERN = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


class ContractPathError(Exception):
    """Akar repo atau direktori kontrak tidak dapat dibaca."""


@dataclass(frozen=True)
class Problem:
    """Satu pelanggaran kontrak dengan lokasi berkas dan pesan."""

    file: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}: {self.message}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemeriksaan kontrak."""

    contract_count: int = 0
    case_count: int = 0
    config_count: int = 0
    literal_count: int = 0
    problems: tuple[Problem, ...] = ()


def _module_paths(root: Path) -> tuple[tuple[str, Path], ...]:
    """Kembalikan modul kontrak dari kedua domain secara deterministik."""
    modules: list[tuple[str, Path]] = []
    for relative in CONTRACT_DIRS:
        directory = root / relative
        if not directory.is_dir():
            continue
        modules.extend(
            (f"{relative.as_posix()}/{path.name}", path)
            for path in sorted(directory.glob("*.py"))
            if path.name != MODULE_INIT
        )
    return tuple(modules)


def _missing_dirs(root: Path) -> tuple[Path, ...]:
    """Direktori kontrak wajib yang tidak ditemukan."""
    return tuple(relative for relative in CONTRACT_DIRS if not (root / relative).is_dir())


def _load_module(path: Path) -> ModuleType:
    """Muat satu modul kontrak dari path tanpa mengubah paket terpasang."""
    name = f"_autooffice_contract_{path.parent.parent.name}_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"spec modul tidak tersedia: {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


def _is_safe_lane_name(value: str) -> bool:
    """True bila nama jalur aman dipakai sebagai nama berkas dokumen."""
    return (
        bool(value)
        and value.strip() == value
        and value not in {".", ".."}
        and "/" not in value
        and "\\" not in value
    )


def _is_repo_relative(value: str) -> bool:
    """True bila nilai adalah path relatif repo dengan pemisah POSIX."""
    if not value or value.strip() != value or "\\" in value:
        return False
    path = Path(value)
    if path.is_absolute() or path.drive or path.root:
        return False
    if not path.parts:
        return False
    return all(part not in {"", ".", ".."} for part in path.parts)


def _scope_exists(root: Path, value: str) -> bool:
    """True bila path atau pola glob cakupan ada di repo."""
    if any(token in value for token in "*?["):
        return any(root.glob(value))
    return (root / value).exists()


def _is_exception_type(value: object) -> bool:
    """True bila nilai adalah tipe exception yang valid untuk ``expect``."""
    return isinstance(value, type) and issubclass(value, Exception)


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
            active = None
        rows[index] = "\n" if line.endswith("\n") else ""
    return "".join(rows)


def _table_cells(line: str) -> list[str] | None:
    """Pecah satu baris tabel Markdown menjadi sel, atau None."""
    content = line.strip()
    if "|" not in content:
        return None
    columns = content.split("|")
    if columns and not columns[0].strip():
        columns = columns[1:]
    if columns and not columns[-1].strip():
        columns = columns[:-1]
    return [column.strip() for column in columns]


def _is_separator(cells: list[str]) -> bool:
    """True bila semua sel adalah pemisah tabel Markdown."""
    return bool(cells) and all(SEPARATOR_CELL_PATTERN.fullmatch(cell) for cell in cells)


def _matrix_case_count(text: str) -> int | None:
    """Hitung baris kasus pada bagian ``Matriks kasus`` atau None."""
    lines = _strip_fences(text).splitlines()
    start: int | None = None
    for index, line in enumerate(lines):
        match = HEADING_PATTERN.match(line)
        if (
            match is not None
            and len(match.group("marks")) == 2
            and match.group("title").strip() == "Matriks kasus"
        ):
            start = index + 1
            break
    if start is None:
        return None
    count = 0
    header_seen = False
    for line in lines[start:]:
        match = HEADING_PATTERN.match(line)
        if match is not None and len(match.group("marks")) <= 2:
            break
        content = line.strip()
        if not content:
            continue
        if content.startswith("|"):
            cells = _table_cells(content)
            if cells is None or _is_separator(cells):
                continue
            if not header_seen:
                header_seen = True
                continue
            count += 1
        elif CASE_ITEM_PATTERN.match(content):
            count += 1
    return count


def _validate_scope(contract: Contract, display: str, root: Path) -> list[Problem]:
    """Periksa cakupan path relatif dan keberadaannya bila sudah diimplementasi."""
    if not isinstance(contract.scope, tuple) or not contract.scope:
        return [Problem(display, "scope wajib tuple path relatif tidak kosong")]
    problems: list[Problem] = []
    seen: set[str] = set()
    for value in contract.scope:
        if not isinstance(value, str) or not _is_repo_relative(value):
            problems.append(Problem(display, f"scope bukan path relatif repo: {value!r}"))
            continue
        if value in seen:
            problems.append(Problem(display, f"scope ganda: {value}"))
            continue
        seen.add(value)
        if contract.implemented and not _scope_exists(root, value):
            problems.append(Problem(display, f"scope belum ada padahal implemented=True: {value}"))
    return problems


def _validate_invariants(contract: Contract, display: str) -> list[Problem]:
    """Periksa invarian bernama dan callable."""
    if not isinstance(contract.invariants, tuple) or not contract.invariants:
        return [Problem(display, "invariants wajib tuple Invariant tidak kosong")]
    problems: list[Problem] = []
    seen: set[str] = set()
    for invariant in contract.invariants:
        if not isinstance(invariant, Invariant):
            problems.append(Problem(display, f"invariant bukan Invariant: {invariant!r}"))
            continue
        if not isinstance(invariant.name, str) or not invariant.name.strip():
            problems.append(Problem(display, "nama invariant wajib tidak kosong"))
        elif invariant.name in seen:
            problems.append(Problem(display, f"invariant ganda: {invariant.name}"))
        else:
            seen.add(invariant.name)
        if not callable(invariant.check):
            problems.append(Problem(display, f"invariant tidak callable: {invariant.name}"))
            continue
        if not contract.implemented:
            continue
        try:
            value = invariant.check()
        except Exception as error:  # noqa: BLE001
            problems.append(
                Problem(
                    display,
                    f"invariant {invariant.name} error: {type(error).__name__}: {error}",
                )
            )
            continue
        if not value:
            problems.append(Problem(display, f"invariant gagal: {invariant.name}"))
    return problems


def _validate_error_codes(contract: Contract, display: str) -> list[Problem]:
    """Periksa daftar kode error kontrak."""
    if not isinstance(contract.error_codes, tuple) or not contract.error_codes:
        return [Problem(display, "error_codes wajib tuple kode tidak kosong")]
    problems: list[Problem] = []
    seen: set[str] = set()
    for code in contract.error_codes:
        if not isinstance(code, str) or not code.strip() or code.strip() != code:
            problems.append(Problem(display, f"kode error tidak valid: {code!r}"))
        elif code in seen:
            problems.append(Problem(display, f"kode error ganda: {code}"))
        else:
            seen.add(code)
    return problems


def _validate_cases(contract: Contract, display: str) -> list[Problem]:
    """Periksa jumlah, nama, callable, dan kasus error."""
    if not isinstance(contract.cases, tuple):
        return [Problem(display, "cases wajib tuple Case")]
    problems: list[Problem] = []
    if len(contract.cases) < MIN_CASES:
        problems.append(Problem(display, f"kasus {len(contract.cases)}; minimal {MIN_CASES}"))
    known_codes = contract.error_codes if isinstance(contract.error_codes, tuple) else ()
    names: set[str] = set()
    has_error = False
    for case in contract.cases:
        if not isinstance(case, Case):
            problems.append(Problem(display, f"kasus bukan Case: {case!r}"))
            continue
        if not isinstance(case.name, str) or not case.name.strip():
            problems.append(Problem(display, "nama kasus wajib tidak kosong"))
        elif case.name in names:
            problems.append(Problem(display, f"nama kasus ganda: {case.name}"))
        else:
            names.add(case.name)
        if not callable(case.given):
            problems.append(Problem(display, f"given kasus tidak callable: {case.name}"))
        if _is_exception_type(case.expect) or case.error_code is not None:
            has_error = True
        if case.error_code is not None:
            if not isinstance(case.error_code, str) or not case.error_code.strip():
                problems.append(Problem(display, f"error_code kasus tidak valid: {case.name}"))
            elif case.error_code not in known_codes:
                problems.append(
                    Problem(
                        display,
                        f"error_code kasus {case.name} tidak ada di error_codes: {case.error_code}",
                    )
                )
    if not has_error:
        problems.append(
            Problem(
                display,
                "minimal satu kasus wajib memakai expect exception atau error_code",
            )
        )
    return problems


def _document_config_fields() -> frozenset[str]:
    """Field publik ``DocumentConfig`` yang boleh menjadi segmen path pertama."""
    from dataclasses import fields

    from autooffice.docx.config.schema import DocumentConfig

    return frozenset(item.name for item in fields(DocumentConfig))


def _assign_path(front_matter: dict[str, object], parts: tuple[str, ...], value: object) -> None:
    """Tulis nilai pada path bertitik ke mapping front matter sintetis."""
    current = front_matter
    for part in parts[:-1]:
        nested = current.get(part)
        if not isinstance(nested, dict):
            nested = {}
            current[part] = nested
        current = nested
    current[parts[-1]] = value


def _config_path_known(path: str) -> bool:
    """True bila validator schema mengenali ``path`` sebagai kunci front matter.

    Nilai probe sengaja bertipe salah: kunci yang dikenal akan ditolak dengan
    ``CONFIG-TYPE``, sedangkan kunci yang sudah dihapus ditolak dengan
    ``CONFIG-UNKNOWN-KEY``. Dengan begitu checker membaca perilaku
    ``DocumentConfig`` yang sebenarnya, bukan daftar salinan manual.
    """
    from autooffice.docx.config.schema import validate_front_matter
    from autooffice.docx.errors import ConfigError

    parts = tuple(path.split("."))
    if not path or any(not part.strip() for part in parts):
        return False
    if parts[0] not in _document_config_fields():
        return False
    front_matter = deepcopy(BASE_FRONT_MATTER)
    _assign_path(front_matter, parts, CONFIG_PROBE)
    try:
        validate_front_matter(front_matter)
    except ConfigError as error:
        return error.code != "CONFIG-UNKNOWN-KEY"
    return False


def _case_names(contract: Contract) -> frozenset[str]:
    """Nama kasus valid pada satu kontrak."""
    if not isinstance(contract.cases, tuple):
        return frozenset()
    return frozenset(
        case.name
        for case in contract.cases
        if isinstance(case, Case) and isinstance(case.name, str)
    )


def _validate_config(contract: Contract, display: str) -> list[Problem]:
    """Periksa path schema dan kasus negatif setiap ``ConfigKey``."""
    if not isinstance(contract.config, tuple):
        return [Problem(display, "config wajib tuple ConfigKey")]
    problems: list[Problem] = []
    cases = _case_names(contract)
    seen: set[str] = set()
    for entry in contract.config:
        if not isinstance(entry, ConfigKey):
            problems.append(Problem(display, f"config bukan ConfigKey: {entry!r}"))
            continue
        for label, value in (
            ("path", entry.path),
            ("owner", entry.owner),
            ("required_when", entry.required_when),
            ("negative_case", entry.negative_case),
        ):
            if not isinstance(value, str) or not value.strip():
                problems.append(Problem(display, f"ConfigKey.{label} wajib teks tidak kosong"))
        if not isinstance(entry.path, str) or not entry.path.strip():
            continue
        if entry.path in seen:
            problems.append(Problem(display, f"ConfigKey.path ganda: {entry.path}"))
            continue
        seen.add(entry.path)
        if not _config_path_known(entry.path):
            problems.append(Problem(display, f"ConfigKey.path tidak ada di schema: {entry.path}"))
        if entry.negative_case not in cases:
            problems.append(
                Problem(
                    display,
                    f"ConfigKey.negative_case tidak ada di cases: {entry.negative_case}",
                )
            )
    return problems


def _validate_literals(contract: Contract, display: str) -> list[Problem]:
    """Periksa bahwa literal tampilan yang diizinkan punya alasan eksplisit."""
    if not isinstance(contract.literals, tuple):
        return [Problem(display, "literals wajib tuple teks")]
    if not isinstance(contract.literal_reasons, Mapping):
        return [Problem(display, "literal_reasons wajib mapping teks ke alasan")]
    problems: list[Problem] = []
    for literal in contract.literals:
        if not isinstance(literal, str) or not literal.strip():
            problems.append(Problem(display, f"literal tidak valid: {literal!r}"))
            continue
        reason = contract.literal_reasons.get(literal)
        if not isinstance(reason, str) or not reason.strip():
            problems.append(Problem(display, f"literal tanpa alasan: {literal!r}"))
    return problems


def _validate_document(
    lane: str,
    contracts: tuple[Contract, ...],
    display: str,
    root: Path,
) -> list[Problem]:
    """Periksa dokumen satu jalur kerja dan jumlah kasus gabungannya."""
    path = root / DOCS_DIR / f"{lane}.md"
    if not path.is_file():
        # Kontrak selesai dipindahkan ke arsip; dokumen arsip tetap diverifikasi.
        archived = root / ARCHIVE_DOCS_DIR / f"{lane}.md"
        if archived.is_file():
            path = archived
    relative = path.relative_to(root).as_posix()
    if not path.is_file():
        return [Problem(display, f"dokumen kontrak tidak ditemukan: {relative}")]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        return [Problem(display, f"dokumen kontrak tidak dapat dibaca: {relative}: {error}")]
    problems: list[Problem] = []
    if lane not in text:
        problems.append(Problem(display, f"dokumen {relative} wajib memuat nama jalur {lane}"))
    expected = sum(len(contract.cases) for contract in contracts)
    rows = _matrix_case_count(text)
    if rows is None:
        problems.append(Problem(display, f"dokumen {relative} wajib memuat bagian Matriks kasus"))
    elif rows != expected:
        problems.append(
            Problem(
                display,
                f"jumlah kasus dokumen {relative} ({rows}) tidak sama dengan kode ({expected})",
            )
        )
    return problems


def _validate_contract(
    contract: Contract,
    display: str,
    root: Path,
    seen_lanes: dict[str, Contract],
) -> list[Problem]:
    """Periksa satu kontrak tanpa memeriksa dokumen jalurnya."""
    problems: list[Problem] = []
    lane = contract.lane
    if not isinstance(lane, str) or not _is_safe_lane_name(lane):
        problems.append(Problem(display, f"lane wajib nama aman tidak kosong: {lane!r}"))
    else:
        previous = seen_lanes.get(lane)
        if previous is None:
            seen_lanes[lane] = contract
        elif not (previous.shared_lane and contract.shared_lane):
            problems.append(Problem(display, f"lane ganda: {lane} sudah dipakai kontrak lain"))
    problems.extend(_validate_scope(contract, display, root))
    problems.extend(_validate_invariants(contract, display))
    problems.extend(_validate_error_codes(contract, display))
    problems.extend(_validate_cases(contract, display))
    problems.extend(_validate_config(contract, display))
    problems.extend(_validate_literals(contract, display))
    if contract.budget_ms is not None and (
        not isinstance(contract.budget_ms, int) or contract.budget_ms <= 0
    ):
        problems.append(Problem(display, "budget_ms wajib int positif atau None"))
    return problems


def check(root: Path = REPO_ROOT) -> Result:
    """Periksa seluruh kontrak dan dokumennya; kembalikan temuan."""
    root = root.resolve()
    if not root.is_dir():
        raise ContractPathError(f"akar repo tidak ditemukan: {root}")
    paths = _module_paths(root)
    problems: list[Problem] = [
        Problem(relative.as_posix(), "direktori kontrak tidak ditemukan")
        for relative in _missing_dirs(root)
    ]
    contracts: list[Contract] = []
    seen_lanes: dict[str, Contract] = {}
    lane_contracts: dict[str, list[Contract]] = {}
    lane_displays: dict[str, str] = {}
    for display, path in paths:
        try:
            module = _load_module(path)
        except Exception as error:  # noqa: BLE001
            problems.append(Problem(display, f"modul tidak dapat diimpor: {error}"))
            continue
        exported = getattr(module, "CONTRACT", None)
        if exported is None:
            problems.append(Problem(display, "modul wajib mengekspor CONTRACT"))
            continue
        if not isinstance(exported, Contract):
            problems.append(
                Problem(
                    display,
                    f"CONTRACT harus Contract, bukan {type(exported).__name__}",
                )
            )
            continue
        contracts.append(exported)
        problems.extend(_validate_contract(exported, display, root, seen_lanes))
        lane = exported.lane
        if isinstance(lane, str) and _is_safe_lane_name(lane):
            lane_contracts.setdefault(lane, []).append(exported)
            lane_displays.setdefault(lane, display)
    for lane in sorted(lane_contracts):
        problems.extend(
            _validate_document(
                lane,
                tuple(lane_contracts[lane]),
                lane_displays[lane],
                root,
            )
        )
    if not contracts and not problems:
        problems.append(Problem(CONTRACT_DIRS[0].as_posix(), "tidak ada kontrak yang diekspor"))
    return Result(
        contract_count=len(contracts),
        case_count=sum(len(contract.cases) for contract in contracts),
        config_count=sum(
            len(contract.config) if isinstance(contract.config, tuple) else 0
            for contract in contracts
        ),
        literal_count=sum(
            len(contract.literals) if isinstance(contract.literals, tuple) else 0
            for contract in contracts
        ),
        problems=tuple(problems),
    )


def load_contracts(root: Path = REPO_ROOT) -> tuple[Contract, ...]:
    """Muat seluruh kontrak valid dari kedua direktori kontrak."""
    resolved = root.resolve()
    contracts: list[Contract] = []
    for _display, path in _module_paths(resolved):
        module = _load_module(path)
        exported = getattr(module, "CONTRACT", None)
        if isinstance(exported, Contract):
            contracts.append(exported)
    return tuple(contracts)


def main(argv: list[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    parser = argparse.ArgumentParser(
        prog="check_contracts.py",
        description="Periksa konsistensi kontrak kode dan dokumen kontrak AutoOffice.",
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    args = parser.parse_args(argv)
    try:
        result = check(args.root)
    except (ContractPathError, OSError) as error:
        print(f"check_contracts: {error}", file=sys.stderr)
        return 2
    print(f"Kontrak diperiksa: {result.contract_count}")
    print(f"Kasus diperiksa: {result.case_count}")
    print(f"ConfigKey diperiksa: {result.config_count}")
    print(f"Literal tampilan: {result.literal_count}")
    print(f"Pelanggaran: {len(result.problems)}")
    for problem in sorted(result.problems, key=lambda item: (item.file, item.message)):
        print(f"- {problem}")
    return 1 if result.problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
