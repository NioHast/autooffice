"""Render satu diagram PlantUML ke PNG melalui subprocess.

Sumber dikirim melalui stdin dan PNG diambil dari stdout. Berkas target hanya
ditulis setelah keluaran lolos batas ukuran dan validasi struktur PNG.
"""

import os
import subprocess
from pathlib import Path

from .constants import (
    DEFAULT_TIMEOUT,
    MAX_ERROR_BYTES,
    MAX_OUTPUT_BYTES,
    SOURCE_DATE_EPOCH,
)
from .errors import PlantUmlError
from .hashing import normalize_code
from .options import RenderOptions
from .png import discard_invalid_png, png_file_problem, png_problem
from .tools import plantuml_command

__all__ = ["render_png"]


def _prepare_target(target: Path) -> bool:
    """Siapkan target; ``True`` bila PNG valid sudah ada dan tidak perlu render."""

    if target.is_file():
        if png_file_problem(target) is None:
            return True
        discard_invalid_png(target)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menyiapkan folder gambar {target.parent}: {exc}",
            code="PLANTUML-OUTPUT",
        ) from exc
    return False


def _render_environment() -> dict[str, str]:
    """Environment render deterministik tanpa mengubah variabel lain."""

    environment = dict(os.environ)
    environment["SOURCE_DATE_EPOCH"] = SOURCE_DATE_EPOCH
    return environment


def _invoke(
    command: list[str],
    code: str,
    timeout: int,
    target: Path,
    executable: str,
) -> subprocess.CompletedProcess[bytes]:
    """Jalankan PlantUML dan ubah kegagalan proses menjadi error domain."""

    try:
        return subprocess.run(
            command,
            input=normalize_code(code).encode("utf-8"),
            capture_output=True,
            timeout=timeout,
            check=False,
            env=_render_environment(),
        )
    except subprocess.TimeoutExpired as exc:
        raise PlantUmlError(
            f"PlantUML melebihi batas waktu {timeout} detik untuk {target.name}.",
            code="PLANTUML-TIMEOUT",
        ) from exc
    except OSError as exc:
        uses_java = Path(executable).suffix.lower() == ".jar"
        label = (
            "Gagal menjalankan Java untuk PlantUML" if uses_java else "Gagal menjalankan PlantUML"
        )
        raise PlantUmlError(
            f"{label}: {exc}",
            code="PLANTUML-JAVA" if uses_java else "PLANTUML-EXEC",
        ) from exc


def _error_detail(completed: subprocess.CompletedProcess[bytes]) -> str:
    """Ambil detail stderr, atau stdout pendek bila stderr kosong."""

    raw = completed.stderr
    if not raw and len(completed.stdout) <= 2000:
        raw = completed.stdout
    detail = raw.decode("utf-8", "replace").strip()
    if not detail:
        return ""
    return f": {detail[-2000:]}"


def _returncode_error(completed: subprocess.CompletedProcess[bytes], target: Path) -> PlantUmlError:
    """Petakan kode keluar PlantUML menjadi error dengan kode stabil."""

    if completed.returncode == 200:
        message = f"PlantUML gagal (kode 200): kesalahan sintaks diagram untuk {target.name}"
        code_name = "PLANTUML-SYNTAX"
    elif completed.returncode == 50:
        message = f"PlantUML gagal (kode 50): tidak ada diagram untuk dirender pada {target.name}"
        code_name = "PLANTUML-NO-DIAGRAM"
    else:
        message = f"PlantUML gagal (kode {completed.returncode}) untuk {target.name}"
        code_name = "PLANTUML-FAILED"
    return PlantUmlError(f"{message}{_error_detail(completed)}", code=code_name)


def _validate_output(completed: subprocess.CompletedProcess[bytes], target: Path) -> bytes:
    """Pastikan stdout adalah PNG lengkap dan tidak melebihi batas."""

    if len(completed.stderr) > MAX_ERROR_BYTES:
        raise PlantUmlError(
            f"Output stderr PlantUML melebihi batas {MAX_ERROR_BYTES} byte untuk {target.name}.",
            code="PLANTUML-OUTPUT",
        )
    if completed.returncode != 0:
        raise _returncode_error(completed, target)
    output = completed.stdout
    if not output:
        raise PlantUmlError(
            f"PlantUML tidak menghasilkan PNG untuk {target.name}.",
            code="PLANTUML-OUTPUT",
        )
    if len(output) > MAX_OUTPUT_BYTES:
        raise PlantUmlError(
            f"Output PlantUML melebihi batas {MAX_OUTPUT_BYTES} byte untuk {target.name}.",
            code="PLANTUML-OUTPUT",
        )
    problem = png_problem(output)
    if problem is not None:
        raise PlantUmlError(
            f"Output PlantUML bukan PNG valid untuk {target.name}: {problem}.",
            code="PLANTUML-OUTPUT",
        )
    return output


def _write_output(target: Path, data: bytes) -> None:
    """Tulis PNG hasil render dan bersihkan target bila penulisan gagal."""

    try:
        target.write_bytes(data)
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise PlantUmlError(
            f"Gagal menulis PNG PlantUML {target}: {exc}",
            code="PLANTUML-OUTPUT",
        ) from exc


def render_png(
    code: str,
    output_png: str | Path,
    executable: str,
    options: RenderOptions,
    timeout: int = DEFAULT_TIMEOUT,
) -> Path:
    """Render satu diagram ke ``output_png`` memakai PlantUML."""

    target = Path(output_png)
    if _prepare_target(target):
        return target
    completed = _invoke(
        plantuml_command(executable, options),
        code,
        timeout,
        target,
        executable,
    )
    _write_output(target, _validate_output(completed, target))
    return target
