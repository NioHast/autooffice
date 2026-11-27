#!/usr/bin/env python3
"""Render sumber gambar proyek dan periksa manifest-nya.

Sumber gambar berada di ``figures/src/*.puml`` atau ``figures/src/*.py``;
hasil PNG ditulis ke ``figures/out/<stem>.png`` dan manifest disimpan di
``figures/figures.json``. Setiap path di manifest relatif terhadap root
proyek, memakai pemisah POSIX, tanpa ``..``, dan wajib berada di dalam root.

Pemakaian:
    python tools/figures/build.py --root <proyek> --render
    python tools/figures/build.py --root <proyek> --check
    python tools/figures/build.py --root <proyek> --strict

--render merender semua sumber, memvalidasi PNG, lalu menulis manifest secara
atomik. Setelah itu ia menghapus gambar di figures/out yang tidak ada di
manifest baru dan melaporkan setiap berkas yang dihapus. --check tidak
merender: ia membandingkan hash sumber dan PNG dengan manifest, keberadaan
berkas, keamanan path, serta menolak gambar di figures/out yang tidak terdaftar
sebagai output. --strict menjalankan --check lalu merender setiap sumber ke
direktori sementara dan membandingkan byte hasilnya dengan PNG yang ada tanpa
menulis berkas proyek.

Kode keluar: 0 bila bersih, 1 bila ada masalah render atau manifest, dan 2
untuk kesalahan pemakaian.
"""

import argparse
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

FIGURE_ROOT = "figures"
SOURCE_DIRECTORY = "src"
OUTPUT_DIRECTORY = "out"
SOURCE_PREFIX = "figures/src/"
OUTPUT_PREFIX = "figures/out/"
MANIFEST_RELATIVE = "figures/figures.json"
SOURCE_SUFFIXES = frozenset({".puml", ".py"})
OUTPUT_SUFFIX = ".png"
OUTPUT_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
JAVA_ENV = "AUTOOFFICE_JAVA"
PLANTUML_ENV = "AUTOOFFICE_PLANTUML"
RENDER_TIMEOUT_SECONDS = 180.0
SHA256_LENGTH = 64
HEX_DIGITS = frozenset("0123456789abcdef")
ENTRY_FIELDS = frozenset({"output", "source_sha256", "output_sha256"})
STDERR_TAIL_CHARS = 2000

CommandRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[bytes]]
ImageValidator = Callable[[Path, Path], None]


class FigureError(Exception):
    """Kesalahan render, validasi, atau manifest yang dapat dilaporkan."""


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    """Satu entri manifest yang sudah divalidasi."""

    source: str
    output: str
    source_sha256: str
    output_sha256: str


@dataclass(frozen=True, slots=True)
class RenderedFigure:
    """Hasil render satu sumber sebelum manifest ditulis."""

    source: str
    output: str
    source_sha256: str
    data: bytes


def _is_within_root(root: Path, path: Path) -> bool:
    """True bila path yang di-resolve tetap berada di bawah root."""
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    except OSError, RuntimeError:
        return False
    return True


def _output_directory_problem(root: Path) -> str | None:
    """Laporkan figures/out yang tidak dapat dipastikan berada di dalam root."""
    out = root / FIGURE_ROOT / OUTPUT_DIRECTORY
    try:
        out.resolve().relative_to(root.resolve())
    except ValueError:
        return f"{FIGURE_ROOT}/{OUTPUT_DIRECTORY} keluar dari root"
    except (OSError, RuntimeError) as error:
        return f"{FIGURE_ROOT}/{OUTPUT_DIRECTORY} tidak dapat diperiksa: {error}"
    return None


def _parse_relative_path(
    raw: object,
    *,
    field: str,
    root: Path,
    prefix: str,
    suffixes: frozenset[str],
) -> str:
    """Validasi path relatif POSIX dan kembalikan bentuk kanoniknya."""
    if not isinstance(raw, str) or not raw:
        raise FigureError(f"{field} wajib string path relatif")
    if "\\" in raw or ":" in raw:
        raise FigureError(f"{field} wajib memakai pemisah POSIX: {raw!r}")
    if any(part in {"", ".", ".."} for part in raw.split("/")):
        raise FigureError(f"{field} tidak boleh absolut atau memuat '..': {raw!r}")
    path = PurePosixPath(raw)
    if path.is_absolute() or path.as_posix() != raw:
        raise FigureError(f"{field} bukan path relatif kanonik: {raw!r}")
    if not raw.startswith(prefix):
        raise FigureError(f"{field} wajib berada di {prefix}: {raw!r}")
    if path.suffix.lower() not in suffixes:
        expected = ", ".join(sorted(suffixes))
        raise FigureError(f"{field} wajib berekstensi {expected}: {raw!r}")
    if not _is_within_root(root, root / path):
        raise FigureError(f"{field} keluar dari root: {raw!r}")
    return raw


def _parse_digest(raw: object, *, field: str) -> str:
    """Validasi nilai SHA-256 heksadesimal huruf kecil."""
    if (
        not isinstance(raw, str)
        or len(raw) != SHA256_LENGTH
        or any(character not in HEX_DIGITS for character in raw)
    ):
        raise FigureError(f"{field} wajib SHA-256 heksadesimal 64 karakter")
    return raw


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Tolak kunci JSON duplikat agar manifest deterministik."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise FigureError(f"kunci manifest duplikat: {key}")
        result[key] = value
    return result


def _read_manifest(root: Path) -> tuple[dict[str, ManifestEntry], tuple[str, ...]]:
    """Baca dan validasi manifest; entri rusak dilaporkan tanpa crash."""
    path = root / MANIFEST_RELATIVE
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, (f"manifest tidak ditemukan: {MANIFEST_RELATIVE}",)
    except (OSError, RuntimeError, UnicodeDecodeError) as error:
        return {}, (f"manifest tidak dapat dibaca: {error}",)
    try:
        payload = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except (json.JSONDecodeError, FigureError, UnicodeDecodeError, RuntimeError) as error:
        return {}, (f"manifest tidak valid: {error}",)
    if not isinstance(payload, dict):
        return {}, ("manifest wajib berupa object JSON",)

    entries: dict[str, ManifestEntry] = {}
    problems: list[str] = []
    outputs: dict[str, str] = {}
    for raw_source, raw_entry in payload.items():
        try:
            source = _parse_relative_path(
                raw_source,
                field="source",
                root=root,
                prefix=SOURCE_PREFIX,
                suffixes=SOURCE_SUFFIXES,
            )
            if not isinstance(raw_entry, dict):
                raise FigureError("entri manifest wajib berupa object")
            if set(raw_entry) != ENTRY_FIELDS:
                fields = ", ".join(sorted(ENTRY_FIELDS))
                raise FigureError(f"entri manifest wajib memuat field {fields}")
            output = _parse_relative_path(
                raw_entry["output"],
                field="output",
                root=root,
                prefix=OUTPUT_PREFIX,
                suffixes=frozenset({OUTPUT_SUFFIX}),
            )
            source_sha256 = _parse_digest(raw_entry["source_sha256"], field="source_sha256")
            output_sha256 = _parse_digest(raw_entry["output_sha256"], field="output_sha256")
        except FigureError as error:
            problems.append(f"{raw_source}: {error}")
            continue
        if output in outputs:
            problems.append(f"{raw_source}: output {output} juga dipakai {outputs[output]}")
            continue
        entries[source] = ManifestEntry(
            source=source,
            output=output,
            source_sha256=source_sha256,
            output_sha256=output_sha256,
        )
        outputs[output] = source
    return entries, tuple(problems)


def _walk_files(base: Path, *, field: str) -> tuple[tuple[Path, ...], tuple[str, ...]]:
    """Kumpulkan berkas di bawah base; kegagalan filesystem jadi masalah."""
    try:
        if not base.resolve().is_dir():
            return (), ()
        paths = sorted(base.rglob("*"), key=lambda item: item.as_posix())
    except (OSError, RuntimeError) as error:
        return (), (f"{field} tidak dapat dibaca: {error}",)
    return tuple(paths), ()


def _is_image_file(path: Path) -> bool:
    """True bila path adalah berkas gambar yang dikelola alat figures."""
    if path.suffix.lower() not in OUTPUT_SUFFIXES:
        return False
    try:
        return path.is_file()
    except OSError:
        return False


def _discover_sources(root: Path) -> tuple[dict[str, Path], tuple[str, ...]]:
    """Kumpulkan sumber di figures/src secara deterministik."""
    base = root / FIGURE_ROOT / SOURCE_DIRECTORY
    paths, problems = _walk_files(base, field=f"{FIGURE_ROOT}/{SOURCE_DIRECTORY}")
    sources: dict[str, Path] = {}
    outputs: dict[str, str] = {}
    for path in paths:
        try:
            is_source = path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES
        except OSError:
            continue
        if not is_source:
            continue
        relative = path.relative_to(root).as_posix()
        try:
            source = _parse_relative_path(
                relative,
                field="source",
                root=root,
                prefix=SOURCE_PREFIX,
                suffixes=SOURCE_SUFFIXES,
            )
        except FigureError as error:
            problems.append(f"{relative}: {error}")
            continue
        output = f"{OUTPUT_PREFIX}{path.stem}{OUTPUT_SUFFIX}"
        if output in outputs:
            problems.append(f"{relative}: output {output} juga dipakai {outputs[output]}")
            continue
        sources[source] = path
        outputs[output] = source
    return sources, problems


def _discover_outputs(root: Path) -> tuple[dict[str, Path], tuple[str, ...]]:
    """Kumpulkan gambar di figures/out secara deterministik."""
    base = root / FIGURE_ROOT / OUTPUT_DIRECTORY
    paths, problems = _walk_files(base, field=f"{FIGURE_ROOT}/{OUTPUT_DIRECTORY}")
    outputs: dict[str, Path] = {}
    for path in paths:
        if not _is_image_file(path):
            continue
        outputs[path.relative_to(root).as_posix()] = path
    return outputs, problems


def _sha256(data: bytes) -> str:
    """Hash SHA-256 heksadesimal huruf kecil."""
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path: Path, *, field: str) -> bytes:
    """Baca berkas dengan pesan FigureError yang stabil."""
    try:
        return path.read_bytes()
    except FileNotFoundError as error:
        raise FigureError(f"{field} tidak ditemukan: {path.name}") from error
    except OSError as error:
        raise FigureError(f"{field} tidak dapat dibaca: {error}") from error


def _stderr_tail(stderr: object) -> str:
    """Ambil potongan akhir stderr proses tanpa bergantung pada tipenya."""
    if not stderr:
        return ""
    text = stderr.decode("utf-8", "replace") if isinstance(stderr, bytes) else str(stderr)
    text = text.strip()
    return f": {text[-STDERR_TAIL_CHARS:]}" if text else ""


def _execute(
    runner: CommandRunner,
    command: Sequence[str],
    *,
    cwd: Path,
    source: str,
) -> None:
    """Jalankan satu perintah render dan ubah kegagalan menjadi FigureError."""
    try:
        completed = runner(command, cwd)
    except subprocess.TimeoutExpired as error:
        raise FigureError(f"{source}: perintah melewati batas waktu") from error
    except OSError as error:
        raise FigureError(f"{source}: perintah tidak dapat dijalankan: {error}") from error
    if int(completed.returncode) != 0:
        detail = _stderr_tail(completed.stderr)
        raise FigureError(f"{source}: perintah gagal (exit {completed.returncode}){detail}")


def _plantuml_command(
    source: Path,
    destination: Path,
    environment: Mapping[str, str],
) -> tuple[str, ...]:
    """Bangun perintah PlantUML dari environment wajib."""
    missing = [name for name in (JAVA_ENV, PLANTUML_ENV) if not environment.get(name)]
    if missing:
        raise FigureError(f"environment wajib tidak diisi: {', '.join(missing)}")
    return (
        environment[JAVA_ENV],
        "-jar",
        environment[PLANTUML_ENV],
        "-secure",
        "-nometadata",
        "-tpng",
        "-o",
        str(destination.parent),
        str(source),
    )


def _render_source(
    root: Path,
    source: Path,
    destination: Path,
    *,
    environment: Mapping[str, str],
    runner: CommandRunner,
) -> bytes:
    """Render satu sumber ke destination dan kembalikan byte PNG-nya."""
    root = root.resolve()
    source = source.resolve()
    destination = destination.resolve()
    relative = source.relative_to(root).as_posix()
    if source.suffix.lower() == ".puml":
        command = _plantuml_command(source, destination, environment)
    else:
        command = (sys.executable, str(source), str(destination))
    _execute(runner, command, cwd=root, source=relative)
    if not destination.is_file():
        raise FigureError(f"{relative}: output tidak dibuat: {destination.name}")
    return _read_bytes(destination, field="output render")


def _validate_png(path: Path, root: Path) -> None:
    """Validasi PNG lewat modul media; modul wajib tersedia saat render."""
    try:
        from autooffice.media.validate import require_image
    except ImportError as error:
        raise FigureError("autooffice.media.validate tidak tersedia") from error
    require_image(path, root)


def _write_atomic(path: Path, data: bytes) -> None:
    """Tulis berkas lewat berkas sementara di direktori yang sama."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise


def _run_command(command: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    """Jalankan perintah tanpa shell dan tangkap outputnya."""
    return subprocess.run(
        list(command),
        cwd=cwd,
        capture_output=True,
        timeout=RENDER_TIMEOUT_SECONDS,
        check=False,
    )


def _manifest_bytes(figures: Sequence[RenderedFigure]) -> bytes:
    """Serialisasi manifest deterministik sesuai urutan sumber."""
    payload: dict[str, dict[str, str]] = {}
    for figure in sorted(figures, key=lambda item: item.source):
        payload[figure.source] = {
            "output": figure.output,
            "source_sha256": figure.source_sha256,
            "output_sha256": _sha256(figure.data),
        }
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _output_path_problem(project: Path, output: str) -> str | None:
    """Pastikan satu output yang sudah ada tidak mengarah ke luar root."""
    target = project / output
    try:
        target.resolve().relative_to(project.resolve())
    except ValueError:
        return f"{output}: output keluar dari root"
    except (OSError, RuntimeError) as error:
        return f"{output}: output tidak dapat diperiksa: {error}"
    return None


def _write_rendered(project: Path, rendered: Sequence[RenderedFigure]) -> tuple[str, ...]:
    """Tulis PNG hasil render lalu manifest secara atomik."""
    try:
        for figure in rendered:
            _write_atomic(project / figure.output, figure.data)
        _write_atomic(project / MANIFEST_RELATIVE, _manifest_bytes(rendered))
    except OSError as error:
        return (f"output tidak dapat ditulis: {error}",)
    return ()


def _remove_stale_outputs(
    project: Path,
    rendered: Sequence[RenderedFigure],
) -> tuple[str, ...]:
    """Hapus gambar di figures/out yang tidak ada di manifest baru."""
    outputs, problems = _discover_outputs(project)
    result = list(problems)
    keep = {figure.output for figure in rendered}
    removed: list[str] = []
    for output in sorted(outputs):
        if output in keep:
            continue
        try:
            outputs[output].unlink()
        except OSError as error:
            result.append(f"{output}: output tanpa manifest tidak dapat dihapus: {error}")
            continue
        removed.append(output)
    for output in removed:
        print(f"figures: hapus output tanpa manifest: {output}")
    return tuple(result)


def render_figures(
    root: str | Path,
    *,
    runner: CommandRunner | None = None,
    environment: Mapping[str, str] | None = None,
    validator: ImageValidator | None = None,
) -> tuple[str, ...]:
    """Render semua sumber lalu tulis manifest secara atomik."""
    try:
        project = Path(root).resolve()
    except (OSError, RuntimeError) as error:
        return (f"root tidak dapat dibaca: {error}",)
    sources, problems = _discover_sources(project)
    if problems:
        return problems
    if not sources:
        return ("tidak ada source figures di figures/src",)
    output_problem = _output_directory_problem(project)
    if output_problem:
        return (output_problem,)
    active_runner = runner or _run_command
    active_validator = validator or _validate_png
    active_environment = os.environ if environment is None else environment
    rendered: list[RenderedFigure] = []
    with tempfile.TemporaryDirectory(prefix="autooffice-figures-") as temporary:
        staging = Path(temporary)
        for index, (source, source_path) in enumerate(sorted(sources.items())):
            destination = staging / str(index) / f"{source_path.stem}{OUTPUT_SUFFIX}"
            destination.parent.mkdir(parents=True)
            try:
                source_bytes = _read_bytes(source_path, field="source")
                data = _render_source(
                    project,
                    source_path,
                    destination,
                    environment=active_environment,
                    runner=active_runner,
                )
                active_validator(destination, staging)
            except FigureError as error:
                message = str(error)
                if message.startswith(f"{source}:"):
                    return (message,)
                return (f"{source}: {message}",)
            except Exception as error:  # noqa: BLE001
                return (f"{source}: validasi PNG gagal: {error}",)
            rendered.append(
                RenderedFigure(
                    source=source,
                    output=f"{OUTPUT_PREFIX}{source_path.stem}{OUTPUT_SUFFIX}",
                    source_sha256=_sha256(source_bytes),
                    data=data,
                )
            )
    for figure in rendered:
        problem = _output_path_problem(project, figure.output)
        if problem:
            return (problem,)
    write_problems = _write_rendered(project, rendered)
    if write_problems:
        return write_problems
    return _remove_stale_outputs(project, rendered)


def check_figures(root: str | Path) -> tuple[str, ...]:
    """Periksa manifest, hash sumber, hash output, dan keberadaan berkas."""
    try:
        project = Path(root).resolve()
    except (OSError, RuntimeError) as error:
        return (f"root tidak dapat dibaca: {error}",)
    entries, problems = _read_manifest(project)
    sources, discovery = _discover_sources(project)
    result = list(problems)
    result.extend(discovery)
    output_problem = _output_directory_problem(project)
    outputs: dict[str, Path] = {}
    if output_problem:
        result.append(output_problem)
    else:
        outputs, output_problems = _discover_outputs(project)
        result.extend(output_problems)
    for source in sorted(sources):
        if source not in entries:
            result.append(f"{source}: source tanpa entri manifest")
    for entry in sorted(entries.values(), key=lambda item: item.source):
        if entry.source not in sources:
            result.append(f"{entry.source}: entri manifest tanpa source")
            continue
        try:
            source_data = _read_bytes(project / entry.source, field="source")
        except FigureError as error:
            result.append(f"{entry.source}: {error}")
            continue
        if _sha256(source_data) != entry.source_sha256:
            result.append(f"{entry.source}: hash source berubah")
        output_path = project / entry.output
        if not output_path.is_file():
            result.append(f"{entry.output}: output tidak ditemukan")
            continue
        try:
            output_data = _read_bytes(output_path, field="output")
        except FigureError as error:
            result.append(f"{entry.output}: {error}")
            continue
        if _sha256(output_data) != entry.output_sha256:
            result.append(f"{entry.output}: hash output berubah")
    known_outputs = {entry.output for entry in entries.values()}
    for output in sorted(outputs):
        if output not in known_outputs:
            result.append(f"{output}: output tanpa entri manifest")
    return tuple(result)


def strict_figures(
    root: str | Path,
    *,
    runner: CommandRunner | None = None,
    environment: Mapping[str, str] | None = None,
    validator: ImageValidator | None = None,
) -> tuple[str, ...]:
    """Periksa manifest lalu bandingkan hasil render byte dengan PNG yang ada."""
    try:
        project = Path(root).resolve()
    except (OSError, RuntimeError) as error:
        return (f"root tidak dapat dibaca: {error}",)
    problems = check_figures(project)
    if problems:
        return problems
    entries, _ = _read_manifest(project)
    active_runner = runner or _run_command
    active_validator = validator or _validate_png
    active_environment = os.environ if environment is None else environment
    result: list[str] = []
    with tempfile.TemporaryDirectory(prefix="autooffice-figures-strict-") as temporary:
        staging = Path(temporary)
        for index, entry in enumerate(sorted(entries.values(), key=lambda item: item.source)):
            source_path = project / entry.source
            destination = staging / str(index) / f"{source_path.stem}{OUTPUT_SUFFIX}"
            destination.parent.mkdir(parents=True)
            try:
                data = _render_source(
                    project,
                    source_path,
                    destination,
                    environment=active_environment,
                    runner=active_runner,
                )
                active_validator(destination, staging)
                existing = _read_bytes(project / entry.output, field="output")
            except FigureError as error:
                message = str(error)
                if message.startswith(f"{entry.source}:"):
                    result.append(message)
                else:
                    result.append(f"{entry.source}: {message}")
                continue
            except Exception as error:  # noqa: BLE001
                result.append(f"{entry.source}: validasi PNG gagal: {error}")
                continue
            if data != existing:
                result.append(f"{entry.output}: byte berbeda dari hasil render")
    return tuple(result)


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser perintah tanpa menjalankan apa pun."""
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Render dan periksa manifest gambar proyek.",
    )
    parser.add_argument("--root", type=Path, required=True, help="akar proyek")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--render", action="store_true", help="render sumber dan tulis manifest")
    mode.add_argument("--check", action="store_true", help="periksa manifest tanpa render")
    mode.add_argument("--strict", action="store_true", help="render ke temp dan bandingkan byte")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan perintah dan kembalikan kode keluar tanpa sys.exit."""
    parser = build_parser()
    args = parser.parse_args(argv)
    root = args.root
    try:
        if not root.exists():
            parser.error(f"root tidak ditemukan: {root}")
        if not root.is_dir():
            parser.error(f"root bukan direktori: {root}")
    except (OSError, RuntimeError) as error:
        parser.error(f"root tidak dapat dibaca: {error}")
    if args.render:
        problems = render_figures(root)
    elif args.check:
        problems = check_figures(root)
    else:
        problems = strict_figures(root)
    if problems:
        for problem in problems:
            print(f"figures: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
