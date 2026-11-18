"""Cache persisten content-addressed untuk hasil render PlantUML.

Kunci cache memuat hash render, opsi render, fingerprint executable, dan
``SOURCE_DATE_EPOCH``. Setiap PNG cache memiliki sidecar JSON untuk lookup saat
PlantUML tidak tersedia. Symlink, entri rusak, dan metadata yang tidak cocok
ditolak sehingga render lama tidak pernah dipakai secara keliru.
"""

import contextlib
import json
import os
import shutil
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .constants import (
    CACHE_FORMAT,
    CACHE_METADATA_SUFFIX,
    MAX_CACHE_METADATA_BYTES,
)
from .errors import PlantUmlError
from .options import RenderOptions
from .png import png_file_problem

__all__ = [
    "CacheKey",
    "cached_png_for",
    "copy_png_atomic",
    "default_cache_dir",
    "executable_fingerprint",
    "find_cached_png",
    "store_cached_png",
    "validate_cache_dir",
]


@dataclass(frozen=True, slots=True)
class CacheKey:
    """Identitas satu entri cache PlantUML."""

    digest: str
    render_digest: str
    options: RenderOptions
    fingerprint: Mapping[str, object]
    source_date_epoch: str


def _is_link(path: Path) -> bool:
    """True untuk symlink maupun junction Windows tanpa mengikuti target."""

    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or bool(is_junction is not None and is_junction())


def executable_fingerprint(executable: str | Path) -> dict[str, object]:
    """Fingerprint stabil executable: path, mtime_ns, dan ukuran."""

    path = Path(executable)
    try:
        stat = path.stat()
    except OSError:
        return {"path": str(path), "mtime_ns": 0, "size": 0}
    return {
        "path": str(path),
        "mtime_ns": stat.st_mtime_ns,
        "size": stat.st_size,
    }


def _cache_metadata_path(png_path: Path) -> Path:
    return png_path.with_suffix(CACHE_METADATA_SUFFIX)


def _cache_mtime(path: Path) -> int:
    try:
        return path.lstat().st_mtime_ns
    except OSError:
        return 0


def _discard_cache_entry(png_path: Path) -> None:
    """Hapus PNG cache dan sidecar-nya tanpa mengikuti symlink."""

    for candidate in (png_path, _cache_metadata_path(png_path)):
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            continue


def _cache_png_is_valid(png_path: Path) -> bool:
    """Validasi PNG cache; symlink dan entri rusak dibuang."""

    if _is_link(png_path):
        _discard_cache_entry(png_path)
        return False
    if not png_path.is_file():
        return False
    if png_file_problem(png_path) is not None:
        _discard_cache_entry(png_path)
        return False
    return True


def _read_cache_metadata(path: Path) -> dict[str, object] | None:
    """Baca sidecar cache; symlink dan payload tidak valid ditolak."""

    if _is_link(path) or not path.is_file():
        return None
    try:
        if path.stat().st_size > MAX_CACHE_METADATA_BYTES:
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _metadata_matches_request(payload: Mapping[str, object], key: CacheKey) -> bool:
    """Cocokkan metadata dengan permintaan render tanpa fingerprint."""

    if payload.get("format") != CACHE_FORMAT:
        return False
    if payload.get("render_hash") != key.render_digest:
        return False
    if payload.get("source_date_epoch") != key.source_date_epoch:
        return False
    if not isinstance(payload.get("fingerprint"), dict):
        return False
    return payload.get("options") == key.options.as_dict()


def _metadata_matches(payload: Mapping[str, object], key: CacheKey) -> bool:
    """Cocokkan metadata lengkap termasuk digest dan fingerprint."""

    return (
        _metadata_matches_request(payload, key)
        and payload.get("digest") == key.digest
        and payload.get("fingerprint") == dict(key.fingerprint)
    )


def cached_png_for(cache_dir: Path, key: CacheKey) -> Path | None:
    """Cari entri cache persis untuk fingerprint executable saat ini."""

    png_path = cache_dir / f"plantuml-{key.digest}.png"
    if _is_link(png_path):
        _discard_cache_entry(png_path)
        return None
    metadata_path = _cache_metadata_path(png_path)
    if _is_link(metadata_path):
        _discard_cache_entry(png_path)
        return None
    payload = _read_cache_metadata(metadata_path)
    if payload is None or not _metadata_matches(payload, key):
        return None
    if not _cache_png_is_valid(png_path):
        return None
    return png_path


def find_cached_png(
    cache_dir: Path,
    *,
    render_digest: str,
    options: RenderOptions,
    source_date_epoch: str,
) -> Path | None:
    """Cari PNG valid menurut sidecar saat fingerprint executable tidak tersedia."""

    try:
        candidates = list(cache_dir.glob(f"plantuml-*{CACHE_METADATA_SUFFIX}"))
    except OSError:
        return None
    candidates.sort(key=lambda path: (_cache_mtime(path), path.name), reverse=True)
    for metadata_path in candidates:
        png_path = metadata_path.with_suffix(".png")
        if _is_link(metadata_path):
            _discard_cache_entry(png_path)
            continue
        payload = _read_cache_metadata(metadata_path)
        if payload is None:
            _discard_cache_entry(png_path)
            continue
        stored_digest = payload.get("digest")
        if not isinstance(stored_digest, str):
            _discard_cache_entry(png_path)
            continue
        if metadata_path.stem != f"plantuml-{stored_digest}":
            _discard_cache_entry(png_path)
            continue
        key = CacheKey(
            digest=stored_digest,
            render_digest=render_digest,
            options=options,
            fingerprint={},
            source_date_epoch=source_date_epoch,
        )
        if not _metadata_matches_request(payload, key):
            continue
        if _cache_png_is_valid(png_path):
            return png_path
    return None


def validate_cache_dir(cache_dir: Path) -> Path:
    """Siapkan cache persisten dan tolak symlink atau path bukan direktori."""

    if _is_link(cache_dir):
        raise PlantUmlError(
            f"Cache PlantUML tidak boleh berupa symlink: {cache_dir}",
            code="PLANTUML-CACHE",
        )
    if cache_dir.exists() and not cache_dir.is_dir():
        raise PlantUmlError(
            f"Cache PlantUML bukan direktori: {cache_dir}",
            code="PLANTUML-CACHE",
        )
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menyiapkan cache PlantUML {cache_dir}: {exc}",
            code="PLANTUML-CACHE",
        ) from exc
    if _is_link(cache_dir):
        raise PlantUmlError(
            f"Cache PlantUML tidak boleh berupa symlink: {cache_dir}",
            code="PLANTUML-CACHE",
        )
    return cache_dir


def default_cache_dir(base_dir: str | Path) -> Path | None:
    """Cache persisten di ``<base_dir>/.laporan/cache/plantuml``.

    ``None`` berarti salah satu komponen berbahaya (symlink atau berkas biasa)
    sehingga cache tidak dipakai.
    """

    document_dir = Path(base_dir)
    cache_dir = document_dir / ".laporan" / "cache" / "plantuml"
    for candidate in (document_dir / ".laporan", document_dir / ".laporan" / "cache", cache_dir):
        if _is_link(candidate):
            return None
        if candidate.exists() and not candidate.is_dir():
            return None
    try:
        resolved_document = document_dir.resolve()
        resolved_cache = cache_dir.resolve(strict=False)
    except OSError, RuntimeError:
        return None
    if not resolved_cache.is_relative_to(resolved_document):
        return None
    return cache_dir


def copy_png_atomic(source: Path, target: Path, *, code: str = "PLANTUML-OUTPUT") -> None:
    """Salin PNG melalui berkas sementara, flush, fsync, lalu ``os.replace``."""

    temporary: Path | None = None
    descriptor = -1
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
        )
        temporary = Path(name)
        with os.fdopen(descriptor, "wb") as writer:
            descriptor = -1
            with source.open("rb") as reader:
                shutil.copyfileobj(reader, writer)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(temporary, target)
        temporary = None
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menyalin PNG PlantUML ke {target}: {exc}",
            code=code,
        ) from exc
    finally:
        if descriptor >= 0:
            with contextlib.suppress(OSError):
                os.close(descriptor)
        if temporary is not None:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)


def _write_atomic_bytes(target: Path, data: bytes) -> None:
    """Tulis sidecar cache secara atomik."""

    temporary: Path | None = None
    descriptor = -1
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
        )
        temporary = Path(name)
        with os.fdopen(descriptor, "wb") as writer:
            descriptor = -1
            writer.write(data)
            writer.flush()
            os.fsync(writer.fileno())
        os.replace(temporary, target)
        temporary = None
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menulis metadata cache PlantUML {target}: {exc}",
            code="PLANTUML-CACHE",
        ) from exc
    finally:
        if descriptor >= 0:
            with contextlib.suppress(OSError):
                os.close(descriptor)
        if temporary is not None:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)


def store_cached_png(source_png: Path, cache_dir: Path, key: CacheKey) -> None:
    """Simpan PNG hasil render yang sudah valid tanpa menimpa entri valid."""

    png_path = cache_dir / f"plantuml-{key.digest}.png"
    if cached_png_for(cache_dir, key) is not None:
        return
    problem = png_file_problem(source_png)
    if problem is not None:
        raise PlantUmlError(
            f"PNG PlantUML tidak valid untuk cache {source_png.name}: {problem}.",
            code="PLANTUML-CACHE",
        )
    for candidate in (png_path, _cache_metadata_path(png_path)):
        if _is_link(candidate):
            try:
                candidate.unlink(missing_ok=True)
            except OSError as exc:
                raise PlantUmlError(
                    f"Gagal menghapus symlink cache PlantUML {candidate}: {exc}",
                    code="PLANTUML-CACHE",
                ) from exc
    copy_png_atomic(source_png, png_path, code="PLANTUML-CACHE")
    payload = {
        "format": CACHE_FORMAT,
        "digest": key.digest,
        "render_hash": key.render_digest,
        "options": key.options.as_dict(),
        "fingerprint": dict(key.fingerprint),
        "source_date_epoch": key.source_date_epoch,
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    _write_atomic_bytes(_cache_metadata_path(png_path), encoded)
