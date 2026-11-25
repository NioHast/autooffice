"""Tes workbook, data chart, dan reuse chart ID."""

from dataclasses import replace
from typing import Any

from autooffice.deck_next.model.ir import ChartIR, SeriesIR
from autooffice.deck_next.slides.charts import (
    a1_range,
    data_sha256,
    ensure_chart,
    ensure_workbook,
    write_chart_data,
)
from autooffice.deck_next.slides.state import ChartState, SlidesState

HASH = "a" * 64


def _chart() -> ChartIR:
    return ChartIR(
        kind="bar",
        title="Penjualan per bulan",
        alt="Grafik batang penjualan",
        categories=("Jan", "Feb", "Mar"),
        series=(SeriesIR("Penjualan", (10.0, 20.0, 30.0)),),
        orientation="vertical",
        unit="kunjungan",
    )


class FakeSheets:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def create_spreadsheet(self, title: str) -> str:
        self.calls.append(("create", title))
        return "spreadsheet-1"

    def add_sheet(self, spreadsheet_id: str, title: str) -> int:
        self.calls.append(("add_sheet", spreadsheet_id, title))
        return 7

    def update_values(
        self,
        spreadsheet_id: str,
        range: str,
        values: tuple[tuple[str | int | float, ...], ...],
    ) -> None:
        self.calls.append(("update_values", spreadsheet_id, range, values))

    def add_chart(self, spreadsheet_id: str, sheet_id: int, spec: dict[str, object]) -> int:
        self.calls.append(("add_chart", spreadsheet_id, sheet_id, spec))
        return 42


def test_ensure_workbook_reuses_state_or_creates_once() -> None:
    sheets = FakeSheets()
    state = SlidesState(deck_sha256=HASH, spreadsheet_id="existing")

    assert ensure_workbook(sheets, state, "AutoOffice Charts - Uji") == "existing"
    assert sheets.calls == []

    created = ensure_workbook(sheets, SlidesState(deck_sha256=HASH), "AutoOffice Charts - Uji")
    assert created == "spreadsheet-1"
    assert sheets.calls == [("create", "AutoOffice Charts - Uji")]


def test_write_chart_data_writes_header_categories_and_values() -> None:
    sheets = FakeSheets()

    write_chart_data(sheets, "spreadsheet-1", "s06.chart1", _chart())

    assert sheets.calls == [
        (
            "update_values",
            "spreadsheet-1",
            "'s06.chart1'!A1:B4",
            (
                ("Category", "Penjualan"),
                ("Jan", 10.0),
                ("Feb", 20.0),
                ("Mar", 30.0),
            ),
        )
    ]
    assert a1_range("s06.chart1", rows=4, columns=2) == "'s06.chart1'!A1:B4"


def test_ensure_chart_reuses_existing_chart_id() -> None:
    sheets = FakeSheets()
    existing = ChartState(
        tab="s06.chart1",
        sheet_id=7,
        chart_id=42,
        data_sha256=data_sha256(_chart()),
    )
    state = SlidesState(
        deck_sha256=HASH,
        spreadsheet_id="spreadsheet-1",
        charts={"s06.chart1": existing},
    )

    chart_state = ensure_chart(
        sheets,
        "spreadsheet-1",
        "s06.chart1",
        _chart(),
        state,
    )

    assert chart_state == existing
    assert [call[0] for call in sheets.calls] == ["update_values"]


def test_ensure_chart_creates_tab_and_chart_without_state() -> None:
    sheets = FakeSheets()

    chart_state = ensure_chart(
        sheets,
        "spreadsheet-1",
        "s06.chart1",
        _chart(),
        None,
    )

    assert chart_state.tab == "s06.chart1"
    assert chart_state.sheet_id == 7
    assert chart_state.chart_id == 42
    assert [call[0] for call in sheets.calls] == ["add_sheet", "update_values", "add_chart"]
    spec = sheets.calls[2][3]
    assert spec["title"] == "Penjualan per bulan"
    assert spec["basicChart"]["chartType"] == "COLUMN"


def test_data_sha256_changes_when_values_change() -> None:
    chart = _chart()
    changed = replace(chart, series=(SeriesIR("Penjualan", (10.0, 20.0, 31.0)),))

    assert data_sha256(chart) == data_sha256(_chart())
    assert data_sha256(chart) != data_sha256(changed)
