"""Tes publish dengan fake Drive, Slides, dan Sheets."""

from pathlib import Path
from typing import Any

import pytest

from autooffice.deck.errors import DECK_SLIDES, DeckError
from autooffice.deck.model.ir import DeckIR
from autooffice.deck.slides.publish import (
    ChartTarget,
    PublishClients,
    Rect,
    publish,
    snapshot_from_api,
)
from autooffice.deck.slides.state import (
    ChartState,
    SlidesState,
    load_state,
    save_state,
)

HASH = "a" * 64
OTHER_HASH = "b" * 64


class FakeDrive:
    def __init__(self) -> None:
        self.uploads: list[tuple[Path, str]] = []

    def upload(self, pptx_path: Path, title: str) -> str:
        self.uploads.append((pptx_path, title))
        return "presentation-1"


class FakeSheets:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []

    def create_spreadsheet(self, title: str) -> str:
        self.calls.append(("create_spreadsheet", title))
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

    def update_chart(
        self,
        spreadsheet_id: str,
        chart_id: int,
        spec: dict[str, object],
    ) -> None:
        self.calls.append(("update_chart", spreadsheet_id, chart_id, spec))


class FakeSlides:
    def __init__(self, snapshot: dict[str, object], *, fail_delete: bool = False) -> None:
        self.snapshot = snapshot
        self.fail_delete = fail_delete
        self.replaced: list[tuple[object, ...]] = []
        self.deleted: list[str] = []

    def get_presentation(self, presentation_id: str) -> dict[str, object]:
        assert presentation_id == "presentation-1"
        return self.snapshot

    def replace_chart_placeholder(
        self,
        presentation_id: str,
        placeholder: object,
        target: ChartTarget,
    ) -> None:
        self.replaced.append(
            (
                presentation_id,
                placeholder,
                target.spreadsheet_id,
                target.chart_id,
                target.rect,
            )
        )
        slides = self.snapshot["slides"]
        assert isinstance(slides, list)
        elements = slides[0]["pageElements"]
        assert isinstance(elements, list)
        elements.append(
            {
                "objectId": "linked-chart-1",
                "sheetsChart": {
                    "spreadsheetId": target.spreadsheet_id,
                    "chartId": target.chart_id,
                },
            }
        )

    def delete_shape(self, presentation_id: str, shape_id: str) -> None:
        self.deleted.append(shape_id)
        if self.fail_delete:
            raise RuntimeError("hapus gagal")
        slides = self.snapshot["slides"]
        assert isinstance(slides, list)
        elements = slides[0]["pageElements"]
        assert isinstance(elements, list)
        slides[0]["pageElements"] = [
            element for element in elements if element.get("objectId") != shape_id
        ]


def _snapshot_with_placeholder() -> dict[str, object]:
    return {
        "presentationId": "presentation-1",
        "slides": [
            {
                "objectId": "slide-1",
                "pageElements": [
                    {
                        "objectId": "placeholder-1",
                        "title": "autooffice-chart:s01.chart1",
                        "description": "Grafik batang penjualan per bulan",
                        "rect": {
                            "left": 100,
                            "top": 200,
                            "width": 3000,
                            "height": 2000,
                        },
                    }
                ],
            },
            {"objectId": "slide-2", "pageElements": []},
        ],
    }


def _state(path: Path | None = None) -> SlidesState:
    return SlidesState(
        deck_sha256=HASH,
        presentation_id="old-presentation",
        spreadsheet_id="spreadsheet-1",
        charts={
            "stale.chart": ChartState(
                tab="stale.chart",
                sheet_id=1,
                chart_id=2,
                data_sha256=OTHER_HASH,
            )
        },
        path=path,
    )


def test_publish_links_chart_and_saves_state(
    deck: DeckIR,
    tmp_path: Path,
) -> None:
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(b"pptx")
    state_file = tmp_path / "state.json"
    state = _state(state_file)
    drive = FakeDrive()
    sheets = FakeSheets()
    slides = FakeSlides(_snapshot_with_placeholder())

    result = publish(
        pptx,
        deck,
        state,
        PublishClients(drive=drive, slides=slides, sheets=sheets),
    )

    assert result is state
    assert drive.uploads == [(pptx, "Grafik Uji")]
    assert state.presentation_id == "presentation-1"
    assert state.spreadsheet_id == "spreadsheet-1"
    assert set(state.charts) == {"s01.chart1"}
    chart = state.charts["s01.chart1"]
    assert chart.chart_id == 42
    assert chart.sheet_id == 7
    assert chart.tab == "s01.chart1"
    assert [call[0] for call in sheets.calls] == [
        "add_sheet",
        "update_values",
        "add_chart",
    ]
    assert len(slides.replaced) == 1
    assert slides.replaced[0][2] == "spreadsheet-1"
    assert slides.replaced[0][3] == 42
    assert slides.replaced[0][4] == Rect(left=100, top=200, width=3000, height=2000)
    assert slides.deleted == ["placeholder-1"]
    elements = slides.snapshot["slides"][0]["pageElements"]
    assert all(element["objectId"] != "placeholder-1" for element in elements)
    assert any("sheetsChart" in element for element in elements)
    saved = load_state(state_file)
    assert saved.to_dict() == state.to_dict()


def test_publish_preflight_failure_keeps_state(
    deck: DeckIR,
    tmp_path: Path,
) -> None:
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(b"pptx")
    state_file = tmp_path / "state.json"
    state = _state(state_file)
    save_state(state, state_file)
    before = state_file.read_bytes()
    drive = FakeDrive()
    sheets = FakeSheets()
    slides = FakeSlides({"presentationId": "presentation-1", "slides": [{"objectId": "slide-1"}]})

    with pytest.raises(DeckError) as caught:
        publish(
            pptx,
            deck,
            state,
            PublishClients(drive=drive, slides=slides, sheets=sheets),
        )

    assert caught.value.code == DECK_SLIDES
    assert "Placeholder chart" in caught.value.message
    assert state == _state(state_file)
    assert state_file.read_bytes() == before
    assert sheets.calls == []
    assert drive.uploads == [(pptx, "Grafik Uji")]


def test_publish_api_failure_does_not_save_state(
    deck: DeckIR,
    tmp_path: Path,
) -> None:
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(b"pptx")
    state_file = tmp_path / "state.json"
    state = _state(state_file)
    before = state.to_dict()
    sheets = FakeSheets()
    slides = FakeSlides(_snapshot_with_placeholder(), fail_delete=True)

    with pytest.raises(DeckError) as caught:
        publish(
            pptx,
            deck,
            state,
            PublishClients(drive=FakeDrive(), slides=slides, sheets=sheets),
        )

    assert caught.value.code == DECK_SLIDES
    assert "Hapus placeholder" in caught.value.message
    assert state.to_dict() == before
    assert not state_file.exists()


def test_snapshot_from_api_uses_size_and_transform() -> None:
    snapshot = snapshot_from_api(
        {
            "presentationId": "presentation-1",
            "slides": [
                {
                    "objectId": "slide-1",
                    "pageElements": [
                        {
                            "objectId": "placeholder-1",
                            "title": "autooffice-chart:s01.chart1",
                            "size": {
                                "width": {"magnitude": 300, "unit": "EMU"},
                                "height": {"magnitude": 200, "unit": "EMU"},
                            },
                            "transform": {
                                "scaleX": 2,
                                "scaleY": 1,
                                "translateX": 10,
                                "translateY": 20,
                                "unit": "EMU",
                            },
                        }
                    ],
                }
            ],
        }
    )

    placeholder = snapshot.placeholders()[0]
    assert placeholder.rect == Rect(left=10, top=20, width=600, height=200)
