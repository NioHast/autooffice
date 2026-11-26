"""Render PlantUML menjadi PNG lewat Java dan jar yang dikonfigurasi.

Sumber ``.puml`` dikirim ke PlantUML melalui stdin dan PNG dibaca dari stdout.
Hasil disimpan di cache bernama SHA-256 dari isi sumber dan opsi render, tanpa
metadata waktu. Renderer tidak memakai executable dari ``PATH``: jalur Java dan
jar wajib datang dari ``AUTOOFFICE_JAVA`` dan ``AUTOOFFICE_PLANTUML``.
"""

import hashlib
import json
import os
import subprocess
import tempfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from ..cache import CACHE_ROOT, PLANTUML_SUBDIR, cache_dir
from ..errors import DECK_INPUT, DECK_RENDER, DECK_TOOL, DeckError

PLANTUML_CACHE_DIR = CACHE_ROOT / PLANTUML_SUBDIR
PLANTUML_ENV_VAR = "AUTOOFFICE_PLANTUML"
JAVA_ENV_VAR = "AUTOOFFICE_JAVA"
CACHE_FORMAT = 1
CACHE_PREFIX = "plantuml-"
MAX_PNG_BYTES = 32 * 1024 * 1024
MAX_SOURCE_BYTES = 1_000_000
RENDER_TIMEOUT_SECONDS = 180.0
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

RENDER_OPTIONS: dict[str, object] = {
    "charset": "UTF-8",
    "format": "png",
    "headless": True,
    "pipe": True,
    "secure": True,
    "type": "png",
}

CommandRunner = Callable[[Sequence[str], bytes, float], subprocess.CompletedProcess[bytes]]

_PNG_MAX_CHUNK_LENGTH = 0x7FFFFFFF
_PNG_IHDR_LENGTH = 13
_PNG_BIT_DEPTHS = {
    0: frozenset({1, 2, 4, 8, 16}),
    2: frozenset({8, 16}),
    3: frozenset({1, 2, 4, 8}),
    4: frozenset({8, 16}),
    6: frozenset({8, 16}),
}


def plantuml_cache_dir(deck_root: str | Path) -> Path:
    """Path cache PlantUML untuk satu root deck."""
    return cache_dir(deck_root, PLANTUML_SUBDIR)


def render_plantuml(
    source: Path,
    cache_dir: Path,
    *,
    environment: Mapping[str, str] | None = None,
    runner: CommandRunner | None = None,
    timeout: float = RENDER_TIMEOUT_SECONDS,
) -> bytes:
    """Render satu berkas ``.puml`` dan kembalikan byte PNG dari cache atau tool."""
    renderer = PlantUmlRenderer(
        cache_dir,
        environment=environment,
        runner=runner,
        timeout=timeout,
    )
    return renderer.render(source)


class PlantUmlRenderer:
    """Renderer PlantUML dengan cache disk dan memo satu proses."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        environment: Mapping[str, str] | None = None,
        runner: CommandRunner | None = None,
        timeout: float = RENDER_TIMEOUT_SECONDS,
    ) -> None:
        self._cache_dir = Path(cache_dir)
        self._environment = environment
        self._runner = runner if runner is not None else _run_command
        self._timeout = timeout
        self._rendered: dict[str, bytes] = {}

    def render(self, source: Path) -> bytes:
        """Render sumber atau pakai cache yang valid tanpa menjalankan Java."""
        source_path = Path(source)
        content = _read_source(source_path)
        digest = _cache_digest(content)
        memo = self._rendered.get(digest)
        if memo is not None:
            return memo
        cache_path = self._cache_dir / f"{CACHE_PREFIX}{digest}.png"
        cached = _read_cache(cache_path)
        if cached is None:
            environment = os.environ if self._environment is None else self._environment
            java, jar = _resolve_tools(environment)
            cached = _render(
                content,
                _RenderRuntime(
                    java=java,
                    jar=jar,
                    runner=self._runner,
                    timeout=self._timeout,
                ),
                source=source_path,
            )
            _write_cache(cache_path, cached)
        self._rendered[digest] = cached
        return cached


def _run_command(
    command: Sequence[str],
    data: bytes,
    timeout: float,
) -> subprocess.CompletedProcess[bytes]:
    """Jalankan perintah tanpa shell dan kirim sumber sebagai stdin."""
    return subprocess.run(
        list(command),
        input=data,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _read_source(source: Path) -> bytes:
    """Baca sumber ``.puml`` dengan error domain input."""
    if source.suffix.lower() != ".puml":
        raise DeckError(DECK_INPUT, "sumber diagram wajib berekstensi .puml", path=str(source))
    if not source.is_file():
        raise DeckError(
            DECK_INPUT,
            "sumber diagram PlantUML tidak ditemukan",
            path=str(source),
        )
    try:
        data = source.read_bytes()
    except OSError as error:
        raise DeckError(
            DECK_INPUT,
            f"sumber diagram tidak dapat dibaca: {error}",
            path=str(source),
        ) from error
    if len(data) > MAX_SOURCE_BYTES:
        raise DeckError(
            DECK_INPUT,
            f"sumber diagram {len(data)} byte melebihi batas {MAX_SOURCE_BYTES} byte",
            path=str(source),
        )
    return data


def _resolve_tools(environment: Mapping[str, str]) -> tuple[Path, Path]:
    """Resolusi Java dan jar wajib dari environment tanpa fallback PATH."""
    missing: list[str] = []
    resolved: dict[str, Path] = {}
    for name in (PLANTUML_ENV_VAR, JAVA_ENV_VAR):
        raw = environment.get(name)
        if not raw:
            missing.append(name)
            continue
        path = Path(raw).expanduser()
        if not path.is_file():
            missing.append(f"{name}={path}")
            continue
        resolved[name] = path.resolve()
    if missing:
        raise DeckError(
            DECK_TOOL,
            "PlantUML membutuhkan environment "
            f"{PLANTUML_ENV_VAR} dan {JAVA_ENV_VAR}; tidak ditemukan: " + ", ".join(missing),
            path=missing[0].partition("=")[0],
        )
    java = resolved[JAVA_ENV_VAR]
    jar = resolved[PLANTUML_ENV_VAR]
    if jar.suffix.lower() != ".jar":
        raise DeckError(
            DECK_TOOL,
            f"{PLANTUML_ENV_VAR} wajib menunjuk berkas plantuml.jar",
            path=PLANTUML_ENV_VAR,
        )
    return java, jar


def _java_command(java: Path, jar: Path) -> tuple[str, ...]:
    """Bangun argumen tetap untuk PlantUML tanpa shell."""
    return (
        str(java),
        "-Djava.awt.headless=true",
        "-jar",
        str(jar),
        "-pipe",
        "-tpng",
        "-charset",
        "UTF-8",
        "-secure",
    )


@dataclass(frozen=True, slots=True)
class _RenderRuntime:
    """Tool Java, jar, runner, dan timeout untuk satu render PlantUML."""

    java: Path
    jar: Path
    runner: CommandRunner
    timeout: float


def _render(
    content: bytes,
    runtime: _RenderRuntime,
    *,
    source: Path,
) -> bytes:
    """Jalankan PlantUML dan validasi PNG dari stdout."""
    command = _java_command(runtime.java, runtime.jar)
    try:
        completed = runtime.runner(command, content, runtime.timeout)
    except subprocess.TimeoutExpired as error:
        raise DeckError(
            DECK_RENDER,
            f"PlantUML melewati batas waktu {runtime.timeout:g} detik",
            path=str(source),
        ) from error
    except OSError as error:
        raise DeckError(
            DECK_RENDER,
            f"PlantUML gagal dijalankan: {error}",
            path=str(source),
        ) from error
    stderr = _decode_stream(completed.stderr).strip()
    if completed.returncode != 0:
        detail = f": {stderr[-2000:]}" if stderr else ""
        raise DeckError(
            DECK_RENDER,
            f"PlantUML gagal (kode {completed.returncode}){detail}",
            path=str(source),
        )
    output = completed.stdout or b""
    if not output:
        raise DeckError(DECK_RENDER, "PlantUML tidak menghasilkan PNG", path=str(source))
    problem = _png_problem(output)
    if problem is not None:
        raise DeckError(
            DECK_RENDER,
            f"output PlantUML bukan PNG valid: {problem}",
            path=str(source),
        )
    return output


def _decode_stream(value: bytes | str | None) -> str:
    """Dekode stderr proses secara toleran untuk pesan error."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _cache_digest(content: bytes) -> str:
    """Hash kanonik dari isi sumber dan opsi render."""
    payload = {
        "format": CACHE_FORMAT,
        "options": RENDER_OPTIONS,
        "source_sha256": hashlib.sha256(content).hexdigest(),
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_cache(path: Path) -> bytes | None:
    """Baca cache valid; entri rusak dihapus agar dirender ulang."""
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if _png_problem(data) is not None:
        with suppress(OSError):
            path.unlink(missing_ok=True)
        return None
    return data


def _write_cache(path: Path, data: bytes) -> None:
    """Tulis cache secara atomik tanpa metadata waktu."""
    temporary: Path | None = None
    descriptor = -1
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
        )
        temporary = Path(name)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    except OSError as error:
        raise DeckError(
            DECK_RENDER,
            f"cache PlantUML tidak dapat ditulis: {error}",
            path=str(path.parent),
        ) from error
    finally:
        if descriptor >= 0:
            with suppress(OSError):
                os.close(descriptor)
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)


@dataclass(frozen=True, slots=True)
class _PngChunk:
    """Satu chunk PNG yang sudah lolos validasi panjang dan CRC."""

    kind: bytes
    payload: bytes
    end: int


def _png_problem(data: bytes) -> str | None:
    """Periksa signature, IHDR, chunk, dan ukuran PNG."""
    header = _png_header_problem(data)
    if header is not None:
        return header
    return _png_chunks_problem(data)


def _png_header_problem(data: bytes) -> str | None:
    """Validasi signature, batas ukuran, dan panjang minimum PNG."""
    if not data:
        return "output kosong"
    if len(data) > MAX_PNG_BYTES:
        return f"ukuran {len(data)} byte melebihi batas {MAX_PNG_BYTES} byte"
    if not data.startswith(PNG_SIGNATURE):
        return "signature PNG tidak valid"
    minimum = len(PNG_SIGNATURE) + 8 + _PNG_IHDR_LENGTH + 4
    if len(data) < minimum:
        return "PNG terlalu pendek"
    return None


def _read_png_chunk(data: bytes, offset: int) -> _PngChunk | str:
    """Baca satu chunk; kembalikan pesan masalah atau chunk tervalidasi."""
    if len(data) - offset < 8:
        return "chunk terpotong"
    length = int.from_bytes(data[offset : offset + 4], "big")
    kind = data[offset + 4 : offset + 8]
    if length > _PNG_MAX_CHUNK_LENGTH:
        return "panjang chunk tidak valid"
    if not kind.isalpha():
        return "tipe chunk tidak valid"
    end = offset + 8 + length
    if end + 4 > len(data):
        return "chunk terpotong"
    payload = data[offset + 8 : end]
    stored_crc = int.from_bytes(data[end : end + 4], "big")
    crc = zlib.crc32(payload, zlib.crc32(kind)) & 0xFFFFFFFF
    if stored_crc != crc:
        return f"CRC chunk {kind.decode('ascii', 'replace')} rusak"
    return _PngChunk(kind=kind, payload=payload, end=end + 4)


def _png_ihdr_problem(chunk: _PngChunk, first: bool) -> str | None:
    """Validasi posisi dan isi chunk IHDR."""
    if first:
        if chunk.kind != b"IHDR" or len(chunk.payload) != _PNG_IHDR_LENGTH:
            return "IHDR tidak valid"
        return _ihdr_problem(chunk.payload)
    if chunk.kind == b"IHDR":
        return "IHDR ganda"
    return None


def _png_iend_problem(chunk: _PngChunk, seen_data: bool, total: int) -> str | None:
    """Validasi chunk IEND dan pastikan tidak ada data setelahnya."""
    if chunk.payload:
        return "IEND tidak valid"
    if not seen_data:
        return "IDAT tidak ditemukan"
    if chunk.end != total:
        return "data setelah IEND"
    return None


def _png_chunks_problem(data: bytes) -> str | None:
    """Telusuri chunk PNG dan kembalikan masalah pertama yang ditemukan."""
    offset = len(PNG_SIGNATURE)
    first = True
    seen_data = False
    while offset < len(data):
        chunk = _read_png_chunk(data, offset)
        if isinstance(chunk, str):
            return chunk
        ihdr = _png_ihdr_problem(chunk, first)
        if ihdr is not None:
            return ihdr
        first = False
        if chunk.kind == b"IDAT":
            seen_data = True
        if chunk.kind == b"IEND":
            return _png_iend_problem(chunk, seen_data, len(data))
        offset = chunk.end
    return "IEND tidak ditemukan"


def _ihdr_problem(payload: bytes) -> str | None:
    """Validasi field IHDR yang memengaruhi pembacaan gambar."""
    width = int.from_bytes(payload[0:4], "big")
    height = int.from_bytes(payload[4:8], "big")
    bit_depth = payload[8]
    color_type = payload[9]
    compression = payload[10]
    filter_method = payload[11]
    interlace = payload[12]
    if width == 0 or height == 0:
        return "dimensi nol"
    allowed_depths = _PNG_BIT_DEPTHS.get(color_type)
    if allowed_depths is None:
        return "color type tidak valid"
    if bit_depth not in allowed_depths:
        return "bit depth tidak valid"
    if compression != 0 or filter_method != 0 or interlace not in {0, 1}:
        return "parameter IHDR tidak valid"
    return None


__all__ = [
    "JAVA_ENV_VAR",
    "MAX_PNG_BYTES",
    "MAX_SOURCE_BYTES",
    "PLANTUML_CACHE_DIR",
    "PLANTUML_ENV_VAR",
    "PNG_SIGNATURE",
    "RENDER_OPTIONS",
    "RENDER_TIMEOUT_SECONDS",
    "CommandRunner",
    "PlantUmlRenderer",
    "plantuml_cache_dir",
    "render_plantuml",
]
