#!/usr/bin/env python3
"""Pemeriksa konsistensi manifest figures tanpa render.

Checker menemukan setiap direktori ``figures`` di repo, lalu memanggil
``check_figures(root)`` dari ``tools/figures/build.py`` untuk proyek yang
memiliki ``figures/figures.json``. Modul dimuat lewat importlib tanpa mengubah
``sys.path``. Tidak ada renderer, PlantUML, atau Java yang dipanggil; pemeriksaan
hanya membaca manifest, sumber, dan PNG yang ada.

Pencarian melewati ``.git``, ``.venv``, ``out``, cache, dan worktree Git
bersarang. Setiap proyek dicetak satu baris berisi status dan
jumlah figur, diikuti rincian masalah dengan path relatif.

Kebijakan manifest:

- proyek dengan ``figures/figures.json`` diperiksa hash sumber, hash output,
  keberadaan berkas, keamanan path, dan gambar asing di ``figures/out/``;
- direktori ``figures/src`` tanpa ``figures.json`` dianggap gagal karena sumber
  gambar tidak dapat diverifikasi dan tidak boleh lolos diam-diam;
- direktori ``figures/out`` tanpa ``figures.json`` juga dianggap gagal karena
  output tidak dapat diverifikasi;
- direktori ``figures`` tanpa manifest, ``src``, maupun ``out`` bukan proyek;
- repo tanpa direktori ``figures`` sama sekali bukan kegagalan.

Pemakaian:
    python tools/quality/check_figures.py
    python tools/quality/check_figures.py --root PATH

Kode keluar: 0 bila semua proyek lulus atau tidak ada proyek figures, 1 bila
ada masalah manifest, hash, atau output yatim, dan 2 untuk akar yang tidak ada
atau bukan direktori, atau bila hanya ada direktori figures tanpa manifest,
``figures/src``, maupun ``figures/out`` sehingga tidak ada manifest untuk
diperiksa.
"""

import argparse
import importlib.util
import json
import os
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILD_PATH = REPO_ROOT / "tools" / "figures" / "build.py"
FIGURE_DIRECTORY = "figures"
MANIFEST_NAME = "figures.json"
SOURCE_DIRECTORY = "src"
OUTPUT_DIRECTORY = "out"
IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".nox",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".venv",
        ".worktrees",
        "__pycache__",
        "out",
        "venv",
        "worktrees",
    }
)


class FigureCheckError(Exception):
    """Kegagalan checker yang dapat dilaporkan tanpa traceback."""


class FigureUsageError(FigureCheckError):
    """Akar pemindaian tidak ada atau bukan direktori."""


@dataclass(frozen=True, slots=True)
class ProjectResult:
    """Hasil pemeriksaan satu proyek figures."""

    label: str
    figures: int
    problems: tuple[str, ...]

    @property
    def passed(self) -> bool:
        """True bila proyek tidak memiliki masalah."""
        return not self.problems


@dataclass(frozen=True, slots=True)
class Report:
    """Ringkasan pemeriksaan seluruh proyek figures."""

    exit_code: int
    projects: tuple[ProjectResult, ...] = ()
    message: str = ""


def _is_git_worktree(path: Path) -> bool:
    """True bila direktori adalah akar worktree atau submodule Git."""
    marker = path / ".git"
    return marker.is_file() or marker.is_dir()


def _iter_figure_directories(root: Path) -> Iterator[Path]:
    """Telusuri direktori figures tanpa masuk ke area yang diabaikan."""
    for current, directories, _files in os.walk(root):
        directory = Path(current)
        directories[:] = sorted(
            name
            for name in directories
            if name not in IGNORED_DIRECTORIES and not _is_git_worktree(directory / name)
        )
        if directory.name == FIGURE_DIRECTORY:
            directories.clear()
            yield directory


def _relative_label(root: Path, path: Path) -> str:
    """Label proyek relatif terhadap akar pemindaian."""
    return path.relative_to(root).as_posix()


def _figure_count(project: Path) -> int:
    """Jumlah entri manifest; manifest rusak dihitung nol."""
    path = project / FIGURE_DIRECTORY / MANIFEST_NAME
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError, RuntimeError, UnicodeDecodeError, json.JSONDecodeError:
        return 0
    return len(payload) if isinstance(payload, dict) else 0


def _load_build_module() -> ModuleType:
    """Muat modul figures dari path tanpa mengubah sys.path."""
    if not BUILD_PATH.is_file():
        raise FigureCheckError(f"modul figures tidak ditemukan: {BUILD_PATH}")
    spec = importlib.util.spec_from_file_location("autooffice_figures_build", BUILD_PATH)
    if spec is None or spec.loader is None:
        raise FigureCheckError(f"tidak dapat memuat modul figures: {BUILD_PATH}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except (OSError, ImportError) as error:
        raise FigureCheckError(f"tidak dapat memuat modul figures: {error}") from error
    if not callable(getattr(module, "check_figures", None)):
        raise FigureCheckError("modul figures tidak menyediakan check_figures")
    return module


def _resolve_scan_root(root: str | Path) -> Path:
    """Validasi akar pemindaian sebelum os.walk dijalankan."""
    path = Path(root)
    try:
        if not path.exists():
            raise FigureUsageError(f"akar repo tidak ditemukan: {path}")
        if not path.is_dir():
            raise FigureUsageError(f"akar repo bukan direktori: {path}")
        return path.resolve()
    except (OSError, RuntimeError) as error:
        raise FigureUsageError(f"akar repo tidak dapat dibaca: {error}") from error


def _is_project(figure_dir: Path) -> bool:
    """True bila direktori figures punya manifest, sumber, atau output."""
    return (
        (figure_dir / MANIFEST_NAME).is_file()
        or (figure_dir / SOURCE_DIRECTORY).is_dir()
        or (figure_dir / OUTPUT_DIRECTORY).is_dir()
    )


def _project_result(project: Path, root: Path, build_module: ModuleType) -> ProjectResult:
    """Jalankan check_figures milik modul figures untuk satu proyek."""
    try:
        problems = tuple(str(problem) for problem in build_module.check_figures(project))
    except (OSError, RuntimeError, UnicodeDecodeError) as error:
        problems = (f"pemeriksaan figures gagal: {error}",)
    return ProjectResult(
        label=_relative_label(root, project),
        figures=_figure_count(project),
        problems=problems,
    )


def check_repository(root: str | Path = REPO_ROOT) -> Report:
    """Periksa semua proyek figures di bawah akar yang diberikan."""
    scan_root = _resolve_scan_root(root)
    candidates = sorted(
        _iter_figure_directories(scan_root),
        key=lambda path: path.as_posix(),
    )
    if not candidates:
        return Report(
            exit_code=0,
            message="belum ada proyek figures: tidak ditemukan figures/figures.json",
        )
    projects = sorted(
        (figure_dir.parent for figure_dir in candidates if _is_project(figure_dir)),
        key=lambda path: _relative_label(scan_root, path),
    )
    if not projects:
        return Report(
            exit_code=2,
            message=(
                f"tidak ada manifest figures/figures.json; ditemukan {len(candidates)} "
                "direktori figures tanpa manifest atau figures/src"
            ),
        )
    build_module = _load_build_module()
    results = tuple(_project_result(project, scan_root, build_module) for project in projects)
    exit_code = 0 if all(result.passed for result in results) else 1
    return Report(exit_code=exit_code, projects=results)


def _display_problem(label: str, problem: str) -> str:
    """Tambahkan label proyek pada masalah yang diawali path figures."""
    prefix = f"{FIGURE_DIRECTORY}/"
    if label == "." or not problem.startswith(prefix):
        return problem
    return f"{label}/{problem}"


def _print_report(report: Report) -> None:
    """Cetak satu baris status per proyek dan rincian masalahnya."""
    if report.message:
        print(report.message)
    for project in report.projects:
        status = "OK" if project.passed else "GAGAL"
        print(f"{status} {project.label} ({project.figures} figur)")
        for problem in project.problems:
            print(f"  - {_display_problem(project.label, problem)}")


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser perintah tanpa menjalankan apa pun."""
    parser = argparse.ArgumentParser(
        prog="check_figures.py",
        description="Periksa manifest figures tanpa render atau Java.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="akar repo yang dipindai",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar tanpa sys.exit."""
    args = build_parser().parse_args(argv)
    try:
        report = check_repository(args.root)
    except FigureUsageError as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 2
    except FigureCheckError as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
    _print_report(report)
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
