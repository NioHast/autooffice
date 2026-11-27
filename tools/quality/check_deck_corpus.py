#!/usr/bin/env python3
"""Pemeriksa baseline keluaran corpus deck v2.

Checker membaca ``docs/dev/deck-baseline.json``, menyalin direktori setiap
artefak ke dua direktori sementara terpisah, membangun masing-masing salinan,
lalu membandingkan hash, jumlah slide, tema, dan warning dengan baseline. Cache
PlantUML, output, dan transkrip selalu berada di salinan temp sehingga repo
tidak pernah ditulis dan kedua build tidak berbagi cache.

Jika ``AUTOOFFICE_PLANTUML`` atau ``AUTOOFFICE_JAVA`` belum diset atau berkas
tool tidak ditemukan, checker mencetak satu baris ``[LEWATI]`` yang menyebut
jumlah artefak yang dilewati dan keluar 0. Pemeriksaan baseline dan source
tetap dilakukan sebelum pelewatan. Mode ketat opt-in aktif bila
``AUTOOFFICE_REQUIRE_CORPUS`` bernilai ``1``, ``true``, atau ``yes``
(case-insensitive); nilai lain diperlakukan sebagai tidak diset. Dalam mode
ketat, tool yang tidak tersedia menjadi kegagalan.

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
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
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
    """Data baseline satu artefak deck."""

    name: str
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


def _artifact_error(name: str, message: str) -> str:
    """Bentuk pesan kegagalan yang menyebut nama artefak."""
    return f"baseline.artifacts.{name}.{message}"


def _read_baseline(path: Path) -> dict[str, Baseline] | str:
    """Baca dan validasi baseline JSON; kembalikan pesan error bila rusak."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return f"baseline tidak dapat dibaca: {path}: {error}"
    if not isinstance(payload, Mapping):
        return "baseline wajib berupa mapping"
    if "artifacts" not in payload:
        if "demo" in payload:
            return (
                'bentuk lama baseline dengan kunci "demo" tidak didukung; '
                'migrasikan ke {"artifacts": {"demo": {...}}}'
            )
        return "baseline.artifacts wajib berupa mapping"
    raw_artifacts = payload["artifacts"]
    if not isinstance(raw_artifacts, Mapping):
        return "baseline.artifacts wajib berupa mapping"
    if not raw_artifacts:
        return "baseline.artifacts wajib memuat minimal satu artefak"
    artifacts: dict[str, Baseline] = {}
    for name, entry in raw_artifacts.items():
        if not isinstance(name, str) or not name.strip():
            return "baseline.artifacts memuat nama artefak tidak valid"
        if not isinstance(entry, Mapping):
            return f"baseline.artifacts.{name} wajib berupa mapping"
        source = entry.get("source")
        sha256 = entry.get("sha256")
        slides = entry.get("slides")
        theme = entry.get("theme")
        if not isinstance(source, str) or not source:
            return _artifact_error(name, "source wajib berupa path")
        if not isinstance(sha256, str) or SHA256_PATTERN.fullmatch(sha256) is None:
            return _artifact_error(name, "sha256 wajib berupa 64 karakter heksadesimal")
        if not isinstance(slides, int) or isinstance(slides, bool) or slides <= 0:
            return _artifact_error(name, "slides wajib berupa bilangan bulat positif")
        if not isinstance(theme, str) or not theme:
            return _artifact_error(name, "theme wajib berupa teks")
        artifacts[name] = Baseline(
            name=name,
            source=Path(source),
            sha256=sha256,
            slides=slides,
            theme=theme,
        )
    return artifacts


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


def _build_failure(name: str, error: Exception) -> str:
    """Bentuk hasil gagal yang menyebut artefak dan error build."""
    return f"[GAGAL] deck-corpus {name}: build gagal: {error}"


def _copy_source(source: Path, destination: Path) -> Path:
    """Salin direktori artefak tanpa cache ke direktori temp terpisah."""
    shutil.copytree(
        source.parent,
        destination,
        ignore=shutil.ignore_patterns(".autooffice", "__pycache__", ".pytest_cache"),
    )
    return destination / source.name


def _check_artifact(
    baseline: Baseline,
    *,
    builder: BuildCallable,
    workspace: Path,
) -> tuple[tuple[str, ...], bool]:
    """Bangun dua salinan satu artefak dan bandingkan hasilnya dengan baseline."""
    started = time.perf_counter()
    try:
        first_source = _copy_source(baseline.source, workspace / "first" / "source")
        second_source = _copy_source(baseline.source, workspace / "second" / "source")
        first = builder(first_source, workspace / "first" / "out" / "deck.pptx")
        second = builder(second_source, workspace / "second" / "out" / "deck.pptx")
        first_hash = _sha256(first.output)
        second_hash = _sha256(second.output)
    except DeckError as error:
        return (_build_failure(baseline.name, error),), True
    except OSError as error:
        return (_build_failure(baseline.name, error),), True
    except Exception as error:  # noqa: BLE001
        return (_build_failure(baseline.name, error),), True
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
        return (
            tuple(f"[GAGAL] deck-corpus {baseline.name}: {problem}" for problem in problems),
            True,
        )
    elapsed = time.perf_counter() - started
    message = (
        f"[OK] deck-corpus {baseline.name}: {first_hash} "
        f"({first.slide_count} slide, tema {first.theme}, {elapsed:.2f} detik)"
    )
    return (message,), False


def check(
    baseline_path: Path | None = None,
    *,
    build: BuildCallable | None = None,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """Bangun setiap artefak dua kali dan bandingkan hasilnya dengan baseline."""
    baseline_file = BASELINE_PATH if baseline_path is None else Path(baseline_path)
    artifacts = _read_baseline(baseline_file)
    if isinstance(artifacts, str):
        return Result(exit_code=1, messages=(f"[GAGAL] deck-corpus: {artifacts}",))
    resolved: list[Baseline] = []
    for artifact in artifacts.values():
        source = artifact.source
        if not source.is_absolute():
            source = REPO_ROOT / source
        if not source.is_file():
            return Result(
                exit_code=1,
                messages=(
                    f"[GAGAL] deck-corpus {artifact.name}: sumber tidak ditemukan: {source}",
                ),
            )
        resolved.append(replace(artifact, source=source))
    environment = os.environ if environ is None else environ
    missing = _missing_tool(environment)
    if missing is not None:
        if _require_corpus(environment):
            return Result(
                exit_code=1,
                messages=(
                    f"[GAGAL] deck-corpus: {len(resolved)} artefak tidak dapat diperiksa "
                    f"karena {PLANTUML_ENV_VAR}/{JAVA_ENV_VAR} tidak tersedia tetapi "
                    f"{REQUIRE_CORPUS_ENV_VAR}=1; pasang PlantUML/Java atau hapus variabel "
                    f"tersebut (penyebab: {missing})",
                ),
            )
        return Result(
            exit_code=0,
            messages=(f"[LEWATI] deck-corpus: {len(resolved)} artefak dilewati: {missing}",),
            skipped=True,
        )
    builder = build if build is not None else build_deck
    workspace = Path(tempfile.mkdtemp(prefix="autooffice-deck-corpus-"))
    messages: list[str] = []
    failures = 0
    started = time.perf_counter()
    try:
        for index, artifact in enumerate(resolved, start=1):
            artifact_messages, failed = _check_artifact(
                artifact,
                builder=builder,
                workspace=workspace / f"artifact-{index:02d}",
            )
            messages.extend(artifact_messages)
            if failed:
                failures += 1
    finally:
        shutil.rmtree(workspace, ignore_errors=True)
    elapsed = time.perf_counter() - started
    if failures:
        messages.append(f"[GAGAL] deck-corpus: {failures} dari {len(resolved)} artefak gagal")
        return Result(exit_code=1, messages=tuple(messages))
    messages.append(
        f"[OK] deck-corpus: {len(resolved)} artefak diperiksa dalam {elapsed:.2f} detik"
    )
    return Result(exit_code=0, messages=tuple(messages))


def main(environ: Mapping[str, str] | None = None) -> int:
    """Jalankan checker dengan env opsional dan cetak seluruh pesan hasil."""
    result = check(environ=environ)
    for message in result.messages:
        print(message, file=sys.stderr if result.exit_code else sys.stdout)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
