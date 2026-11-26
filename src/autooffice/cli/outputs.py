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
        if resolved.exists() and not resolved.is_dir():
            raise CliError(
                f"path internal bukan direktori: {path}",
                code=code,
                exit_code=2,
                path=str(source),
            )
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
    for parts in (
        ("state",),
        ("cache",),
        ("cache", "plantuml"),
        ("cache", "omml"),
    ):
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
    "docx_output_path",
    "ensure_directory",
    "resolve_output_directory",
    "validate_deck_input",
    "validate_deck_outputs",
    "validate_output_directory",
]
