"""Entry point filter Pandoc: satu dokumen JSON masuk, satu dokumen JSON keluar.

Berkas ini hanya memakai stdin, stdout, dan stderr. Tidak ada path, log, atau
spanduk versi pada stdout; kegagalan selalu ditulis ke stderr dengan kode error
dan proses keluar dengan status 2.
"""

import json
import os
import sys
from collections.abc import Mapping, Sequence
from typing import Any, TextIO

from autooffice.docx_next.errors import DocxNextError, FilterError
from autooffice.docx_next.filter import run_transforms

__all__ = ["build_context", "load_document", "main", "run"]


def load_document(text: str) -> dict[str, Any]:
    """Parse JSON Pandoc dan pastikan node akar berupa objek."""
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise FilterError(
            "FILTER-INPUT",
            f"JSON tidak valid pada baris {error.lineno} kolom {error.colno}: {error.msg}",
        ) from error
    if not isinstance(value, dict):
        raise FilterError(
            "FILTER-NODE",
            f"node akar harus objek JSON, bukan {type(value).__name__}",
        )
    return {str(key): item for key, item in value.items()}


def build_context(
    document: Mapping[str, Any],
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Susun konteks dari metadata Pandoc dan variabel lingkungan AUTOOFFICE_."""
    source = os.environ if environ is None else environ
    environment = {key: value for key, value in source.items() if key.startswith("AUTOOFFICE_")}
    metadata = document.get("meta", {})
    return {
        "environment": environment,
        "metadata": metadata if isinstance(metadata, dict) else {},
    }


def run(document: dict[str, Any], context: Mapping[str, object] | None = None) -> dict[str, Any]:
    """Jalankan seluruh transformasi pada satu dokumen Pandoc."""
    return run_transforms(document, context)


def _write_error(stream: TextIO, error: DocxNextError) -> None:
    """Tulis satu baris diagnostik tanpa menyentuh stdout."""
    stream.write(f"{error.code}: {error.message}\n")


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Baca satu AST dari stdin, jalankan filter, dan tulis JSON ke stdout."""
    del argv
    input_stream = stdin if stdin is not None else sys.stdin
    output_stream = stdout if stdout is not None else sys.stdout
    error_stream = stderr if stderr is not None else sys.stderr
    try:
        text = input_stream.read()
    except (OSError, UnicodeError) as error:
        message = f"stdin tidak dapat dibaca: {error}"
        _write_error(error_stream, FilterError("FILTER-INPUT", message))
        return 2
    try:
        document = load_document(text)
        context = build_context(document, environ)
        payload = json.dumps(
            run(document, context),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        output_stream.write(f"{payload}\n")
    except DocxNextError as error:
        _write_error(error_stream, error)
        return 2
    except (OSError, TypeError, ValueError) as error:
        _write_error(error_stream, FilterError("FILTER-OUTPUT", f"filter gagal: {error}"))
        return 2
    except Exception as error:  # noqa: BLE001
        _write_error(error_stream, FilterError("FILTER-OUTPUT", f"filter gagal: {error}"))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
