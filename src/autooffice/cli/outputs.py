"""Penamaan output final, state, dan helper tulis atomik CLI."""

import contextlib
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import CliError

_INVALID_REPORT_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_MAX_OUTPUT_STEM_LENGTH = 200
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "CLOCK$",
        *(f"COM{index}" for index in range(1, 10)),
        *(f"LPT{index}" for index in range(1, 10)),
    }
)


@dataclass(frozen=True, slots=True)
class DeckOutputs:
    """Path output, state, cache, review, dan staging satu build deck."""

    source: Path
    output_dir: Path
    pptx: Path
    transcript: Path
    staging: Path
    state: Path
    cache: Path
    review_dir: Path


def resolve_output_directory(source: Path, out: Path | None) -> Path:
    """Tentukan direktori output final untuk satu input.

    ``--out`` menimpa direktori final. Tanpa ``--out``, input di
    ``examples/<nama>/`` memakai ``out/``; input lain memakai direktori input.
    Path yang sudah ada tetapi bukan direktori ditolak sebelum build.
    """
    if out is not None:
        expanded = out.expanduser()
        if expanded.exists() and not expanded.is_dir():
            raise CliError(
                f"--out harus direktori, bukan berkas: {expanded}",
                code="CLI-OUT-NOT-DIR",
                exit_code=2,
            )
        return expanded

    parent = source.parent
    if parent.parent.name == "examples":
        return parent / "out"
    return parent


def docx_output_path(source: Path, report_name: str, out: Path | None = None) -> Path:
    """Path DOCX final: ``<report_name>.docx`` di direktori output."""
    name = _safe_report_name(report_name, source)
    return resolve_output_directory(source, out) / f"{name}.docx"


def deck_outputs(source: Path, out: Path | None = None) -> DeckOutputs:
    """Bangun path deck final, staging, state, cache, dan review.

    State dan cache selalu berada di samping YAML agar ``--out`` tidak
    mengubah identitas state.
    """
    stem = _input_stem(source)
    _validate_output_stem(stem, source, code="CLI-INPUT-NAME", label="nama berkas input")
    output_dir = resolve_output_directory(source, out)
    state_root = _safe_state_root(source.parent, source)
    return DeckOutputs(
        source=source,
        output_dir=output_dir,
        pptx=output_dir / f"{stem}.pptx",
        transcript=output_dir / f"{stem}.transcript.md",
        staging=output_dir / f"{stem}.slides-upload.pptx",
        state=state_root / "state" / f"{stem}.json",
        cache=state_root / "cache",
        review_dir=state_root / "review",
    )


def ensure_directory(path: Path) -> Path:
    """Buat direktori output bila belum ada dan kembalikan path-nya."""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CliError(
            f"direktori output tidak dapat dibuat: {exc}",
            code="CLI-OUT-CREATE",
            exit_code=2,
            path=str(path),
        ) from exc
    if not path.is_dir():
        raise CliError(
            f"path output bukan direktori: {path}",
            code="CLI-OUT-NOT-DIR",
            exit_code=2,
            path=str(path),
        )
    return path


def atomic_write_text(path: Path, text: str) -> Path:
    """Tulis teks UTF-8 secara atomik ke ``path``."""
    return atomic_write_bytes(path, text.encode("utf-8"))


def atomic_write_bytes(path: Path, data: bytes) -> Path:
    """Tulis byte secara atomik memakai file sementara di direktori tujuan.

    File sementara di-flush dan di-``fsync`` sebelum ``os.replace``. Kegagalan
    serialisasi/penulisan apa pun membersihkan file sementara, bukan hanya
    ``OSError``.
    """
    ensure_directory(path.parent)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception as exc:
        _remove_temporary(temporary)
        raise CliError(
            f"file output tidak dapat ditulis: {path}: {exc}",
            code="CLI-OUT-WRITE",
            exit_code=1,
            path=str(path),
        ) from exc
    return path


def atomic_copy(source: Path, destination: Path) -> Path:
    """Salin file secara atomik dan pertahankan isi byte demi byte."""
    ensure_directory(destination.parent)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            with source.open("rb") as reader:
                shutil.copyfileobj(reader, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    except Exception as exc:
        _remove_temporary(temporary)
        raise CliError(
            f"file tidak dapat disalin ke {destination}: {exc}",
            code="CLI-OUT-COPY",
            exit_code=1,
            path=str(source),
        ) from exc
    return destination


def _remove_temporary(temporary: Path | None) -> None:
    if temporary is None:
        return
    with contextlib.suppress(OSError):
        temporary.unlink(missing_ok=True)


def _safe_report_name(report_name: str, source: Path) -> str:
    text = report_name.strip()
    if not text:
        raise CliError(
            "report_name kosong; isi front matter sebelum build",
            code="CLI-REPORT-NAME",
            exit_code=2,
            path=str(source),
        )
    if _INVALID_REPORT_NAME.search(text) or Path(text).name != text:
        raise CliError(
            f"report_name tidak aman sebagai nama berkas: {report_name!r}",
            code="CLI-REPORT-NAME",
            exit_code=2,
            path=str(source),
        )
    _validate_output_stem(text, source, code="CLI-REPORT-NAME", label="report_name")
    return text


def _input_stem(source: Path) -> str:
    """Ambil stem input dengan menghapus ekstensi yang didukung.

    ``Path.stem`` tidak menghapus suffix pada nama berawalan titik, sehingga
    ``..yaml`` menghasilkan ``..yaml``. Kontrak CLI memakai nama tanpa
    ekstensi secara literal agar ``..yaml``/``...yaml`` dapat ditolak.
    """

    name = source.name
    lowered = name.casefold()
    for suffix in (".yaml", ".md"):
        if lowered.endswith(suffix):
            return name[: -len(suffix)]
    return source.stem


def _validate_output_stem(
    stem: str,
    source: Path,
    *,
    code: str,
    label: str,
) -> None:
    candidate = stem.rstrip(" .")
    if not candidate or candidate in {".", ".."}:
        raise CliError(
            f"{label} tidak memiliki stem yang aman: {stem!r}",
            code=code,
            exit_code=2,
            path=str(source),
        )
    if candidate != stem:
        raise CliError(
            f"{label} tidak boleh berakhir dengan spasi atau titik: {stem!r}",
            code=code,
            exit_code=2,
            path=str(source),
        )
    if _utf16_length(candidate) > _MAX_OUTPUT_STEM_LENGTH:
        raise CliError(
            f"{label} terlalu panjang (maksimum {_MAX_OUTPUT_STEM_LENGTH} karakter): {candidate!r}",
            code=code,
            exit_code=2,
            path=str(source),
        )
    base = candidate.split(".", 1)[0].rstrip(" .").upper()
    if base in _WINDOWS_RESERVED_NAMES:
        raise CliError(
            f"{label} memakai nama perangkat Windows yang dicadangkan: {stem!r}",
            code=code,
            exit_code=2,
            path=str(source),
        )


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _is_link(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or bool(is_junction is not None and is_junction())


def _resolve_document_directory(
    document_dir: Path,
    *,
    code: str,
    source: Path,
) -> Path:
    """Resolve direktori dokumen sekali agar identitas child dapat dibandingkan."""

    try:
        return document_dir.resolve()
    except (OSError, RuntimeError) as exc:
        raise CliError(
            f"direktori dokumen tidak dapat di-resolve: {document_dir}: {exc}",
            code=code,
            exit_code=2,
            path=str(source),
        ) from exc


def _require_exact_internal_path(
    path: Path,
    expected: Path,
    *,
    document_dir: Path,
    code: str,
    source: Path,
) -> Path:
    """Resolve ``path`` dan wajibkan identitasnya tepat sama dengan ``expected``.

    Root internal (``.autooffice`` dan subdirektorinya) boleh berupa
    symlink/junction hanya bila target hasil resolve memiliki parent dan nama
    yang persis sama dengan path yang diharapkan. Junction ke ``.git``,
    ``assets``, direktori dokumen, atau nama lain ditolak agar state tidak
    ditulis di luar identitas workspace.
    """

    is_link = _is_link(path)
    try:
        resolved = path.resolve(strict=True) if is_link else path.resolve()
    except (OSError, RuntimeError) as exc:
        raise CliError(
            f"path internal tidak dapat di-resolve: {path}: {exc}",
            code=code,
            exit_code=2,
            path=str(source),
        ) from exc
    if resolved == expected:
        return resolved
    if resolved == document_dir or not resolved.is_relative_to(document_dir):
        raise CliError(
            f"symlink/junction keluar dari direktori deck: {path} -> {resolved}",
            code=code,
            exit_code=2,
            path=str(source),
        )
    raise CliError(
        f"symlink/junction tidak menunjuk ke path internal yang diharapkan: "
        f"{path} -> {resolved} (diharapkan {expected})",
        code=code,
        exit_code=2,
        path=str(source),
    )


def _safe_state_root(document_dir: Path, source: Path) -> Path:
    """Resolve ``.autooffice`` dan subdir state dengan identitas yang tetap."""

    resolved_document = _resolve_document_directory(
        document_dir,
        code="CLI-STATE-PATH",
        source=source,
    )
    state_root = resolved_document / ".autooffice"
    resolved_state = _require_exact_internal_path(
        state_root,
        state_root,
        document_dir=resolved_document,
        code="CLI-STATE-PATH",
        source=source,
    )
    for parts in (("state",), ("cache",), ("review",), ("cache", "plantuml")):
        expected = resolved_state.joinpath(*parts)
        _require_exact_internal_path(
            expected,
            expected,
            document_dir=resolved_document,
            code="CLI-STATE-PATH",
            source=source,
        )
    return resolved_state


__all__ = [
    "DeckOutputs",
    "atomic_copy",
    "atomic_write_bytes",
    "atomic_write_text",
    "deck_outputs",
    "docx_output_path",
    "ensure_directory",
    "resolve_output_directory",
]
