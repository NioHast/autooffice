"""Konversi LaTeX menjadi elemen OMML melalui Pandoc dan cache disk."""

import copy
import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Never

from lxml import etree

from ..cache import CACHE_ROOT, OMML_SUBDIR, cache_dir
from ..errors import DECK_RENDER, DeckError

OMML_CACHE_DIR = CACHE_ROOT / OMML_SUBDIR

MathKind = Literal["inline", "display"]

A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
A14_M = f"{{{A14_NS}}}m"
M_OMATH = f"{{{M_NS}}}oMath"
M_OMATH_PARA = f"{{{M_NS}}}oMathPara"
SLIDE_PART = "ppt/slides/slide1.xml"
CACHE_FORMAT = 1
CACHE_PREFIX = "omml-"
PANDOC_TIMEOUT_SECONDS = 60.0

CommandRunner = Callable[[Sequence[str], bytes, float], subprocess.CompletedProcess[bytes]]


def _fail(path: str, message: str) -> Never:
    """Lempar error render untuk kegagalan konversi math."""
    raise DeckError(DECK_RENDER, message, path=path)


def _run_command(
    command: Sequence[str],
    data: bytes,
    timeout: float,
) -> subprocess.CompletedProcess[bytes]:
    """Jalankan Pandoc tanpa shell dan kirim markdown sebagai stdin."""
    return subprocess.run(
        list(command),
        input=data,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _decode_stream(value: bytes | str | None) -> str:
    """Dekode stderr proses secara toleran untuk pesan error."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _cache_digest(latex: str, kind: MathKind) -> str:
    """Hash kanonik dari LaTeX dan jenis math."""
    payload = json.dumps(
        {"format": CACHE_FORMAT, "kind": kind, "latex": latex},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _markdown(latex: str, kind: MathKind) -> str:
    """Bungkus LaTeX dalam markdown minimal untuk Pandoc."""
    if kind == "inline":
        return f"${latex}$"
    return f"$$\n{latex}\n$$"


def _parse_xml(data: bytes, path: str) -> etree._Element:
    """Parse XML secara aman."""
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        return etree.fromstring(data, parser=parser)
    except etree.LxmlError as error:
        _fail(path, f"XML math tidak valid: {error}")


def _validate_math(element: etree._Element, kind: MathKind, path: str) -> None:
    """Pastikan elemen a14:m memuat m:oMath dan bentuk display yang benar."""
    if element.tag != A14_M:
        _fail(path, "elemen math Pandoc bukan a14:m")
    if element.find(f".//{M_OMATH}") is None:
        _fail(path, "elemen math Pandoc tidak memuat m:oMath")
    if kind == "display" and element.find(f".//{M_OMATH_PARA}") is None:
        _fail(path, "math display Pandoc tidak memuat m:oMathPara")


def _extract_math(data: bytes, kind: MathKind, path: str) -> etree._Element:
    """Ambil satu elemen a14:m dari slide XML hasil Pandoc."""
    root = _parse_xml(data, path)
    if kind == "inline":
        elements = root.findall(f".//{A14_M}")
        if len(elements) != 1:
            _fail(path, f"Pandoc menghasilkan {len(elements)} elemen a14:m, wajib satu")
        element = elements[0]
    else:
        paragraphs = root.findall(f".//{M_OMATH_PARA}")
        if len(paragraphs) != 1:
            _fail(
                path,
                f"Pandoc menghasilkan {len(paragraphs)} elemen m:oMathPara, wajib satu",
            )
        paragraph = paragraphs[0]
        parent = paragraph.getparent()
        while parent is not None and parent.tag != A14_M:
            parent = parent.getparent()
        if parent is None:
            element = etree.Element(A14_M, nsmap={"a14": A14_NS})
            element.append(copy.deepcopy(paragraph))
        else:
            element = parent
    _validate_math(element, kind, path)
    etree.cleanup_namespaces(element)
    return element


def _read_cache(path: Path, kind: MathKind) -> bytes | None:
    """Baca cache valid; entri rusak dihapus agar dibuat ulang."""
    if path.is_symlink() or not path.is_file():
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    try:
        _parse_cached(data, kind, str(path))
    except DeckError:
        with suppress(OSError):
            path.unlink(missing_ok=True)
        return None
    return data


def _parse_cached(data: bytes, kind: MathKind, path: str) -> etree._Element:
    """Parse dan validasi elemen math dari cache."""
    element = _parse_xml(data, path)
    _validate_math(element, kind, path)
    etree.cleanup_namespaces(element)
    return element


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
            f"cache math tidak dapat ditulis: {error}",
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
class _PandocRuntime:
    """Runner, timeout, dan executable Pandoc untuk satu konverter."""

    runner: CommandRunner
    timeout: float
    executable: str


def _run_pandoc(
    latex: str,
    kind: MathKind,
    runtime: _PandocRuntime,
    *,
    path: str,
) -> bytes:
    """Jalankan Pandoc dan kembalikan slide XML dari PPTX sementara."""
    with tempfile.TemporaryDirectory(prefix=".autooffice-omml-") as raw_directory:
        directory = Path(raw_directory)
        output = directory / "math.pptx"
        command = (
            runtime.executable,
            "--from",
            "markdown+tex_math_dollars",
            "--to",
            "pptx",
            "--output",
            str(output),
        )
        try:
            completed = runtime.runner(
                command,
                _markdown(latex, kind).encode("utf-8"),
                runtime.timeout,
            )
        except subprocess.TimeoutExpired:
            _fail(path, f"Pandoc melewati batas waktu {runtime.timeout:g} detik")
        except OSError as error:
            _fail(path, f"Pandoc gagal dijalankan: {error}")
        stderr = _decode_stream(completed.stderr).strip()
        if completed.returncode != 0:
            detail = f": {stderr[-2000:]}" if stderr else ""
            _fail(path, f"Pandoc gagal (kode {completed.returncode}){detail}")
        if not output.is_file():
            _fail(path, "Pandoc tidak menghasilkan PPTX")
        try:
            with zipfile.ZipFile(output) as archive:
                return archive.read(SLIDE_PART)
        except (KeyError, OSError, zipfile.BadZipFile) as error:
            _fail(path, f"PPTX Pandoc tidak memuat {SLIDE_PART}: {error}")


def omml_cache_dir(deck_root: str | Path) -> Path:
    """Path cache OMML untuk satu root deck."""
    return cache_dir(deck_root, OMML_SUBDIR)


class PandocOmml:
    """Konverter LaTeX ke elemen OMML dengan cache disk dan memo proses."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        runner: CommandRunner | None = None,
        timeout: float = PANDOC_TIMEOUT_SECONDS,
        pandoc: str = "pandoc",
    ) -> None:
        self._cache_dir = Path(cache_dir)
        self._runtime = _PandocRuntime(
            runner=runner if runner is not None else _run_command,
            timeout=timeout,
            executable=pandoc,
        )
        self._memo: dict[str, bytes] = {}

    def convert(self, latex: str, kind: MathKind, *, path: str) -> etree._Element:
        """Kembalikan elemen a14:m untuk satu ekspresi LaTeX."""
        digest = _cache_digest(latex, kind)
        cached = self._memo.get(digest)
        if cached is None:
            cache_path = self._cache_dir / f"{CACHE_PREFIX}{digest}.xml"
            cached = _read_cache(cache_path, kind)
            if cached is None:
                slide = _run_pandoc(
                    latex,
                    kind,
                    self._runtime,
                    path=path,
                )
                element = _extract_math(slide, kind, path)
                cached = etree.tostring(element, encoding="UTF-8")
                _write_cache(cache_path, cached)
            self._memo[digest] = cached
        return copy.deepcopy(_parse_cached(cached, kind, path))


def convert_latex(
    latex: str,
    kind: MathKind,
    cache_dir: Path,
    *,
    path: str,
    runner: CommandRunner | None = None,
) -> etree._Element:
    """Konversi satu ekspresi LaTeX memakai konverter sekali pakai."""
    converter = PandocOmml(cache_dir, runner=runner)
    return converter.convert(latex, kind, path=path)


__all__ = [
    "A14_M",
    "A14_NS",
    "CACHE_FORMAT",
    "M_NS",
    "M_OMATH",
    "M_OMATH_PARA",
    "OMML_CACHE_DIR",
    "PANDOC_TIMEOUT_SECONDS",
    "CommandRunner",
    "MathKind",
    "PandocOmml",
    "convert_latex",
    "omml_cache_dir",
]
