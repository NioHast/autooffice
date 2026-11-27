#!/usr/bin/env python3
"""Ukur hasil efektif style tabel dan daftar dengan Word COM.

Skrip ini opt-in dan tidak dipanggil gate. Pemakaian:

    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --json
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --check

``--check`` menuntut header tabel rata tengah dan tebal, serta sel body rata
kiri. Daftar rapat dan longgar hanya dilaporkan agar perubahan perataan dapat
dibandingkan dengan hasil sebelumnya.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WD_WITH_IN_TABLE = 12
HEADER_ALIGNMENT = 1
BODY_ALIGNMENT = 0
BOLD = -1
ALIGNMENT_NAMES = {
    0: "left",
    1: "center",
    2: "right",
    3: "justify",
}
LIST_STYLES = ("Compact", "First Paragraph")


def _paragraph(paragraph: Any) -> dict[str, Any]:
    """Ambil style, perataan, dan ketebalan efektif satu paragraf."""
    alignment = int(paragraph.Format.Alignment)
    return {
        "style": str(paragraph.Style.NameLocal),
        "alignment": alignment,
        "alignment_name": ALIGNMENT_NAMES.get(alignment, "unknown"),
        "bold": int(paragraph.Range.Font.Bold),
    }


def _table_roles(document: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Ukur paragraf pertama sel header dan sel body tabel pertama."""
    if document.Tables.Count == 0:
        return None, None
    table = document.Tables(1)
    header = _paragraph(table.Cell(1, 1).Range.Paragraphs(1))
    body = None
    if table.Rows.Count >= 2:
        body = _paragraph(table.Cell(2, 1).Range.Paragraphs(1))
    return header, body


def _lists(document: Any) -> dict[str, dict[str, Any]]:
    """Ukur paragraf pertama tiap style daftar di luar tabel."""
    found: dict[str, dict[str, Any]] = {}
    for index in range(1, document.Paragraphs.Count + 1):
        paragraph = document.Paragraphs(index)
        if paragraph.Range.Information(WD_WITH_IN_TABLE):
            continue
        style = str(paragraph.Style.NameLocal)
        if style not in LIST_STYLES or style in found:
            continue
        if not paragraph.Range.Text.strip():
            continue
        found[style] = _paragraph(paragraph)
    return found


def measure(path: Path) -> dict[str, Any]:
    """Buka DOCX read-only dan kembalikan hasil pengukuran Word."""
    try:
        import win32com.client
    except ImportError as error:
        raise RuntimeError("pywin32 tidak tersedia; jalankan dengan --with pywin32") from error

    application = win32com.client.DispatchEx("Word.Application")
    application.Visible = False
    application.DisplayAlerts = 0
    document = None
    try:
        document = application.Documents.Open(
            str(path.resolve()),
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        header, body = _table_roles(document)
        return {
            "path": str(path),
            "header": header,
            "body": body,
            "lists": _lists(document),
        }
    finally:
        if document is not None:
            document.Close(False)
        application.Quit()


def _check(result: dict[str, Any]) -> list[str]:
    """Kembalikan daftar kegagalan ekspektasi hasil efektif."""
    failures: list[str] = []
    header = result.get("header")
    body = result.get("body")
    if header is None:
        failures.append("tabel tidak ditemukan")
    else:
        if header["alignment"] != HEADER_ALIGNMENT:
            failures.append(f"header align {header['alignment']}, diharapkan {HEADER_ALIGNMENT}")
        if header["bold"] != BOLD:
            failures.append(f"header bold {header['bold']}, diharapkan {BOLD}")
    if body is None:
        failures.append("baris body tabel tidak ditemukan")
    elif body["alignment"] != BODY_ALIGNMENT:
        failures.append(f"body align {body['alignment']}, diharapkan {BODY_ALIGNMENT}")
    return failures


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; kembalikan kode keluar proses."""
    parser = argparse.ArgumentParser(description="Ukur style tabel dan daftar dengan Word COM.")
    parser.add_argument("docx", type=Path, help="berkas DOCX yang diukur")
    parser.add_argument("--json", action="store_true", help="cetak hasil sebagai JSON")
    parser.add_argument(
        "--check", action="store_true", help="gagalkan bila header/body tidak sesuai"
    )
    arguments = parser.parse_args(argv)

    if not arguments.docx.is_file():
        print(f"DOCX tidak ditemukan: {arguments.docx}", file=sys.stderr)
        return 2
    try:
        result = measure(arguments.docx)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 2

    if arguments.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for role in ("header", "body"):
            value = result[role]
            if value is not None:
                print(
                    f"{role}: style={value['style']} align={value['alignment']} "
                    f"({value['alignment_name']}) bold={value['bold']}"
                )
        for style, value in result["lists"].items():
            print(
                f"list {style}: align={value['alignment']} ({value['alignment_name']}) "
                f"bold={value['bold']}"
            )

    failures = _check(result) if arguments.check else []
    for failure in failures:
        print(f"GAGAL: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
