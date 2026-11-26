#!/usr/bin/env python3
"""Pemeriksa baseline keluaran demo deck v2.

Checker membaca ``docs/dev/deck-baseline.json``, menyalin direktori demo ke dua
direktori sementara terpisah, membangun masing-masing salinan, lalu
membandingkan hash, jumlah slide, tema, dan warning dengan baseline. Cache
PlantUML, output, dan transkrip selalu berada di salinan temp sehingga repo
tidak pernah ditulis dan kedua build tidak berbagi cache.

Jika ``AUTOOFFICE_PLANTUML`` atau ``AUTOOFFICE_JAVA`` belum diset atau berkas
tool tidak ditemukan, checker mencetak catatan ``[LEWATI]`` yang terlihat di
log gate dan keluar 0. Pemeriksaan source tetap dilakukan sebelum pelewatan.
Mode ketat opt-in aktif bila ``AUTOOFFICE_REQUIRE_CORPUS`` bernilai ``1``,
``true``, atau ``yes`` (case-insensitive); nilai lain diperlakukan sebagai
tidak diset. Dalam mode ketat, tool yang tidak tersedia menjadi kegagalan.

Kode keluar 0 bila lulus atau dilewati, 1 bila baseline tidak valid atau build
tidak sesuai. Skrip tidak mengakses jaringan selain tool PlantUML lokal.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from autooffice.deck.errors import DeckError
from autooffice.deck.render.build import BuildResult, build_deck

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = REPO_ROOT / "docs" / "dev" / "deck-baseline.json"
PLANTUML_ENV_VAR = "AUTOOFFICE_PLANTUML"
JAVA_ENV_VAR = "AUTOOFFICE_JAVA"
REQUIRE_CORPUS_ENV_VAR = "AUTOOFFICE_REQUIRE_CORPUS"
REQUIRE_CORPUS_VALUES: frozenset[str] = frozenset({"1", "true", "yes"})
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")

BuildCallable = Callable[[Path, Path], BuildResult]


@dataclass(frozen=True, slots=True)
class Baseline:
    """Data baseline satu artefak demo."""

    source: Path
    sha256: str
    slides: int
    theme: str


@dataclass(frozen=True, slots=True)
class Result:
    """Hasil pemeriksaan yang dapat dicetak oleh CLI."""

    exit_code: int = 0
    messages: tuple[str, ...] = ()
    skipped: bool = False


def _read_baseline(path: Path) -> Baseline | str:
    """Baca dan validasi baseline JSON; kembalikan pesan error bila rusak."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return f"baseline tidak dapat dibaca: {path}: {error}"
    demo = payload.get("demo") if isinstance(payload, dict) else None
    if not isinstance(demo, dict):
        return "baseline.demo wajib berupa mapping"
    source = demo.get("source")
    sha256 = demo.get("sha256")
    slides = demo.get("slides")
    theme = demo.get("theme")
    if not isinstance(source, str) or not source:
        return "baseline.demo.source wajib berupa path"
    if not isinstance(sha256, str) or SHA256_PATTERN.fullmatch(sha256) is None:
        return "baseline.demo.sha256 wajib berupa 64 karakter heksadesimal"
    if not isinstance(slides, int) or isinstance(slides, bool) or slides <= 0:
        return "baseline.demo.slides wajib berupa bilangan bulat positif"
    if not isinstance(theme, str) or not theme:
        return "baseline.demo.theme wajib berupa teks"
    return Baseline(source=Path(source), sha256=sha256, slides=slides, theme=theme)


def _require_corpus(environ: Mapping[str, str]) -> bool:
    """True bila mode ketat diaktifkan dengan nilai yang diakui."""
    value = environ.get(REQUIRE_CORPUS_ENV_VAR, "").strip().casefold()
    return value in REQUIRE_CORPUS_VALUES


def _missing_tool(environ: Mapping[str, str]) -> str | None:
    """Kembalikan catatan jika env atau berkas tool belum siap."""
    plantuml = environ.get(PLANTUML_ENV_VAR)
    if not plantuml:
        return f"{PLANTUML_ENV_VAR} belum diset"
    if not Path(plantuml).is_file():
        return f"{PLANTUML_ENV_VAR} tidak ditemukan: {plantuml}"
    java = environ.get(JAVA_ENV_VAR)
    if not java:
        return f"{JAVA_ENV_VAR} belum diset"
    if not Path(java).is_file():
        return f"{JAVA_ENV_VAR} tidak ditemukan: {java}"
    return None


def _sha256(path: Path) -> str:
    """Hash SHA-256 isi berkas hasil build."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _build_failure(error: Exception) -> Result:
    """Bentuk hasil gagal yang menyebut error build."""
    return Result(exit_code=1, messages=(f"[GAGAL] deck-corpus: build gagal: {error}",))


def _copy_demo(source: Path, destination: Path) -> Path:
    """Salin direktori demo tanpa cache ke direktori temp terpisah."""
    shutil.copytree(
        source.parent,
        destination,
        ignore=shutil.ignore_patterns(".autooffice", "__pycache__", ".pytest_cache"),
    )
    return destination / source.name


def check(
    baseline_path: Path | None = None,
    *,
    build: BuildCallable | None = None,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """Bangun salinan demo dua kali dan bandingkan hasilnya dengan baseline."""
    baseline_file = BASELINE_PATH if baseline_path is None else Path(baseline_path)
    baseline = _read_baseline(baseline_file)
    if isinstance(baseline, str):
        return Result(exit_code=1, messages=(f"[GAGAL] deck-corpus: {baseline}",))
    source = baseline.source
    if not source.is_absolute():
        source = REPO_ROOT / source
    if not source.is_file():
        return Result(
            exit_code=1,
            messages=(f"[GAGAL] deck-corpus: sumber tidak ditemukan: {source}",),
        )
    environment = os.environ if environ is None else environ
    missing = _missing_tool(environment)
    if missing is not None:
        if _require_corpus(environment):
            return Result(
                exit_code=1,
                messages=(
                    f"[GAGAL] deck-corpus: {PLANTUML_ENV_VAR}/{JAVA_ENV_VAR} "
                    f"tidak tersedia tetapi {REQUIRE_CORPUS_ENV_VAR}=1; "
                    "pasang PlantUML/Java atau hapus variabel tersebut "
                    f"(penyebab: {missing})",
                ),
            )
        return Result(
            exit_code=0,
            messages=(f"[LEWATI] deck-corpus: {missing}",),
            skipped=True,
        )
    builder = build if build is not None else build_deck
    workspace = Path(tempfile.mkdtemp(prefix="autooffice-deck-corpus-"))
    try:
        try:
            first_source = _copy_demo(source, workspace / "first" / "demo")
            second_source = _copy_demo(source, workspace / "second" / "demo")
            first = builder(first_source, workspace / "first" / "out" / "deck.pptx")
            second = builder(second_source, workspace / "second" / "out" / "deck.pptx")
            first_hash = _sha256(first.output)
            second_hash = _sha256(second.output)
        except DeckError as error:
            return _build_failure(error)
        except OSError as error:
            return _build_failure(error)
        except Exception as error:  # noqa: BLE001
            return _build_failure(error)
        problems: list[str] = []
        if first_hash != second_hash:
            problems.append(f"dua build tidak deterministik: {first_hash} vs {second_hash}")
        if first_hash != baseline.sha256:
            problems.append(f"hash build {first_hash} tidak sama dengan baseline {baseline.sha256}")
        if first.slide_count != baseline.slides:
            problems.append(
                f"jumlah slide {first.slide_count} tidak sama dengan baseline {baseline.slides}"
            )
        if first.theme != baseline.theme:
            problems.append(f"tema {first.theme!r} tidak sama dengan baseline {baseline.theme!r}")
        warnings = tuple(first.warnings) + tuple(second.warnings)
        if warnings:
            problems.append("build menghasilkan warning: " + "; ".join(warnings))
        if problems:
            return Result(
                exit_code=1,
                messages=tuple(f"[GAGAL] deck-corpus: {problem}" for problem in problems),
            )
        return Result(
            exit_code=0,
            messages=(
                f"[OK] deck-corpus: {first_hash} ({first.slide_count} slide, tema {first.theme})",
            ),
        )
    finally:
        shutil.rmtree(workspace, ignore_errors=True)


def main(environ: Mapping[str, str] | None = None) -> int:
    """Jalankan checker dengan env opsional dan cetak seluruh pesan hasil."""
    result = check(environ=environ)
    for message in result.messages:
        print(message, file=sys.stderr if result.exit_code else sys.stdout)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
