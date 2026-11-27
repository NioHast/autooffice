#!/usr/bin/env python3
"""Ukur hasil efektif style tabel dan daftar dengan Word COM.

Skrip ini opt-in dan tidak dipanggil gate. Pemakaian:

    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --json
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --check
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --pages

``--check`` menuntut header tabel rata tengah dan tebal, sel body rata kiri,
serta border tabel 1 pt hitam. Daftar rapat dan longgar hanya dilaporkan agar
perubahan perataan dapat dibandingkan dengan hasil sebelumnya. ``--pages``
opt-in dan menambahkan jumlah halaman Word setelah repaginasi, tanpa
memperbarui field.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

WD_WITH_IN_TABLE = 12
WD_STATISTIC_PAGES = 2
HEADER_ALIGNMENT = 1
BODY_ALIGNMENT = 0
BOLD = -1
BORDER_LINE_STYLE_SINGLE = 1
BORDER_WIDTH_1PT = 8
BORDER_COLOR_BLACK = 0
BORDER_SIDES = (
    ("top", -1),
    ("left", -2),
    ("bottom", -3),
    ("right", -4),
    ("insideH", -5),
    ("insideV", -6),
)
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


def _body_columns(document: Any) -> list[dict[str, Any]]:
    """Ukur paragraf pertama setiap sel body pada baris kedua tabel pertama."""
    if document.Tables.Count == 0:
        return []
    table = document.Tables(1)
    if table.Rows.Count < 2:
        return []
    return [
        _paragraph(table.Cell(2, index).Range.Paragraphs(1))
        for index in range(1, table.Columns.Count + 1)
    ]


def _borders(table: Any) -> dict[str, dict[str, int]]:
    """Ukur border efektif tabel pertama dari Word."""
    result: dict[str, dict[str, int]] = {}
    for name, index in BORDER_SIDES:
        border = table.Borders(index)
        result[name] = {
            "line_style": int(border.LineStyle),
            "width": int(border.LineWidth),
            "color": int(border.Color),
        }
    return result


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


def measure(path: Path, *, include_pages: bool = False) -> dict[str, Any]:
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
        result = {
            "path": str(path),
            "header": header,
            "body": body,
            "body_columns": _body_columns(document),
            "borders": _borders(document.Tables(1)) if document.Tables.Count else {},
            "lists": _lists(document),
        }
        if include_pages:
            # Repaginasi memakai layout Word saat ini; field TOC tidak diperbarui.
            document.Repaginate()
            result["pages"] = int(document.ComputeStatistics(WD_STATISTIC_PAGES))
        return result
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
    for index, column in enumerate(result.get("body_columns") or [], start=1):
        style = column["style"]
        if style == "TableCellRight" and column["alignment"] != 2:
            failures.append(f"body kolom {index} align {column['alignment']}, diharapkan 2 (right)")
        if style == "TableCellCenter" and column["alignment"] != 1:
            failures.append(
                f"body kolom {index} align {column['alignment']}, diharapkan 1 (center)"
            )
        if style == "TableCell" and column["alignment"] != BODY_ALIGNMENT:
            failures.append(
                f"body kolom {index} align {column['alignment']}, "
                f"diharapkan {BODY_ALIGNMENT} (left)"
            )
    borders = result.get("borders") or {}
    if not borders:
        failures.append("border tabel tidak ditemukan")
    for name, value in borders.items():
        if value["line_style"] != BORDER_LINE_STYLE_SINGLE:
            failures.append(f"border {name} style {value['line_style']}, diharapkan single")
        if value["width"] != BORDER_WIDTH_1PT:
            failures.append(f"border {name} width {value['width']}, diharapkan 1 pt")
        if value["color"] != BORDER_COLOR_BLACK:
            failures.append(f"border {name} color {value['color']}, diharapkan hitam")
    return failures


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; kembalikan kode keluar proses."""
    parser = argparse.ArgumentParser(description="Ukur style tabel dan daftar dengan Word COM.")
    parser.add_argument("docx", type=Path, help="berkas DOCX yang diukur")
    parser.add_argument("--json", action="store_true", help="cetak hasil sebagai JSON")
    parser.add_argument(
        "--check", action="store_true", help="gagalkan bila header/body tidak sesuai"
    )
    parser.add_argument(
        "--pages",
        action="store_true",
        help="ukur jumlah halaman setelah repaginasi tanpa update field",
    )
    arguments = parser.parse_args(argv)

    if not arguments.docx.is_file():
        print(f"DOCX tidak ditemukan: {arguments.docx}", file=sys.stderr)
        return 2
    try:
        result = measure(arguments.docx, include_pages=arguments.pages)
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
        for index, column in enumerate(result["body_columns"], start=1):
            print(
                f"body column {index}: style={column['style']} "
                f"align={column['alignment']} ({column['alignment_name']})"
            )
        for name, value in result["borders"].items():
            print(
                f"border {name}: style={value['line_style']} width={value['width']} "
                f"(1 pt) color={value['color']} (hitam)"
            )
        for style, value in result["lists"].items():
            print(
                f"list {style}: align={value['alignment']} ({value['alignment_name']}) "
                f"bold={value['bold']}"
            )
        if "pages" in result:
            print(f"pages: {result['pages']}")

    failures = _check(result) if arguments.check else []
    for failure in failures:
        print(f"GAGAL: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
