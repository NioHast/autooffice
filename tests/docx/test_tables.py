"""Tes border tabel data, gaya format, dan tabel layout tanpa caption."""

from pathlib import Path

import pytest
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from autooffice.docx.package.package import DOCUMENT_PART, DocumentPackage
from autooffice.docx.package.tables import (
    TableError,
    format_tables,
    table_spec_from_style,
)

SIDES = ("top", "left", "bottom", "right", "insideH", "insideV")


def _table_document(path: Path) -> Path:
    document = Document()
    values = (("A", "B"), ("1", "2"))
    for table_index in range(2):
        table = document.add_table(rows=2, cols=2)
        for row_index, row in enumerate(values):
            for column_index, value in enumerate(row):
                table.cell(row_index, column_index).text = f"{value}{table_index + 1}"

    cell_properties = document.tables[0].cell(0, 0)._tc.get_or_add_tcPr()
    cell_borders = OxmlElement("w:tcBorders")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:color"), "FF0000")
    cell_borders.append(bottom)
    cell_properties.append(cell_borders)

    document.save(path)
    return path


def _tables(package: DocumentPackage) -> list:
    body = package.xml(DOCUMENT_PART).find(qn("w:body"))
    assert body is not None
    return list(body.iter(qn("w:tbl")))


def _borders(table) -> object:
    return table.find(f"{qn('w:tblPr')}/{qn('w:tblBorders')}")


def _border(table, side: str) -> object:
    borders = _borders(table)
    assert borders is not None
    return borders.find(qn(f"w:{side}"))


def _cell_texts(table) -> list[list[str]]:
    return [
        [
            "".join(node.text or "" for node in cell.iter(qn("w:t")))
            for cell in row.findall(qn("w:tc"))
        ]
        for row in table.findall(qn("w:tr"))
    ]


def test_grid_style_sets_full_single_borders(tmp_path: Path) -> None:
    package = DocumentPackage.load(_table_document(tmp_path / "grid.docx"))

    format_tables(package, spec=table_spec_from_style("grid"))

    tables = _tables(package)
    assert len(tables) == 2
    for table in tables:
        for side in SIDES:
            border = _border(table, side)
            assert border is not None
            assert border.get(qn("w:val")) == "single"
            assert border.get(qn("w:sz")) == "4"
            assert border.get(qn("w:color")) == "000000"


def test_scientific_style_keeps_current_borders(tmp_path: Path) -> None:
    package = DocumentPackage.load(_table_document(tmp_path / "scientific.docx"))

    format_tables(package, spec=table_spec_from_style("scientific"))

    expected = {
        "top": ("single", "8"),
        "left": ("nil", None),
        "bottom": ("single", "8"),
        "right": ("nil", None),
        "insideH": ("nil", None),
        "insideV": ("nil", None),
    }
    for table in _tables(package):
        for side, values in expected.items():
            border = _border(table, side)
            assert border is not None
            assert (border.get(qn("w:val")), border.get(qn("w:sz"))) == values


def test_layout_table_ordinal_sets_nil_borders_and_preserves_content(tmp_path: Path) -> None:
    package = DocumentPackage.load(_table_document(tmp_path / "layout.docx"))
    tables = _tables(package)
    before = [_cell_texts(table) for table in tables]

    format_tables(package, layout_tables={1})

    tables = _tables(package)
    for side in SIDES:
        border = _border(tables[0], side)
        assert border is not None
        assert border.get(qn("w:val")) == "nil"

    assert tables[0].find(f".//{qn('w:tcBorders')}") is None

    data_borders = _borders(tables[1])
    assert data_borders is not None
    bottom = data_borders.find(qn("w:bottom"))
    assert bottom is not None
    assert (bottom.get(qn("w:val")), bottom.get(qn("w:sz"))) == ("single", "8")

    assert [_cell_texts(table) for table in tables] == before


def test_unknown_table_style_rejected() -> None:
    with pytest.raises(TableError) as caught:
        table_spec_from_style("full")

    assert caught.value.code == "TABLE-STYLE"
