"""Manifest build ``out/build.json``: skema stabil, hash nyata, dan tulis atomik.

Manifest mencatat path serta sha256 input dan output, versi Pandoc, durasi
tahap, dan daftar warning. Path disimpan relatif terhadap direktori output bila
memungkinkan agar manifest tetap dapat dibaca ulang di mesin lain. Jumlah
halaman tidak pernah disimpan karena build tidak memakai COM.

Manifest dibangun dari DOCX sementara di direktori output, ditulis ke berkas
sementara, lalu dibaca ulang sebelum di-commit. Pipeline memindahkan manifest
ke lokasi final lebih dulu, baru DOCX, sehingga kegagalan manifest tidak pernah
meninggalkan DOCX final tanpa manifest yang cocok. Bila commit DOCX gagal,
manifest lama dipulihkan byte-identik atau manifest baru dihapus.
"""

import contextlib
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from ..errors import DocxNextError

__all__ = [
    "MANIFEST_NAME",
    "SCHEMA_VERSION",
    "BuildManifest",
    "FileEntry",
    "ManifestError",
    "ManifestPaths",
    "build_manifest",
    "build_manifest_for",
    "sha256_file",
    "validate_manifest",
    "verify_manifest",
    "write_manifest",
]

MANIFEST_NAME = "build.json"
SCHEMA_VERSION = 1
_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}\Z")
_MANIFEST_KEYS = frozenset(
    {"schema_version", "input", "output", "tools", "duration_ms", "warnings"}
)


class FileEntry(TypedDict):
    """Path relatif dan sha256 satu berkas input atau output."""

    path: str
    sha256: str


class BuildManifest(TypedDict):
    """Bentuk manifest build yang stabil dan tervalidasi."""

    schema_version: int
    input: FileEntry
    output: FileEntry
    tools: dict[str, str]
    duration_ms: dict[str, int]
    warnings: list[str]


class ManifestError(DocxNextError):
    """Manifest tidak valid, hash tidak cocok, atau manifest gagal ditulis."""


@dataclass(frozen=True)
class ManifestPaths:
    """Path sumber, output final, dan berkas yang di-hash untuk output."""

    source: Path
    destination: Path
    content: Path


def sha256_file(path: str | Path) -> str:
    """Hitung sha256 dari byte berkas nyata."""
    source = Path(path)
    try:
        with source.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except FileNotFoundError as error:
        raise ManifestError("MANIFEST-INPUT", f"berkas tidak ditemukan: {source}") from error
    except OSError as error:
        raise ManifestError(
            "MANIFEST-INPUT", f"berkas tidak dapat dibaca: {source}: {error}"
        ) from error


def _display_path(path: Path, base: Path) -> str:
    """Path relatif terhadap direktori output, atau absolut bila beda drive."""
    try:
        relative = os.path.relpath(path.resolve(), base.resolve())
    except ValueError:
        return path.resolve().as_posix()
    return Path(relative).as_posix()


def _validate_file_entry(value: object, label: str) -> FileEntry:
    """Validasi satu entri ``input`` atau ``output``."""
    if not isinstance(value, Mapping):
        raise ManifestError("MANIFEST-SCHEMA", f"{label} wajib berupa object")
    entry = dict(value)
    if set(entry) != {"path", "sha256"}:
        raise ManifestError(
            "MANIFEST-SCHEMA", f"{label} wajib memiliki tepat kunci path dan sha256"
        )
    path = entry["path"]
    digest = entry["sha256"]
    if not isinstance(path, str) or not path.strip():
        raise ManifestError("MANIFEST-SCHEMA", f"{label}.path wajib teks tidak kosong")
    if not isinstance(digest, str) or _SHA256_PATTERN.fullmatch(digest) is None:
        raise ManifestError(
            "MANIFEST-SCHEMA", f"{label}.sha256 wajib 64 karakter heksadesimal huruf kecil"
        )
    return {"path": path, "sha256": digest}


def _validate_tools(value: object) -> dict[str, str]:
    """Validasi peta versi alat dan wajib memuat ``pandoc``."""
    if not isinstance(value, Mapping) or not value:
        raise ManifestError("MANIFEST-SCHEMA", "tools wajib object tidak kosong")
    tools: dict[str, str] = {}
    for name, version in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ManifestError("MANIFEST-SCHEMA", "nama alat wajib teks tidak kosong")
        if not isinstance(version, str) or not version.strip():
            raise ManifestError("MANIFEST-SCHEMA", f"versi alat {name} wajib teks tidak kosong")
        tools[name] = version
    if "pandoc" not in tools:
        raise ManifestError("MANIFEST-SCHEMA", "tools.pandoc wajib ada")
    return tools


def _validate_durations(value: object) -> dict[str, int]:
    """Validasi durasi setiap tahap sebagai milidetik non-negatif."""
    if not isinstance(value, Mapping) or not value:
        raise ManifestError("MANIFEST-SCHEMA", "duration_ms wajib object tidak kosong")
    durations: dict[str, int] = {}
    for name, milliseconds in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ManifestError("MANIFEST-SCHEMA", "nama tahap durasi wajib teks tidak kosong")
        if isinstance(milliseconds, bool) or not isinstance(milliseconds, int) or milliseconds < 0:
            raise ManifestError("MANIFEST-SCHEMA", f"duration_ms.{name} wajib bilangan bulat >= 0")
        durations[name] = milliseconds
    return durations


def _validate_warnings(value: object) -> list[str]:
    """Validasi daftar warning sebagai teks tidak kosong."""
    if not isinstance(value, list):
        raise ManifestError("MANIFEST-SCHEMA", "warnings wajib array")
    warnings: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ManifestError("MANIFEST-SCHEMA", "setiap warning wajib teks tidak kosong")
        warnings.append(item)
    return warnings


def validate_manifest(data: object) -> BuildManifest:
    """Validasi skema manifest dan kembalikan salinan bertipe stabil."""
    if not isinstance(data, Mapping):
        raise ManifestError("MANIFEST-SCHEMA", "manifest wajib berupa object")
    values = dict(data)
    if set(values) != _MANIFEST_KEYS:
        missing = sorted(_MANIFEST_KEYS - set(values))
        extra = sorted(set(values) - _MANIFEST_KEYS)
        raise ManifestError(
            "MANIFEST-SCHEMA", f"kunci manifest tidak sesuai; kurang {missing}, lebih {extra}"
        )
    version = values["schema_version"]
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ManifestError(
            "MANIFEST-SCHEMA",
            f"schema_version tidak dikenal: {version!r}; diharapkan {SCHEMA_VERSION}",
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "input": _validate_file_entry(values["input"], "input"),
        "output": _validate_file_entry(values["output"], "output"),
        "tools": _validate_tools(values["tools"]),
        "duration_ms": _validate_durations(values["duration_ms"]),
        "warnings": _validate_warnings(values["warnings"]),
    }


def build_manifest_for(
    paths: ManifestPaths,
    *,
    pandoc_version: str,
    duration_ms: Mapping[str, int],
    warnings: Sequence[str] = (),
) -> BuildManifest:
    """Bangun manifest dari path final dan berkas isi yang di-hash.

    ``paths.destination`` adalah lokasi final yang dicatat di manifest,
    sedangkan ``paths.content`` boleh berupa DOCX sementara sebelum commit.
    Hash tetap dihitung dari byte nyata kedua berkas.
    """
    base = paths.destination.parent
    manifest: BuildManifest = {
        "schema_version": SCHEMA_VERSION,
        "input": {
            "path": _display_path(paths.source, base),
            "sha256": sha256_file(paths.source),
        },
        "output": {
            "path": _display_path(paths.destination, base),
            "sha256": sha256_file(paths.content),
        },
        "tools": {"pandoc": pandoc_version},
        "duration_ms": dict(duration_ms),
        "warnings": list(warnings),
    }
    return validate_manifest(manifest)


def build_manifest(
    input_path: str | Path,
    output_path: str | Path,
    *,
    pandoc_version: str,
    duration_ms: Mapping[str, int],
    warnings: Sequence[str] = (),
) -> BuildManifest:
    """Bangun manifest dari byte input dan output yang benar-benar ada.

    Hash dihitung dari berkas nyata. Gunakan :func:`build_manifest_for` dengan
    :class:`ManifestPaths` bila output masih berupa berkas sementara dan path
    final harus tetap tercatat di manifest. Bila salah satu path tidak ada atau
    tidak dapat dibaca, :class:`ManifestError` dengan kode ``MANIFEST-INPUT``
    dilempar sehingga manifest tidak pernah dibuat untuk output yang belum
    tersimpan.
    """
    source = Path(input_path)
    destination = Path(output_path)
    return build_manifest_for(
        ManifestPaths(source, destination, destination),
        pandoc_version=pandoc_version,
        duration_ms=duration_ms,
        warnings=warnings,
    )


def verify_manifest(manifest: object, *, base_dir: str | Path) -> bool:
    """Validasi skema lalu cocokkan hash manifest dengan berkas nyata.

    ``base_dir`` adalah direktori tempat path relatif manifest dihitung, yaitu
    direktori output. Ketidakcocokan hash dilempar sebagai ``MANIFEST-HASH-MISMATCH``.
    """
    data = validate_manifest(manifest)
    base = Path(base_dir)
    for label in ("input", "output"):
        entry = data[label]
        path = Path(entry["path"])
        target = path if path.is_absolute() else base / path
        actual = sha256_file(target)
        if actual != entry["sha256"]:
            raise ManifestError(
                "MANIFEST-HASH-MISMATCH",
                f"{label}.sha256 tidak cocok: manifest {entry['sha256']}, berkas {actual}",
            )
    return True


def _atomic_write(destination: Path, payload: bytes) -> None:
    """Tulis payload ke berkas sementara lalu ganti tujuan dengan ``os.replace``."""
    temporary: str | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
        )
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        temporary = None
    except OSError as error:
        raise ManifestError(
            "MANIFEST-WRITE", f"gagal menulis manifest {destination}: {error}"
        ) from error
    finally:
        if temporary is not None:
            with contextlib.suppress(OSError):
                os.unlink(temporary)


def write_manifest(
    manifest: object,
    directory: str | Path,
    *,
    name: str = MANIFEST_NAME,
) -> Path:
    """Validasi lalu tulis manifest secara atomik di ``directory``.

    Kegagalan tulis tidak menyentuh manifest lama dan tidak meninggalkan berkas
    sementara. Semua kegagalan I/O dilaporkan sebagai ``MANIFEST-WRITE``.
    """
    data = validate_manifest(manifest)
    destination = Path(directory) / name
    text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False)
    _atomic_write(destination, f"{text}\n".encode())
    return destination
