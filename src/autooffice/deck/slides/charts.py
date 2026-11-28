"""Data chart dan linked chart Sheets untuk adapter Slides deck v2.

Protokol ``SheetsClient`` sengaja sempit agar fake client mudah dibuat dan
adapter Google asli tidak membocorkan tipe SDK ke domain deck.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, cast, runtime_checkable

from ..model.ir import ChartIR, SeriesIR
from .errors import SlidesError
from .state import ChartState, SlidesState

CellValue = str | int | float
MAX_TAB_LENGTH = 100
_TAB_FORBIDDEN = frozenset("'[]:*?/\\")


@runtime_checkable
class SheetsClient(Protocol):
    """Operasi Sheets minimum yang dibutuhkan publisher Slides."""

    def create_spreadsheet(self, title: str) -> str:
        """Buat spreadsheet baru dan kembalikan ID-nya."""

    def add_sheet(self, spreadsheet_id: str, title: str) -> int:
        """Tambah tab dan kembalikan sheet ID."""

    def update_values(
        self,
        spreadsheet_id: str,
        range: str,
        values: Sequence[Sequence[CellValue]],
    ) -> None:
        """Tulis nilai ke satu range A1."""

    def add_chart(self, spreadsheet_id: str, sheet_id: int, spec: Mapping[str, object]) -> int:
        """Buat chart Sheets dan kembalikan chart ID."""

    def update_chart(
        self,
        spreadsheet_id: str,
        chart_id: int,
        spec: Mapping[str, object],
    ) -> None:
        """Ganti spec chart yang sudah ada tanpa mengubah chart ID."""


@dataclass(frozen=True, slots=True)
class ChartData:
    """Data chart yang sudah dinormalisasi dari ``ChartIR`` atau mapping."""

    kind: str
    categories: tuple[str, ...]
    series: tuple[tuple[str, tuple[float, ...]], ...]
    unit: str | None = None
    orientation: str | None = None
    legend: tuple[str, ...] | None = None


def _text(value: object, *, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SlidesError(f"Chart field '{path}' wajib teks non-kosong.", path=path)
    return value


def _number(value: object, *, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SlidesError(f"Chart field '{path}' wajib berupa angka.", path=path)
    return float(value)


def _chart_fields(
    chart: ChartIR | Mapping[str, object],
) -> tuple[Mapping[str, object] | None, object, object, object]:
    """Ambil field chart dari mapping atau ``ChartIR`` tanpa normalisasi."""
    if isinstance(chart, Mapping):
        return (
            chart,
            chart.get("kind"),
            chart.get("categories"),
            chart.get("series"),
        )
    return (None, chart.kind, chart.categories, chart.series)


def _chart_kind(value: object) -> str:
    """Validasi kind chart yang didukung."""
    if not isinstance(value, str) or value not in {"bar", "line", "donut"}:
        raise SlidesError("Chart kind wajib salah satu dari bar, line, atau donut.")
    return value


def _chart_categories(value: object) -> tuple[str, ...]:
    """Validasi categories chart menjadi tuple teks tidak kosong."""
    if not isinstance(value, Sequence) or isinstance(value, bytes | str):
        raise SlidesError("Chart categories wajib berupa array.", path="chart.categories")
    categories = tuple(str(item) for item in value)
    if not categories:
        raise SlidesError("Chart categories tidak boleh kosong.", path="chart.categories")
    return categories


def _series_fields(raw_series: object, index: int) -> tuple[str, object]:
    """Ambil nama dan nilai mentah satu seri dari ``SeriesIR`` atau mapping."""
    if isinstance(raw_series, SeriesIR):
        return (
            _text(raw_series.name, path=f"chart.series[{index}].name"),
            raw_series.values,
        )
    if isinstance(raw_series, Mapping):
        series_mapping = cast("Mapping[str, object]", raw_series)
        return (
            _text(
                series_mapping.get("name"),
                path=f"chart.series[{index}].name",
            ),
            series_mapping.get("values"),
        )
    raise SlidesError(
        f"Chart series[{index}] wajib SeriesIR atau mapping dengan name dan values.",
        path=f"chart.series[{index}]",
    )


def _series_values(value: object, index: int) -> tuple[float, ...]:
    """Validasi nilai seri menjadi tuple angka."""
    if not isinstance(value, Sequence) or isinstance(value, bytes | str):
        raise SlidesError(
            f"Chart series[{index}].values wajib berupa array.",
            path=f"chart.series[{index}].values",
        )
    return tuple(
        _number(item, path=f"chart.series[{index}].values[{value_index}]")
        for value_index, item in enumerate(value)
    )


def _chart_series(
    value: object,
    categories: tuple[str, ...],
) -> list[tuple[str, tuple[float, ...]]]:
    """Normalisasi seluruh seri dan samakan panjang nilai dengan kategori."""
    if not isinstance(value, Sequence) or isinstance(value, bytes | str):
        raise SlidesError("Chart series wajib berupa array.", path="chart.series")
    series: list[tuple[str, tuple[float, ...]]] = []
    for index, raw_series in enumerate(value):
        name, values_raw = _series_fields(raw_series, index)
        values = _series_values(values_raw, index)
        if len(values) != len(categories):
            raise SlidesError(
                f"Chart series '{name}' memiliki {len(values)} nilai untuk "
                f"{len(categories)} kategori.",
                path=f"chart.series[{index}].values",
            )
        series.append((name, values))
    if not series:
        raise SlidesError("Chart wajib memiliki minimal satu series.", path="chart.series")
    return series


def _optional_chart_value(
    chart: ChartIR | Mapping[str, object],
    raw: Mapping[str, object] | None,
    key: str,
) -> object:
    """Ambil field opsional chart dari mapping atau ``ChartIR``."""
    if raw is not None:
        return raw.get(key)
    return getattr(chart, key)


def _optional_chart_text(
    chart: ChartIR | Mapping[str, object],
    raw: Mapping[str, object] | None,
    key: str,
) -> str | None:
    """Normalisasi field teks opsional chart."""
    value = _optional_chart_value(chart, raw, key)
    return None if value is None else _text(value, path=f"chart.{key}")


def _optional_legend(
    chart: ChartIR | Mapping[str, object],
    raw: Mapping[str, object] | None,
) -> tuple[str, ...] | None:
    """Normalisasi legend chart opsional."""
    value = _optional_chart_value(chart, raw, "legend")
    if value is None:
        return None
    if not isinstance(value, Sequence) or isinstance(value, bytes | str):
        raise SlidesError("Chart legend wajib berupa array teks.", path="chart.legend")
    return tuple(str(item) for item in value)


def chart_data(chart: ChartIR | Mapping[str, object]) -> ChartData:
    """Normalisasi chart IR atau mapping menjadi data bertipe."""
    raw, kind_value, categories_value, series_value = _chart_fields(chart)
    kind = _chart_kind(kind_value)
    categories = _chart_categories(categories_value)
    series = _chart_series(series_value, categories)
    if kind == "donut" and len(series) > 1:
        raise SlidesError(
            f"Chart donut hanya mendukung satu series; ditemukan {len(series)} series.",
            path="chart.series",
        )
    return ChartData(
        kind=kind,
        categories=categories,
        series=tuple(series),
        unit=_optional_chart_text(chart, raw, "unit"),
        orientation=_optional_chart_text(chart, raw, "orientation"),
        legend=_optional_legend(chart, raw),
    )


def chart_legend(chart: ChartIR | Mapping[str, object]) -> tuple[str, ...]:
    """Legend efektif: isi YAML bila ada, selain itu seri atau kategori chart."""
    if isinstance(chart, ChartIR):
        return chart.legend_items
    data = chart_data(chart)
    if data.legend is not None:
        return data.legend
    if data.kind == "donut":
        return data.categories
    return tuple(name for name, _ in data.series)


def chart_values(chart: ChartIR | Mapping[str, object]) -> tuple[tuple[CellValue, ...], ...]:
    """Header baris pertama dan data baris berikutnya tanpa formula."""
    data = chart_data(chart)
    if data.kind == "donut":
        _name, values = data.series[0]
        return (
            ("Label", "Nilai"),
            *((category, value) for category, value in zip(data.categories, values, strict=True)),
        )
    header: tuple[CellValue, ...] = ("Category", *(name for name, _ in data.series))
    rows: list[tuple[CellValue, ...]] = [header]
    for index, category in enumerate(data.categories):
        rows.append((category, *(values[index] for _, values in data.series)))
    return tuple(rows)


def _sha256(payload: object) -> str:
    """SHA-256 kanonik untuk payload JSON deterministik."""
    canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def data_sha256(chart: ChartIR | Mapping[str, object] | Sequence[Sequence[CellValue]]) -> str:
    """Hash deterministik data chart untuk mendeteksi perubahan.

    Sequence baris diterima agar pemanggil dapat memverifikasi nilai yang
    benar-benar ditulis tanpa membentuk ``ChartIR`` lagi.
    """
    if isinstance(chart, Sequence) and not isinstance(chart, bytes | str | Mapping):
        return _sha256([list(row) for row in chart])
    data = chart_data(cast("ChartIR | Mapping[str, object]", chart))
    return _sha256(
        {
            "kind": data.kind,
            "categories": list(data.categories),
            "series": [{"name": name, "values": list(values)} for name, values in data.series],
            "unit": data.unit,
            "orientation": data.orientation,
            "legend": None if data.legend is None else list(data.legend),
        }
    )


def spec_sha256(spec: Mapping[str, object]) -> str:
    """Hash deterministik spec chart Sheets untuk mendeteksi perubahan spec."""
    return _sha256(spec)


def tab_name_for(chart_key: str) -> str:
    """Nama tab stabil dan aman untuk satu chart key."""
    value = chart_key.strip()
    if not value:
        raise SlidesError("chart key tidak boleh kosong untuk nama tab.")
    if len(value) > MAX_TAB_LENGTH:
        raise SlidesError(
            f"chart key '{chart_key}' melebihi {MAX_TAB_LENGTH} karakter untuk nama tab."
        )
    if any(character in _TAB_FORBIDDEN for character in value):
        raise SlidesError(f"chart key '{chart_key}' memuat karakter terlarang untuk nama tab.")
    return value


def a1_range(tab_name: str, rows: int, columns: int) -> str:
    """Range A1 dengan nama tab di-escape untuk apostrof."""
    if rows <= 0 or columns <= 0:
        raise SlidesError("Range A1 memerlukan baris dan kolom positif.")
    escaped = tab_name.replace("'", "''")
    return f"'{escaped}'!A1:{_column_letter(columns)}{rows}"


def spreadsheet_title(deck_title: str) -> str:
    """Nama spreadsheet sesuai kontrak ``AutoOffice Charts - <meta.title>``."""
    title = deck_title.strip()
    if not title:
        raise SlidesError("Judul deck kosong; nama spreadsheet tidak dapat dibentuk.")
    return f"AutoOffice Charts - {title}"


def ensure_workbook(client: SheetsClient, state: SlidesState | None, title: str) -> str:
    """Reuse spreadsheet dari state atau buat satu spreadsheet baru."""
    if state is not None and state.spreadsheet_id:
        return state.spreadsheet_id
    created = client.create_spreadsheet(_text(title, path="spreadsheet.title"))
    if not isinstance(created, str) or not created.strip():
        raise SlidesError("Sheets tidak mengembalikan spreadsheetId.")
    return created


def write_chart_data(
    client: SheetsClient,
    spreadsheet_id: str,
    chart_key: str,
    chart: ChartIR | Mapping[str, object],
) -> None:
    """Tulis header, kategori, dan nilai satu chart ke tab miliknya."""
    tab = tab_name_for(chart_key)
    values = chart_values(chart)
    client.update_values(
        spreadsheet_id,
        a1_range(tab, rows=len(values), columns=len(values[0])),
        values,
    )


def ensure_chart(
    client: SheetsClient,
    spreadsheet_id: str,
    chart_key: str,
    chart: ChartIR | Mapping[str, object],
    state: SlidesState | Mapping[str, ChartState] | None,
) -> ChartState:
    """Pastikan tab, data, dan chart object ada; pertahankan chart ID saat update.

    Data hanya ditulis ulang bila ``data_sha256`` berubah. Spec chart
    dibandingkan lewat ``spec_sha256`` agar perubahan ``kind``/``title`` tetap
    terkirim tanpa membuat chart baru dan memutus link Slides.
    """
    tab = tab_name_for(chart_key)
    charts = _charts_from_state(state)
    existing = charts.get(chart_key)
    if existing is not None and existing.tab != tab:
        existing = None
    sheet_id = (
        existing.sheet_id
        if existing is not None
        else _checked_sheet_id(client.add_sheet(spreadsheet_id, tab), tab=tab)
    )
    values = chart_values(chart)
    data_hash = data_sha256(values)
    if existing is None or existing.data_sha256 != data_hash:
        try:
            client.update_values(
                spreadsheet_id,
                a1_range(tab, rows=len(values), columns=len(values[0])),
                values,
            )
        except SlidesError:
            raise
        except Exception as error:
            raise SlidesError(
                f"Penulisan data tab '{tab}' pada spreadsheet '{spreadsheet_id}' gagal: {error}"
            ) from error
    spec = sheets_chart_spec(
        chart,
        sheet_id=sheet_id,
        rows=len(values),
        columns=len(values[0]),
    )
    spec_hash = spec_sha256(spec)
    if existing is None:
        chart_id = _checked_chart_id(client.add_chart(spreadsheet_id, sheet_id, spec))
    else:
        chart_id = existing.chart_id
        if existing.spec_sha256 != spec_hash:
            try:
                client.update_chart(spreadsheet_id, chart_id, spec)
            except SlidesError:
                raise
            except Exception as error:
                raise SlidesError(
                    f"Pembaruan spec chart '{chart_key}' pada spreadsheet "
                    f"'{spreadsheet_id}' gagal: {error}"
                ) from error
    return ChartState(
        tab=tab,
        sheet_id=sheet_id,
        chart_id=chart_id,
        data_sha256=data_hash,
        spec_sha256=spec_hash,
    )


def sheets_chart_spec(
    chart: ChartIR | Mapping[str, object],
    *,
    sheet_id: int,
    rows: int,
    columns: int,
) -> dict[str, object]:
    """Bentuk spec chart Google Sheets dari data chart AutoOffice."""
    data = chart_data(chart)
    if rows <= 1 or columns < 2:
        raise SlidesError("Chart Sheets memerlukan minimal satu data row dan dua kolom.")
    domain_range = _source_range(sheet_id, rows=rows, start_column=0, end_column=1)
    base: dict[str, object] = {}
    if data.kind == "donut":
        base["pieChart"] = {
            "legendPosition": "RIGHT_LEGEND",
            "domain": {"sourceRange": {"sources": [domain_range]}},
            "series": {
                "sourceRange": {
                    "sources": [_source_range(sheet_id, rows=rows, start_column=1, end_column=2)]
                }
            },
            "pieHole": 0.5,
        }
        return base
    if data.kind == "line":
        chart_type = "LINE"
    elif data.orientation == "horizontal":
        chart_type = "BAR"
    else:
        chart_type = "COLUMN"
    series: list[dict[str, object]] = []
    for index in range(len(data.series)):
        series.append(
            {
                "series": {
                    "sourceRange": {
                        "sources": [
                            _source_range(
                                sheet_id,
                                rows=rows,
                                start_column=index + 1,
                                end_column=index + 2,
                            )
                        ]
                    }
                },
                "targetAxis": "LEFT_AXIS",
            }
        )
    basic_chart: dict[str, object] = {
        "chartType": chart_type,
        "legendPosition": "BOTTOM_LEGEND" if len(series) > 1 else "NO_LEGEND",
        "headerCount": 1,
        "domains": [{"domain": {"sourceRange": {"sources": [domain_range]}}}],
        "series": series,
    }
    base["basicChart"] = basic_chart
    return base


def _charts_from_state(
    state: SlidesState | Mapping[str, ChartState] | None,
) -> Mapping[str, ChartState]:
    if state is None:
        return {}
    if isinstance(state, SlidesState):
        return state.charts
    return state


def _checked_sheet_id(value: object, *, tab: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SlidesError(f"Sheets tidak mengembalikan sheetId valid untuk tab '{tab}'.")
    return value


def _checked_chart_id(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise SlidesError("Sheets tidak mengembalikan chartId valid.")
    return value


def _source_range(
    sheet_id: int,
    *,
    rows: int,
    start_column: int,
    end_column: int,
) -> dict[str, object]:
    return {
        "sheetId": sheet_id,
        "startRowIndex": 0,
        "endRowIndex": rows,
        "startColumnIndex": start_column,
        "endColumnIndex": end_column,
    }


def _column_letter(index: int) -> str:
    if index <= 0:
        raise SlidesError("Indeks kolom harus positif.")
    letters = ""
    current = index
    while current:
        current, remainder = divmod(current - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


__all__ = [
    "MAX_TAB_LENGTH",
    "CellValue",
    "ChartData",
    "SheetsClient",
    "a1_range",
    "chart_data",
    "chart_legend",
    "chart_values",
    "data_sha256",
    "ensure_chart",
    "ensure_workbook",
    "sheets_chart_spec",
    "spec_sha256",
    "spreadsheet_title",
    "tab_name_for",
    "write_chart_data",
]
