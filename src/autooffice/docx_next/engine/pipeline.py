"""Pipeline build DOCX generasi baru.

Urutan build bersifat tetap: baca ``document.md``, validasi front matter,
susun perintah Pandoc, jalankan Pandoc, serahkan DOCX mentah ke package port,
lalu tulis manifest ``build.json`` di direktori output. Pipeline hanya
bergantung pada :class:`~autooffice.docx_next.ports.PackagePort` sehingga
package pass dapat diganti pengganti saat implementasi belum ada.

Manifest ditulis setelah package menyimpan DOCX. Kegagalan menulis manifest
dilempar sebagai ``MANIFEST-WRITE`` dan menggagalkan build; DOCX yang sudah
tersimpan tidak dihapus agar hasilnya dapat diperiksa.
"""

import json
import re
import subprocess
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..config.resolve import DEFAULT_FORMAT, resolve_reference
from ..config.schema import DocumentConfig, validate_front_matter
from ..document import Document, read_document
from ..errors import ConfigError, PipelineError
from ..filter.terms import TERMS_METADATA_KEY, parse_terms
from ..ports import PackagePort
from .manifest import build_manifest, write_manifest

__all__ = [
    "DEFAULT_GLOSSARY",
    "PANDOC_EXECUTABLE",
    "PANDOC_FILTER",
    "PipelineOptions",
    "PipelineResult",
    "build_document",
    "build_pandoc_command",
    "run_pipeline",
]

PANDOC_EXECUTABLE = "pandoc"
PANDOC_FILTER = "autooffice-pandoc-filter"
DEFAULT_GLOSSARY = "terms.txt"
DEFAULT_ROLES: tuple[str, ...] = ("body",)
CITATION_KEYS: tuple[str, ...] = ("bibliography", "csl")
DEFAULT_BIBLIOGRAPHY = "references.bib"
_PANDOC_VERSION_LINE = re.compile(r"^pandoc(?:\.exe)?\s+(?P<version>\S+)", re.IGNORECASE)


class PandocRunner(Protocol):
    """Pemanggil Pandoc yang dapat diganti pada test tanpa subprocess nyata."""

    def __call__(
        self,
        command: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Jalankan perintah dan kembalikan hasil proses."""


@dataclass(frozen=True)
class PipelineOptions:
    """Opsi build yang tidak berasal dari front matter."""

    reference: str | Path | None = None
    pandoc: str = PANDOC_EXECUTABLE
    runner: PandocRunner | None = None
    environment: Mapping[str, str] | None = None
    roles: tuple[str, ...] = DEFAULT_ROLES
    pandoc_version: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PipelineResult:
    """Hasil satu build: dokumen, konfigurasi, perintah, output, dan manifest."""

    document: Document
    config: DocumentConfig
    reference: Path
    intermediate: Path
    output: Path
    command: tuple[str, ...]
    manifest: Path
    warnings: tuple[str, ...] = ()


def _run_subprocess(
    command: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Jalankan Pandoc tanpa menulis ke stdout proses induk."""
    return subprocess.run(
        list(command),
        check=False,
        capture_output=True,
        text=True,
        env=dict(env) if env is not None else None,
    )


def build_pandoc_command(
    source: str | Path,
    output: str | Path,
    reference: str | Path,
    **options: object,
) -> tuple[str, ...]:
    """Susun argv Pandoc dari opsi ``pandoc``, ``metadata``, dan ``citeproc``.

    Front matter ``document.md`` sudah menjadi metadata Pandoc. Pipeline tidak
    menulis ulang ``captions`` atau ``titles`` lewat ``--metadata`` agar blok
    dari naskah tidak tertimpa nilai boolean. ``--resource-path`` selalu
    menunjuk direktori ``document.md`` supaya gambar relatif seperti
    ``gambar/…`` ditemukan. ``--citeproc`` ditambahkan hanya bila naskah
    meminta sitasi.
    """
    pandoc = str(options.get("pandoc", PANDOC_EXECUTABLE))
    metadata = options.get("metadata")
    arguments = [
        pandoc,
        str(source),
        "--to=docx",
        f"--reference-doc={reference}",
        f"--resource-path={Path(source).parent}",
    ]
    if metadata is not None:
        arguments.append(f"--metadata-file={metadata}")
    if options.get("citeproc"):
        arguments.append("--citeproc")
    arguments.extend(("--filter", PANDOC_FILTER, "-o", str(output)))
    return tuple(arguments)


def _citeproc_requested(front_matter: Mapping[str, object], source: Path) -> bool:
    """True bila naskah memakai sitasi dan butuh ``--citeproc``.

    Front matter ``bibliography`` atau ``csl`` menjadi penanda eksplisit.
    Tanpa penanda itu, ``references.bib`` di samping ``document.md`` juga
    dianggap permintaan sitasi supaya naskah contoh langsung bekerja.
    """
    if any(front_matter.get(key) is not None for key in CITATION_KEYS):
        return True
    return (source.parent / DEFAULT_BIBLIOGRAPHY).is_file()


def _format_id(document: Document) -> str:
    """Ambil nama format dari front matter dengan default ``undip-msi``."""
    value = document.front_matter.get("format", DEFAULT_FORMAT)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("CONFIG-TYPE", "'format' harus teks tidak kosong")
    return value


def _reference_path(document: Document, options: PipelineOptions) -> Path:
    """Pilih reference eksplisit atau resolve dari format dokumen."""
    if options.reference is not None:
        return Path(options.reference)
    return resolve_reference(_format_id(document))


def _run_pandoc(command: tuple[str, ...], options: PipelineOptions) -> None:
    """Jalankan Pandoc dan ubah kegagalan proses menjadi ``PipelineError``."""
    runner = _run_subprocess if options.runner is None else options.runner
    try:
        completed = runner(command, env=options.environment)
    except OSError as error:
        raise PipelineError("PIPELINE-PANDOC", f"pandoc tidak dapat dijalankan: {error}") from error
    returncode = getattr(completed, "returncode", 0)
    if returncode != 0:
        diagnostic = str(getattr(completed, "stderr", "") or "").strip()
        raise PipelineError(
            "PIPELINE-PANDOC",
            f"pandoc gagal dengan status {returncode}: {diagnostic}",
        )


def _probe_pandoc_version(
    executable: str,
    environment: Mapping[str, str] | None,
) -> str | None:
    """Baca versi Pandoc dari keluaran ``--version`` tanpa menggagalkan build."""
    try:
        completed = subprocess.run(
            [executable, "--version"],
            check=False,
            capture_output=True,
            text=True,
            env=dict(environment) if environment is not None else None,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    lines = (completed.stdout or "").strip().splitlines()
    if not lines:
        return None
    match = _PANDOC_VERSION_LINE.match(lines[0].strip())
    return match.group("version") if match is not None else None


def _pandoc_identity(options: PipelineOptions) -> tuple[str, tuple[str, ...]]:
    """Tentukan versi Pandoc beserta warning bila versi tidak dapat dibaca.

    Runner kustom dipakai test tanpa subprocess nyata, sehingga versi hanya
    diprobe saat pipeline memakai runner bawaan.
    """
    if options.pandoc_version is not None:
        return options.pandoc_version, ()
    if options.runner is not None:
        return "unknown", ("PANDOC-VERSION: versi pandoc tidak tersedia dari runner kustom",)
    detected = _probe_pandoc_version(options.pandoc, options.environment)
    if detected is None:
        return "unknown", ("PANDOC-VERSION: versi pandoc tidak terdeteksi",)
    return detected, ()


def _resolve_glossary(source: Path, glossary: str | None) -> Path | None:
    """Resolve nama glosarium relatif terhadap ``document.md``.

    Nilai eksplisit wajib menunjuk berkas yang ada; nilai bawaan ``terms.txt``
    boleh tidak ada dan berarti dokumen tidak memakai glosarium.
    """
    path = Path(DEFAULT_GLOSSARY if glossary is None else glossary)
    if not path.is_absolute():
        path = source.parent / path
    if path.is_file():
        return path
    if glossary is None:
        return None
    raise ConfigError("TERMS-GLOSSARY", f"glosarium tidak ditemukan: {path}")


def _read_glossary(path: Path | None) -> tuple[str, ...] | None:
    """Baca glosarium UTF-8 dan parse menjadi daftar istilah tervalidasi."""
    if path is None:
        return None
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ConfigError("TERMS-GLOSSARY", f"glosarium harus UTF-8: {path}") from error
    except OSError as error:
        raise ConfigError(
            "TERMS-GLOSSARY",
            f"glosarium tidak dapat dibaca: {path}: {error}",
        ) from error
    return parse_terms(text)


def _write_terms_metadata(terms: tuple[str, ...] | None) -> Path | None:
    """Tulis metadata istilah sementara untuk Pandoc, atau ``None`` tanpa glosarium."""
    if terms is None:
        return None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".json",
            delete=False,
        ) as handle:
            json.dump({TERMS_METADATA_KEY: list(terms)}, handle, ensure_ascii=False)
            path = Path(handle.name)
    except OSError as error:
        raise PipelineError(
            "PIPELINE-METADATA",
            f"metadata istilah gagal ditulis: {error}",
        ) from error
    return path


def _discard_metadata(path: Path | None) -> None:
    """Hapus berkas metadata sementara tanpa menggagalkan build."""
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return


def _elapsed_ms(started: float) -> int:
    """Ubah waktu mulai ``perf_counter`` menjadi milidetik non-negatif."""
    return max(0, round((time.perf_counter() - started) * 1000))


def build_document(
    source: str | Path,
    output: str | Path,
    package: PackagePort,
    options: PipelineOptions | None = None,
) -> PipelineResult:
    """Jalankan build lengkap dari ``document.md`` sampai DOCX tersimpan."""
    settings = PipelineOptions() if options is None else options
    document = read_document(source)
    config = validate_front_matter(document.front_matter)
    reference = _reference_path(document, settings)
    destination = Path(output)
    intermediate = destination.with_name(f"{destination.stem}.pandoc.docx")
    glossary = _read_glossary(_resolve_glossary(Path(source), config.glossary))
    metadata = _write_terms_metadata(glossary)
    try:
        command = build_pandoc_command(
            source,
            intermediate,
            reference,
            pandoc=settings.pandoc,
            metadata=metadata,
            citeproc=_citeproc_requested(document.front_matter, Path(source)),
        )
        warnings = list(settings.warnings)
        pandoc_started = time.perf_counter()
        _run_pandoc(command, settings)
        pandoc_ms = _elapsed_ms(pandoc_started)
    finally:
        _discard_metadata(metadata)
    package_started = time.perf_counter()
    package.open(intermediate)
    package.apply_sections(settings.roles)
    package.verify()
    package.save(destination)
    package_ms = _elapsed_ms(package_started)
    version, version_warnings = _pandoc_identity(settings)
    warnings.extend(version_warnings)
    manifest = build_manifest(
        source,
        destination,
        pandoc_version=version,
        duration_ms={"pandoc": pandoc_ms, "package": package_ms},
        warnings=warnings,
    )
    manifest_path = write_manifest(manifest, destination.parent)
    return PipelineResult(
        document=document,
        config=config,
        reference=reference,
        intermediate=intermediate,
        output=destination,
        command=command,
        manifest=manifest_path,
        warnings=tuple(warnings),
    )


def run_pipeline(
    source: str | Path,
    output: str | Path,
    package: PackagePort,
    options: PipelineOptions | None = None,
) -> PipelineResult:
    """Nama alternatif :func:`build_document` untuk pemanggil CLI."""
    return build_document(source, output, package, options)
