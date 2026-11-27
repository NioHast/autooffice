"""Tes CLI engine deck v2 target Slides dengan fake Google."""

import json
from pathlib import Path

import pytest

from autooffice.cli.main import main
from autooffice.deck.slides.build_slides import SlidesClients
from autooffice.deck.slides.publish import ChartTarget
from autooffice.deck.slides.state import load_state

DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Slides
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    title: Penjualan
    chart1:
      kind: bar
      title: Penjualan per bulan
      alt: Grafik batang penjualan per bulan
      categories: [Jan, Feb]
      series:
        - name: Penjualan
          values: [10, 20]
"""


class FakeDrive:
    def upload(self, pptx_path: Path, title: str) -> str:
        del pptx_path, title
        return "presentation-1"


class FakeSheets:
    def create_spreadsheet(self, title: str) -> str:
        del title
        return "spreadsheet-1"

    def add_sheet(self, spreadsheet_id: str, title: str) -> int:
        del spreadsheet_id, title
        return 7

    def update_values(
        self,
        spreadsheet_id: str,
        range: str,
        values: tuple[tuple[str | int | float, ...], ...],
    ) -> None:
        del spreadsheet_id, range, values

    def add_chart(
        self,
        spreadsheet_id: str,
        sheet_id: int,
        spec: dict[str, object],
    ) -> int:
        del spreadsheet_id, sheet_id, spec
        return 42

    def update_chart(
        self,
        spreadsheet_id: str,
        chart_id: int,
        spec: dict[str, object],
    ) -> None:
        del spreadsheet_id, chart_id, spec


class FakeSlides:
    def __init__(self) -> None:
        self.snapshot: dict[str, object] = {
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
                }
            ],
        }

    def get_presentation(self, presentation_id: str) -> dict[str, object]:
        assert presentation_id == "presentation-1"
        return self.snapshot

    def replace_chart_placeholder(
        self,
        presentation_id: str,
        placeholder: object,
        target: ChartTarget,
    ) -> None:
        del presentation_id, placeholder, target

    def delete_shape(self, presentation_id: str, shape_id: str) -> None:
        del presentation_id
        assert shape_id == "placeholder-1"


def _state_file(deck_path: Path) -> Path:
    return deck_path.parent / ".autooffice" / "state" / f"{deck_path.stem}.json"


@pytest.fixture()
def deck_path(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(DECK, encoding="utf-8")
    return source


def test_cli_build_slides_prints_presentation_url(
    deck_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    clients = SlidesClients(
        drive=FakeDrive(),
        slides=FakeSlides(),
        sheets=FakeSheets(),
    )
    monkeypatch.setattr(
        "autooffice.cli.deck_build._google_clients",
        lambda: clients,
    )

    code = main(
        [
            "build",
            str(deck_path),
            "--target",
            "slides",
            "--out",
            str(tmp_path / "out"),
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert "https://docs.google.com/presentation/d/presentation-1/edit" in captured.out
    assert _state_file(deck_path).is_file()
    assert load_state(_state_file(deck_path)).presentation_id == "presentation-1"


def test_cli_build_slides_json_separates_url_from_output(
    deck_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    clients = SlidesClients(
        drive=FakeDrive(),
        slides=FakeSlides(),
        sheets=FakeSheets(),
    )
    monkeypatch.setattr(
        "autooffice.cli.deck_build._google_clients",
        lambda: clients,
    )

    code = main(
        [
            "build",
            str(deck_path),
            "--target",
            "slides",
            "--out",
            str(tmp_path / "out"),
            "--json",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["ok"] is True
    assert payload["output"] is None
    assert payload["manifest"] is None
    assert payload["presentation_url"] == (
        "https://docs.google.com/presentation/d/presentation-1/edit"
    )


def test_cli_build_slides_without_credentials_exits_cleanly(
    deck_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTOOFFICE_GOOGLE_TOKEN", str(tmp_path / "missing-token.json"))

    code = main(["build", str(deck_path), "--target", "slides"])

    captured = capsys.readouterr()
    assert code == 1
    assert "[ERROR]" in captured.err
    assert "kredensial" in captured.err
    assert "Traceback" not in captured.err
