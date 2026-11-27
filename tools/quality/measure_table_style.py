#!/usr/bin/env python3
"""Ukur hasil efektif style tabel dan daftar dengan Word COM.

Skrip ini opt-in dan tidak dipanggil gate. Pemakaian:

    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --json
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --check
    uv run --with pywin32 python tools/quality/measure_table_style.py DOCX --pages

``--check`` mengiterasi semua tabel tingkat dokumen. Tabel isi harus memakai
header center+bold, body sesuai style peran, dan border 1 pt hitam. Tabel
header-only valid: semua sel header diperiksa dan ketiadaan body tidak
menggagalkan. Tabel layout (``TableLayout``/``FigureTable``) harus tanpa
border. Daftar rapat dan longgar hanya dilaporkan agar perubahan perataan
dapat dibandingkan dengan hasil sebelumnya.

Batasan: tabel bersarang dan sel gabungan tidak diukur per kolom karena
``Table.Cell(row, column)`` tidak lagi menunjuk satu kolom logis. ``--pages``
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
BODY_ALIGNMENTS = {
    "TableCell": 0,
    "TableCellRight": 2,
    "TableCellCenter": 1,
}
BOLD = -1
BORDER_LINE_STYLE_NONE = 0
BORDER_LINE_STYLE_SINGLE = 1
# Word mengembalikan 9999999 (wdUndefined) untuk border style yang seluruhnya
# nil; nilai itu bukan border yang terlihat.
BORDER_LINE_STYLE_UNDEFINED = 9999999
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
TABLE_LAYOUT_STYLES = frozenset({"TableLayout", "FigureTable"})


def _paragraph(paragraph: Any) -> dict[str, Any]:
    """Ambil style, perataan, dan ketebalan efektif satu paragraf."""
    alignment = int(paragraph.Format.Alignment)
    return {
        "style": str(paragraph.Style.NameLocal),
        "alignment": alignment,
        "alignment_name": ALIGNMENT_NAMES.get(alignment, "unknown"),
        "bold": int(paragraph.Range.Font.Bold),
    }


def _table_roles(table: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Ukur paragraf pertama sel header dan sel body satu tabel."""
    header = _paragraph(table.Cell(1, 1).Range.Paragraphs(1))
    body = None
    if table.Rows.Count >= 2:
        body = _paragraph(table.Cell(2, 1).Range.Paragraphs(1))
    return header, body


def _row_columns(table: Any, row: int) -> list[dict[str, Any]]:
    """Ukur paragraf pertama setiap sel pada satu baris tabel."""
    if table.Rows.Count < row:
        return []
    return [
        _paragraph(table.Cell(row, index).Range.Paragraphs(1))
        for index in range(1, table.Columns.Count + 1)
    ]


def _body_columns(table: Any) -> list[dict[str, Any]]:
    """Ukur paragraf pertama setiap sel body pada baris kedua satu tabel."""
    return _row_columns(table, 2)


def _border(border: Any) -> dict[str, int]:
    """Ambil nilai satu objek border Word."""
    return {
        "line_style": int(border.LineStyle),
        "width": int(border.LineWidth),
        "color": int(border.Color),
    }


def _borders(table: Any) -> dict[str, dict[str, int]]:
    """Ukur border efektif satu tabel dari Word."""
    return {name: _border(table.Borders(index)) for name, index in BORDER_SIDES}


def _cell_borders(cell: Any) -> dict[str, dict[str, int]]:
    """Ukur empat border luar satu sel.

    Word tidak menyediakan ``insideH``/``insideV`` pada objek ``Cell``; border
    dalam tetap diperiksa pada level tabel.
    """
    sides = (
        ("top", -1),
        ("left", -2),
        ("bottom", -3),
        ("right", -4),
    )
    return {name: _border(cell.Borders(index)) for name, index in sides}


def _table(table: Any, index: int) -> dict[str, Any]:
    """Ukur satu tabel beserta peran header, body, dan bordernya."""
    style = str(table.Style.NameLocal)
    header, body = _table_roles(table)
    return {
        "index": index,
        "style": style,
        "is_layout": style in TABLE_LAYOUT_STYLES,
        "rows": table.Rows.Count,
        "header": header,
        "header_columns": _row_columns(table, 1),
        "body": body,
        "body_columns": _body_columns(table),
        "borders": _borders(table),
        "cell_borders": [
            _cell_borders(table.Range.Cells(index))
            for index in range(1, table.Range.Cells.Count + 1)
        ],
    }


def _tables(document: Any) -> list[dict[str, Any]]:
    """Ukur semua tabel tingkat dokumen."""
    return [_table(document.Tables(index), index) for index in range(1, document.Tables.Count + 1)]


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
        result = {
            "path": str(path),
            "tables": _tables(document),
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


def _check_content_table(table: dict[str, Any]) -> list[str]:
    """Periksa satu tabel isi: header, body per kolom, dan border."""
    prefix = f"tabel {table['index']}"
    failures: list[str] = []
    header = table.get("header")
    headers = table.get("header_columns") or ([] if header is None else [header])
    if not headers:
        failures.append(f"{prefix}: header tidak ditemukan")
    for index, cell in enumerate(headers, start=1):
        if cell["style"] != "TableHeader":
            failures.append(
                f"{prefix}: header kolom {index} style {cell['style']}, diharapkan TableHeader"
            )
        if cell["alignment"] != HEADER_ALIGNMENT:
            failures.append(
                f"{prefix}: header kolom {index} align {cell['alignment']}, "
                f"diharapkan {HEADER_ALIGNMENT}"
            )
        if cell["bold"] != BOLD:
            failures.append(
                f"{prefix}: header kolom {index} bold {cell['bold']}, diharapkan {BOLD}"
            )
    body = table.get("body")
    if table.get("rows", 2) >= 2:
        if body is None:
            failures.append(f"{prefix}: baris body tidak ditemukan")
        else:
            failures.extend(_body_alignment_failure(prefix, "body", body))
            for index, column in enumerate(table.get("body_columns") or [], start=1):
                failures.extend(_body_alignment_failure(prefix, f"body kolom {index}", column))
    borders = table.get("borders") or {}
    if not borders:
        failures.append(f"{prefix}: border tidak ditemukan")
    for name, value in borders.items():
        if value["line_style"] != BORDER_LINE_STYLE_SINGLE:
            failures.append(
                f"{prefix}: border {name} style {value['line_style']}, diharapkan single"
            )
        if value["width"] != BORDER_WIDTH_1PT:
            failures.append(f"{prefix}: border {name} width {value['width']}, diharapkan 1 pt")
        if value["color"] != BORDER_COLOR_BLACK:
            failures.append(f"{prefix}: border {name} color {value['color']}, diharapkan hitam")
    return failures


def _body_alignment_failure(
    prefix: str,
    label: str,
    cell: dict[str, Any],
) -> list[str]:
    """Bandingkan perataan sel body dengan perataan style perannya."""
    expected = BODY_ALIGNMENTS.get(cell["style"])
    if expected is None:
        # Sel berisi list/code/gambar tidak memakai style peran; perataan
        # kolom tidak berlaku dan tidak dapat diharapkan.
        return []
    if cell["alignment"] != expected:
        return [
            f"{prefix}: {label} style {cell['style']} align {cell['alignment']}, "
            f"diharapkan {expected}"
        ]
    return []


def _check_layout_table(table: dict[str, Any]) -> list[str]:
    """Periksa tabel layout: seluruh border tabel dan sel harus tidak ada.

    ``wdUndefined`` hanya diterima bila tabel dan semua sel juga melaporkan
    border tanpa garis. Nilai itu tidak otomatis dianggap aman karena Word
    memakainya untuk campuran border juga.
    """
    prefix = f"tabel {table['index']}"
    failures: list[str] = []
    no_border = {BORDER_LINE_STYLE_NONE, BORDER_LINE_STYLE_UNDEFINED}
    borders = table.get("borders") or {}
    if not borders:
        failures.append(f"{prefix}: border layout tidak ditemukan")
    for name, value in borders.items():
        if value["line_style"] not in no_border:
            failures.append(
                f"{prefix}: border layout {name} style {value['line_style']}, "
                "diharapkan tanpa border"
            )
    cells = table.get("cell_borders") or []
    if not cells:
        failures.append(f"{prefix}: border sel layout tidak ditemukan")
    for index, cell in enumerate(cells, start=1):
        for name, value in cell.items():
            if value["line_style"] not in no_border:
                failures.append(
                    f"{prefix}: border sel {index} {name} style {value['line_style']}, "
                    "diharapkan tanpa border"
                )
    return failures


def _check(result: dict[str, Any]) -> list[str]:
    """Kembalikan daftar kegagalan ekspektasi hasil efektif."""
    tables = result.get("tables") or []
    if not tables:
        return ["tabel tidak ditemukan"]
    failures: list[str] = []
    for table in tables:
        if table["is_layout"]:
            failures.extend(_check_layout_table(table))
        else:
            failures.extend(_check_content_table(table))
    return failures


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; kembalikan kode keluar proses."""
    parser = argparse.ArgumentParser(description="Ukur style tabel dan daftar dengan Word COM.")
    parser.add_argument("docx", type=Path, help="berkas DOCX yang diukur")
    parser.add_argument("--json", action="store_true", help="cetak hasil sebagai JSON")
    parser.add_argument(
        "--check", action="store_true", help="gagalkan bila tabel/daftar tidak sesuai"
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
        for table in result["tables"]:
            kind = "layout" if table["is_layout"] else "content"
            print(f"table {table['index']}: style={table['style']} ({kind})")
            for role in ("header", "body"):
                value = table[role]
                if value is not None:
                    print(
                        f"{role}: style={value['style']} align={value['alignment']} "
                        f"({value['alignment_name']}) bold={value['bold']}"
                    )
            for index, column in enumerate(table["body_columns"], start=1):
                print(
                    f"body column {index}: style={column['style']} "
                    f"align={column['alignment']} ({column['alignment_name']})"
                )
            for name, value in table["borders"].items():
                print(
                    f"border {name}: style={value['line_style']} width={value['width']} "
                    f"color={value['color']}"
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
