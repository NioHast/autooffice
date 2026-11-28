"""Tes edge data chart dan linked chart Sheets."""

from types import SimpleNamespace

import pytest

from autooffice.deck.errors import DECK_SLIDES, DeckError
from autooffice.deck.model.ir import ChartIR, SeriesIR
from autooffice.deck.slides.charts import (
    a1_range,
    chart_data,
    chart_legend,
    chart_values,
    data_sha256,
    ensure_chart,
    ensure_workbook,
    sheets_chart_spec,
    spreadsheet_title,
    tab_name_for,
    write_chart_data,
)
from autooffice.deck.slides.state import ChartState, SlidesState


def _chart(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "kind": "bar",
        "categories": ["A", "B"],
        "series": [{"name": "S", "values": [1, 2]}],
    }
    values.update(overrides)
    return values


class FakeSheets:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []
        self.fail_update = False
        self.sheet_id: object = 7
        self.chart_id: object = 42

    def create_spreadsheet(self, title: str) -> str:
        self.calls.append(("create", title))
        return "spreadsheet-1"

    def add_sheet(self, spreadsheet_id: str, title: str) -> int:
        self.calls.append(("sheet", spreadsheet_id, title))
        return self.sheet_id  # type: ignore[return-value]

    def update_values(
        self,
        spreadsheet_id: str,
        range: str,
        values: object,
    ) -> None:
        if self.fail_update:
            raise RuntimeError("update gagal")
        self.calls.append(("values", spreadsheet_id, range, values))

    def add_chart(self, spreadsheet_id: str, sheet_id: int, spec: object) -> int:
        self.calls.append(("chart", spreadsheet_id, sheet_id, spec))
        return self.chart_id  # type: ignore[return-value]

    def update_chart(self, spreadsheet_id: str, chart_id: int, spec: object) -> None:
        self.calls.append(("update_chart", spreadsheet_id, chart_id, spec))


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "pie"},
        {"categories": "AB"},
        {"categories": []},
        {"series": "x"},
        {"series": []},
        {"series": [{"name": ""}]},
        {"series": [{"name": "S", "values": "x"}]},
        {"series": [{"name": "S", "values": [True]}]},
        {"series": [{"name": "S", "values": [1]}]},
        {"unit": ""},
        {"orientation": ""},
        {"legend": "x"},
    ],
)
def test_chart_data_rejects_invalid_fields(overrides: dict[str, object]) -> None:
    with pytest.raises(DeckError, match=DECK_SLIDES):
        chart_data(_chart(**overrides))


def test_chart_data_rejects_multi_series_donut_instead_of_truncating() -> None:
    chart = ChartIR(
        kind="donut",
        alt="Alt",
        categories=("A", "B"),
        series=(
            SeriesIR(name="S1", values=(1.0, 2.0)),
            SeriesIR(name="S2", values=(3.0, 4.0)),
        ),
        unit="unit",
        orientation="horizontal",
        legend=("L1", "L2"),
    )

    with pytest.raises(DeckError, match="satu series"):
        chart_data(chart)


def test_chart_data_accepts_single_series_donut_ir_object() -> None:
    chart = ChartIR(
        kind="donut",
        alt="Alt",
        categories=("A", "B"),
        series=(SeriesIR(name="S1", values=(1.0, 2.0)),),
        unit="unit",
        orientation="horizontal",
        legend=("L1", "L2"),
    )

    data = chart_data(chart)

    assert data.series == (("S1", (1.0, 2.0)),)
    assert data.unit == "unit"
    assert data.legend == ("L1", "L2")


def test_chart_data_reads_object_with_attributes() -> None:
    chart = SimpleNamespace(kind="bar", categories=("A",), series=())

    with pytest.raises(DeckError, match="minimal satu series"):
        chart_data(chart)


def test_chart_values_for_donut_and_multi_series() -> None:
    donut = chart_values(
        {
            "kind": "donut",
            "categories": ["A"],
            "series": [{"name": "S", "values": [1]}],
        }
    )
    bar = chart_values(
        {
            "kind": "bar",
            "categories": ["A", "B"],
            "series": [
                {"name": "S1", "values": [1, 2]},
                {"name": "S2", "values": [3, 4]},
            ],
        }
    )

    assert donut == (("Label", "Nilai"), ("A", 1.0))
    assert bar[0] == ("Category", "S1", "S2")
    assert bar[2] == ("B", 2.0, 4.0)


def test_data_sha256_accepts_rows_and_chart() -> None:
    rows = [("Category", "S"), ("A", 1), ("B", 2)]

    chart_hash = data_sha256(
        {
            "kind": "bar",
            "categories": ["A", "B"],
            "series": [{"name": "S", "values": [1, 2]}],
        }
    )

    assert data_sha256(rows) != chart_hash
    assert len(data_sha256(rows)) == 64


@pytest.mark.parametrize("key", ["", "a" * 101, "a/b", "a[b]"])
def test_tab_name_rejects_invalid_keys(key: str) -> None:
    with pytest.raises(DeckError, match=DECK_SLIDES):
        tab_name_for(key)


def test_a1_range_escapes_tab_and_supports_large_columns() -> None:
    assert a1_range("O'Brien", rows=3, columns=27) == "'O''Brien'!A1:AA3"
    assert tab_name_for("s01.chart1") == "s01.chart1"


@pytest.mark.parametrize(("rows", "columns"), [(0, 1), (1, 0)])
def test_a1_range_rejects_empty_dimensions(rows: int, columns: int) -> None:
    with pytest.raises(DeckError, match="positif"):
        a1_range("tab", rows=rows, columns=columns)


def test_spreadsheet_title_rejects_blank() -> None:
    with pytest.raises(DeckError, match="Judul deck"):
        spreadsheet_title(" ")
    assert spreadsheet_title("Deck") == "AutoOffice Charts - Deck"


def test_ensure_workbook_reuses_state_and_validates_created_id() -> None:
    state = SlidesState(deck_sha256="a" * 64, spreadsheet_id="existing")
    client = FakeSheets()

    assert ensure_workbook(client, state, "Title") == "existing"
    assert ensure_workbook(client, None, "Title") == "spreadsheet-1"

    client.create_spreadsheet = lambda _title: ""  # type: ignore[method-assign]
    with pytest.raises(DeckError, match="spreadsheetId"):
        ensure_workbook(client, None, "Title")


def test_write_chart_data_writes_computed_range() -> None:
    client = FakeSheets()

    write_chart_data(client, "spreadsheet-1", "s01.chart1", _chart())

    assert client.calls[-1][0] == "values"
    assert client.calls[-1][2] == "'s01.chart1'!A1:B3"


def test_ensure_chart_reuses_state_and_resets_tab_mismatch() -> None:
    client = FakeSheets()
    existing = ChartState(tab="old", sheet_id=1, chart_id=2, data_sha256="b" * 64)

    chart = ensure_chart(client, "spreadsheet-1", "s01.chart1", _chart(), {"s01.chart1": existing})

    assert chart.chart_id == 42
    assert any(call[0] == "sheet" for call in client.calls)


@pytest.mark.parametrize("sheet_id", [-1, True, "7"])
def test_ensure_chart_rejects_invalid_sheet_id(sheet_id: object) -> None:
    client = FakeSheets()
    client.sheet_id = sheet_id

    with pytest.raises(DeckError, match="sheetId"):
        ensure_chart(client, "spreadsheet-1", "s01.chart1", _chart(), None)


@pytest.mark.parametrize("chart_id", [0, -1, True, "42"])
def test_ensure_chart_rejects_invalid_chart_id(chart_id: object) -> None:
    client = FakeSheets()
    client.chart_id = chart_id

    with pytest.raises(DeckError, match="chartId"):
        ensure_chart(client, "spreadsheet-1", "s01.chart1", _chart(), None)


def test_ensure_chart_wraps_update_failure() -> None:
    client = FakeSheets()
    client.fail_update = True

    with pytest.raises(DeckError, match="Penulisan data"):
        ensure_chart(client, "spreadsheet-1", "s01.chart1", _chart(), None)


@pytest.mark.parametrize(
    ("chart", "match"),
    [
        (_chart(kind="line"), "basicChart"),
        (_chart(kind="bar", orientation="horizontal", unit="kg"), "basicChart"),
        (_chart(kind="donut"), "pieChart"),
    ],
)
def test_sheets_chart_spec_shapes_chart_kind(chart: dict[str, object], match: str) -> None:
    spec = sheets_chart_spec(chart, sheet_id=7, rows=3, columns=2)

    assert match in spec


@pytest.mark.parametrize(("rows", "columns"), [(1, 2), (2, 1)])
def test_sheets_chart_spec_rejects_small_ranges(rows: int, columns: int) -> None:
    with pytest.raises(DeckError, match="minimal satu data row"):
        sheets_chart_spec(_chart(), sheet_id=7, rows=rows, columns=columns)


@pytest.mark.parametrize(
    "chart",
    [
        _chart(
            kind="bar",
            series=[
                {"name": "A", "values": [1, 2]},
                {"name": "B", "values": [2, 1]},
            ],
        ),
        _chart(
            kind="line",
            series=[
                {"name": "A", "values": [1, 2]},
                {"name": "B", "values": [2, 1]},
            ],
        ),
        _chart(kind="donut", categories=["A", "B"]),
    ],
)
def test_sheets_chart_spec_disables_native_legend(chart: dict[str, object]) -> None:
    spec = sheets_chart_spec(chart, sheet_id=7, rows=3, columns=2)
    native = spec.get("pieChart", spec.get("basicChart"))
    assert isinstance(native, dict)
    assert native["legendPosition"] == "NO_LEGEND"


def test_sheets_chart_spec_horizontal_bar_has_no_axis_title() -> None:
    spec = sheets_chart_spec(
        _chart(orientation="horizontal", unit="kg"),
        sheet_id=7,
        rows=3,
        columns=2,
    )

    basic = spec["basicChart"]
    assert isinstance(basic, dict)
    assert basic["chartType"] == "BAR"
    assert "axis" not in basic
    assert "title" not in spec


def test_chart_legend_uses_explicit_series_or_category_names() -> None:
    assert chart_legend(_chart()) == ("S",)
    assert chart_legend(_chart(legend=["Label A", "Label B"])) == ("Label A", "Label B")
    line = _chart(
        kind="line",
        series=[{"name": "A", "values": [1, 2]}, {"name": "B", "values": [2, 1]}],
    )
    assert chart_legend(line) == ("A", "B")
    assert chart_legend(_chart(kind="donut", categories=["A", "B"])) == ("A", "B")


def test_data_sha256_detects_different_rows() -> None:
    assert data_sha256([("A", 1)]) != data_sha256([("A", 2)])
