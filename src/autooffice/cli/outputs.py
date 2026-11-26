"""Penamaan output final, validasi direktori, dan state CLI."""

import os
import re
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
    """Path output final dan state satu build deck."""

    source: Path
    output_dir: Path
    pptx: Path
    state: Path


def resolve_output_directory(source: Path, out: Path | None) -> Path:
    """Tentukan direktori output final untuk satu input.

    ``--out`` menimpa direktori final. Tanpa ``--out``, input di
    ``examples/<nama>/`` memakai ``out/``; input lain memakai direktori input.
    Path yang sudah ada tetapi bukan direktori ditolak sebelum build.
    """
    if out is not None:
        expanded = out.expanduser()
        if _lexists(expanded) and not expanded.is_dir():
            raise CliError(
                f"--out harus direktori, bukan berkas atau symlink rusak: {expanded}",
                code="CLI-OUT-NOT-DIR",
                exit_code=2,
            )
        return expanded

    parent = source.parent
    if parent.parent.name == "examples":
        return parent / "out"
    return parent


def validate_output_directory(path: Path) -> Path:
    """Pastikan direktori output ada atau dapat dibuat, tanpa membuatnya.

    Direktori yang belum ada diperiksa lewat leluhur terdekat: leluhur wajib
    direktori dan dapat ditulisi. Dengan begitu ``--out`` seperti
    ``<berkas>/out`` ditolak sebagai error penggunaan, bukan ``OSError`` baru
    muncul saat ``mkdir`` di build. Fungsi ini tidak menulis apa pun.
    """
    expanded = path.expanduser()
    if _lexists(expanded):
        if not expanded.is_dir():
            raise CliError(
                f"--out harus direktori, bukan berkas atau symlink rusak: {expanded}",
                code="CLI-OUT-NOT-DIR",
                exit_code=2,
                path=str(expanded),
            )
        ancestor = expanded
    else:
        ancestor = _nearest_existing_path(expanded.parent)
        if not ancestor.is_dir():
            raise CliError(
                f"direktori output tidak dapat dibuat karena {ancestor} bukan direktori: "
                f"{expanded}",
                code="CLI-OUT-NOT-DIR",
                exit_code=2,
                path=str(expanded),
            )
    if not _is_writable_directory(ancestor):
        raise CliError(
            f"direktori output tidak dapat dibuat atau diakses: {expanded}",
            code="CLI-OUT-CREATE",
            exit_code=2,
            path=str(expanded),
        )
    return expanded


def docx_output_path(source: Path, report_name: str, out: Path | None = None) -> Path:
    """Path DOCX final: ``<report_name>.docx`` di direktori output."""
    name = _safe_report_name(report_name, source)
    return resolve_output_directory(source, out) / f"{name}.docx"


def validate_deck_input(source: Path) -> None:
    """Validasi nama input, identitas ``.autooffice``, dan berkas state.

    Bagian baca-saja dari validasi output deck, dipakai ``check`` sebagai
    preflight agar penamaan input dan guard state konsisten dengan build dan
    dry-run. Direktori output tidak diperiksa di sini karena ``check`` tidak
    menulis output.
    """
    stem = _deck_stem(source)
    state_root = _safe_state_root(source.parent, source)
    _validated_state_file(state_root / "state", stem, source)


def validate_deck_outputs(
    source: Path,
    out: Path | None = None,
    *,
    require_writable_state: bool = False,
) -> DeckOutputs:
    """Validasi path output dan state deck tanpa membuat apa pun.

    Satu-satunya jalur validasi output deck: build memakai hasilnya untuk
    menulis, dry-run memanggilnya lalu membuang hasil. Pemeriksaan mencakup
    stem input, direktori output (termasuk leluhur yang dapat ditulisi),
    identitas ``.autooffice``, dan berkas state ``state/<stem>.json``. State
    selalu berada di samping YAML agar ``--out`` tidak mengubah identitas
    state.

    ``require_writable_state`` dipakai target ``slides`` karena publish baru
    menulis state setelah presentasi remote berhasil; direktori atau berkas
    state yang tidak dapat ditulis harus ditolak sebelum kredensial dan
    publish.
    """
    stem = _deck_stem(source)
    output_dir = validate_output_directory(resolve_output_directory(source, out))
    state_root = _safe_state_root(source.parent, source)
    state_dir = state_root / "state"
    state_file = _validated_state_file(state_dir, stem, source)
    if require_writable_state:
        _require_writable_state(state_dir, state_file, source)
    return DeckOutputs(
        source=source,
        output_dir=output_dir,
        pptx=output_dir / f"{stem}.pptx",
        state=state_file,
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


def _lexists(path: Path) -> bool:
    """True bila path ada di filesystem, termasuk symlink yang targetnya hilang."""
    try:
        return os.path.lexists(path)
    except OSError:
        return False


def _is_writable_directory(path: Path) -> bool:
    """True bila direktori ada dan dapat ditulisi tanpa menulis apa pun."""
    try:
        return path.is_dir() and os.access(path, os.W_OK | os.X_OK)
    except OSError:
        return False


def _nearest_existing_path(path: Path) -> Path:
    """Kembalikan ``path`` bila ada, atau leluhur terdekat yang ada."""
    current = path
    while not _lexists(current) and current != current.parent:
        current = current.parent
    return current


def _validated_state_file(state_dir: Path, stem: str, source: Path) -> Path:
    """Validasi berkas state yang sudah ada sebelum dibaca atau ditimpa.

    Berkas state harus regular file langsung di ``.autooffice/state`` dan tidak
    boleh symlink/junction. Path yang belum ada dikembalikan apa adanya agar
    pemanggil dapat memeriksa direktori induknya.
    """
    state_file = state_dir / f"{stem}.json"
    if not _lexists(state_file):
        return state_file
    if _is_link(state_file):
        raise CliError(
            f"berkas state tidak boleh symlink/junction: {state_file}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    try:
        resolved = state_file.resolve(strict=True)
        expected_dir = state_dir.resolve()
    except (OSError, RuntimeError) as exc:
        raise CliError(
            f"berkas state tidak dapat di-resolve: {state_file}: {exc}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        ) from exc
    if resolved.parent != expected_dir or not resolved.is_file():
        raise CliError(
            f"berkas state bukan regular file di direktori state: {state_file}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    return resolved


def _require_writable_state(state_dir: Path, state_file: Path, source: Path) -> None:
    """Pastikan berkas state atau direktori induknya dapat ditulis tanpa menulis."""
    if _lexists(state_file):
        try:
            writable = (
                state_file.is_file()
                and os.access(state_file, os.W_OK)
                and _is_writable_directory(state_dir)
            )
        except OSError:
            writable = False
        if not writable:
            raise CliError(
                f"berkas state tidak dapat ditimpa: {state_file}",
                code="CLI-STATE-PATH",
                exit_code=2,
                path=str(source),
            )
        return
    if not _is_writable_directory(_nearest_existing_path(state_dir)):
        raise CliError(
            f"direktori state tidak dapat ditulis: {state_dir}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )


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


def _deck_stem(source: Path) -> str:
    """Ambil dan validasi stem input deck sebelum path apa pun dibentuk."""
    stem = _input_stem(source)
    _validate_output_stem(stem, source, code="CLI-INPUT-NAME", label="nama berkas input")
    return stem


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


_MAX_STATE_DEPTH = 32


def _state_label(path: Path, state_root: Path) -> str:
    """Label relatif stabil untuk pesan error invariant ``.autooffice``."""
    if path == state_root:
        return ".autooffice"
    try:
        relative = path.relative_to(state_root).as_posix()
    except ValueError:
        return str(path)
    return f".autooffice/{relative}"


def _require_real_state_entry(path: Path, state_root: Path, source: Path) -> None:
    """Pastikan satu entri ``.autooffice`` bukan symlink/junction dan di dalam root."""
    label = _state_label(path, state_root)
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError) as exc:
        raise CliError(
            f"{label} tidak dapat di-resolve: {exc}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        ) from exc
    if _is_link(path) or resolved != path:
        if resolved.is_relative_to(state_root):
            raise CliError(
                f"{label} tidak boleh symlink/junction: {path} -> {resolved}",
                code="CLI-STATE-PATH",
                exit_code=2,
                path=str(source),
            )
        raise CliError(
            f"{label} tidak boleh symlink/junction; keluar dari direktori deck: "
            f"{path} -> {resolved}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    if not resolved.is_relative_to(state_root):
        raise CliError(
            f"{label} keluar dari .autooffice",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )


def _validate_state_entries(
    path: Path,
    state_root: Path,
    source: Path,
    *,
    depth: int = 0,
    seen: set[object] | None = None,
) -> None:
    """Telusuri isi ``.autooffice`` dengan batas kedalaman dan penjaga loop."""
    label = _state_label(path, state_root)
    if depth > _MAX_STATE_DEPTH:
        raise CliError(
            f"{label} melebihi batas kedalaman {_MAX_STATE_DEPTH}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    try:
        stat = path.stat()
    except OSError as exc:
        raise CliError(
            f"{label} tidak dapat dibaca: {exc}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        ) from exc
    identity: object = (stat.st_dev, stat.st_ino) if stat.st_ino else str(path)
    tracked = seen if seen is not None else set()
    if identity in tracked:
        raise CliError(
            f"{label} membentuk loop direktori",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    tracked.add(identity)
    try:
        entries = sorted(path.iterdir())
    except OSError as exc:
        raise CliError(
            f"{label} tidak dapat dibaca: {exc}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        ) from exc
    for entry in entries:
        _require_real_state_entry(entry, state_root, source)
        if entry.is_dir():
            _validate_state_entries(
                entry,
                state_root,
                source,
                depth=depth + 1,
                seen=tracked,
            )


def _require_required_cache_directories(state_root: Path, source: Path) -> None:
    """Pastikan setiap direktori cache wajib engine berupa direktori nyata."""
    from autooffice.deck import REQUIRED_CACHE_DIRS

    for name in REQUIRED_CACHE_DIRS:
        candidate = state_root / "cache" / name
        if _lexists(candidate) and (_is_link(candidate) or not candidate.is_dir()):
            raise CliError(
                f"{_state_label(candidate, state_root)} bukan direktori: {candidate}",
                code="CLI-STATE-PATH",
                exit_code=2,
                path=str(source),
            )


def _safe_state_root(document_dir: Path, source: Path) -> Path:
    """Validasi invariant ``.autooffice`` milik deck tanpa daftar subpath.

    Aturannya: ``.autooffice`` harus direktori nyata, dan setiap entri di
    bawahnya (rekursif, kedalaman berapa pun) bukan symlink/junction serta
    resolve di dalam ``.autooffice`` yang sama. Dengan begitu cache baru atau
    subdirektori masa depan otomatis tercakup tanpa allowlist.
    """

    resolved_document = _resolve_document_directory(
        document_dir,
        code="CLI-STATE-PATH",
        source=source,
    )
    state_root = resolved_document / ".autooffice"
    if not _lexists(state_root):
        return state_root
    if _is_link(state_root):
        try:
            link_target = state_root.resolve()
        except OSError, RuntimeError:
            link_target = None
        if link_target is not None and not link_target.is_relative_to(resolved_document):
            raise CliError(
                f".autooffice tidak boleh symlink/junction; keluar dari direktori deck: "
                f"{state_root} -> {link_target}",
                code="CLI-STATE-PATH",
                exit_code=2,
                path=str(source),
            )
        raise CliError(
            f".autooffice tidak boleh symlink/junction: {state_root}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    try:
        resolved_root = state_root.resolve()
    except (OSError, RuntimeError) as exc:
        raise CliError(
            f".autooffice tidak dapat di-resolve: {state_root}: {exc}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        ) from exc
    if resolved_root != state_root or not state_root.is_dir():
        raise CliError(
            f".autooffice bukan direktori nyata: {state_root}",
            code="CLI-STATE-PATH",
            exit_code=2,
            path=str(source),
        )
    _validate_state_entries(state_root, state_root, source)
    for name in ("state", "cache"):
        candidate = state_root / name
        if _lexists(candidate) and not candidate.is_dir():
            raise CliError(
                f".autooffice/{name} bukan direktori: {candidate}",
                code="CLI-STATE-PATH",
                exit_code=2,
                path=str(source),
            )
    _require_required_cache_directories(state_root, source)
    return state_root


__all__ = [
    "DeckOutputs",
    "docx_output_path",
    "ensure_directory",
    "resolve_output_directory",
    "validate_deck_input",
    "validate_deck_outputs",
    "validate_output_directory",
]
