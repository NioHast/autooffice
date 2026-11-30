"""Tes orkestrasi build_slides dengan fake Drive, Slides, dan Sheets."""

from pathlib import Path
from typing import Any

import pytest
from lxml import etree

import autooffice.deck.render.build as build_module
from autooffice.deck.errors import DECK_FLAT, DeckError
from autooffice.deck.slides.build_slides import (
    SlidesClients,
    SlidesOptions,
    build_slides,
)
from autooffice.deck.slides.errors import SlidesError
from autooffice.deck.slides.publish import ChartTarget
from autooffice.deck.slides.state import (
    load_state,
    new_state,
    save_state,
)

A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

FLAT_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Monoton
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: prose
    kicker: PROSA
    title: Satu
    body: Paragraf satu.
  - id: s02
    layout: prose
    kicker: PROSA
    title: Dua
    body: Paragraf dua.
  - id: s03
    layout: prose
    kicker: PROSA
    title: Tiga
    body: Paragraf tiga.
  - id: s04
    layout: prose
    kicker: PROSA
    title: Empat
    body: Paragraf empat.
"""

MATH_CHART_DECK = r"""schema: autooffice.deck/v2
meta:
  title: Grafik Uji
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    kicker: KONTEKS
    title: Penjualan
    chart1:
      kind: bar
      alt: Grafik batang penjualan per bulan
      categories: [Jan, Feb, Mar, Apr]
      series:
        - name: Penjualan
          values: [10, 20, 30, 40]
      orientation: vertical
      unit: kunjungan
  - id: s02
    layout: content
    kicker: KONTEKS
    title: Ringkasan
    points: ["Satu", "Nilai $\\unknowncommand{x}$"]
"""


class _FakeMathConverter:
    """Konverter OMML minimal agar build tidak memanggil Pandoc."""

    def convert(self, latex: str, kind: str, *, path: str) -> etree._Element:
        """Kembalikan elemen a14:m inline untuk satu ekspresi."""
        del kind, path
        return etree.fromstring(
            f'<a14:m xmlns:a14="{A14_NS}" xmlns:m="{M_NS}">'
            f"<m:oMath><m:r><m:t>{latex}</m:t></m:r></m:oMath></a14:m>"
        )


class FakeDrive:
    """Drive palsu yang mencatat upload dan mengembalikan ID tetap."""

    def __init__(self) -> None:
        self.uploads: list[tuple[Path, str]] = []

    def upload(self, pptx_path: Path, title: str) -> str:
        self.uploads.append((pptx_path, title))
        return "presentation-1"


class FakeSheets:
    """Sheets palsu dengan ID deterministik."""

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
    """Slides palsu yang memuat placeholder chart opsional."""

    def __init__(self, *, with_placeholder: bool) -> None:
        elements: list[dict[str, object]] = []
        if with_placeholder:
            elements.append(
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
            )
        self.snapshot: dict[str, object] = {
            "presentationId": "presentation-1",
            "slides": [
                {"objectId": "slide-1", "pageElements": elements},
                {"objectId": "slide-2", "pageElements": []},
            ],
        }
        self.replaced: list[tuple[Any, ...]] = []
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

    def delete_shape(self, presentation_id: str, shape_id: str) -> None:
        del presentation_id
        self.deleted.append(shape_id)


def _clients(*, with_placeholder: bool = True) -> SlidesClients:
    return SlidesClients(
        drive=FakeDrive(),
        slides=FakeSlides(with_placeholder=with_placeholder),
        sheets=FakeSheets(),
    )


@pytest.fixture()
def math_chart_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Deck math + chart dengan konverter OMML palsu."""
    monkeypatch.setattr(
        build_module,
        "_create_math_converter",
        lambda cache_dir: _FakeMathConverter(),
    )
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir()
    source.write_text(MATH_CHART_DECK, encoding="utf-8")
    return source


def test_build_slides_without_clients_raises_clear_error(tmp_path: Path) -> None:
    with pytest.raises(SlidesError, match="clients wajib diisi"):
        build_slides(tmp_path / "deck.yaml", tmp_path / "out")

    assert not (tmp_path / "out").exists()


def test_build_slides_rejects_flat_deck_before_workspace(tmp_path: Path) -> None:
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir()
    source.write_text(FLAT_DECK, encoding="utf-8")
    output_dir = tmp_path / "out"

    with pytest.raises(DeckError) as caught:
        build_slides(
            source,
            output_dir,
            SlidesOptions(clients=_clients(), state_path=tmp_path / "state.json"),
        )

    assert caught.value.code == DECK_FLAT
    assert caught.value.path == "slides[0,1,2,3]"
    assert not output_dir.exists()
    assert not (tmp_path / "state.json").exists()


def test_build_slides_publishes_and_saves_state_with_warnings(
    math_chart_source: Path,
    tmp_path: Path,
) -> None:
    state_file = tmp_path / "state.json"
    output_dir = tmp_path / "out"
    drive = FakeDrive()
    clients = SlidesClients(
        drive=drive,
        slides=FakeSlides(with_placeholder=True),
        sheets=FakeSheets(),
    )

    result = build_slides(
        math_chart_source,
        output_dir,
        SlidesOptions(clients=clients, state_path=state_file),
    )

    assert drive.uploads[0][1] == "Grafik Uji"
    assert result.presentation_id == "presentation-1"
    assert result.presentation_url == ("https://docs.google.com/presentation/d/presentation-1/edit")
    assert result.url == result.presentation_url
    assert result.state_path == state_file
    assert result.duration_ms >= 0
    assert result.duration == result.duration_ms
    assert any("unknowncommand" in warning for warning in result.warnings)
    assert any("math slide 's02' shape 'points'" in warning for warning in result.warnings)
    assert not [path for path in output_dir.glob(".*-slides-*") if path.is_dir()]

    saved = load_state(state_file)
    assert saved.presentation_id == "presentation-1"
    assert saved.spreadsheet_id == "spreadsheet-1"
    assert set(saved.charts) == {"s01.chart1"}
    assert saved.deck_sha256 == new_state(math_chart_source).deck_sha256


def test_build_slides_keep_retains_workspace(
    math_chart_source: Path,
    tmp_path: Path,
) -> None:
    result = build_slides(
        math_chart_source,
        tmp_path / "out",
        SlidesOptions(
            clients=_clients(),
            state_path=tmp_path / "state.json",
            keep=True,
        ),
    )

    assert result.work_dir is not None
    assert result.work_dir.is_dir()
    assert result.pptx_path is not None
    assert result.pptx_path.is_file()
    assert result.pptx_path.is_relative_to(result.work_dir)


def test_build_slides_publish_failure_keeps_state_and_cleans_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir()
    source.write_text(
        MATH_CHART_DECK.replace(r"$\\unknowncommand{x}$", "biasa"),
        encoding="utf-8",
    )
    state_file = tmp_path / "state.json"
    save_state(new_state(source), state_file)
    before = state_file.read_bytes()
    output_dir = tmp_path / "out"

    with pytest.raises(SlidesError, match="Placeholder chart"):
        build_slides(
            source,
            output_dir,
            SlidesOptions(
                clients=_clients(with_placeholder=False),
                state_path=state_file,
            ),
        )

    assert state_file.read_bytes() == before
    assert not [path for path in output_dir.glob(".*-slides-*") if path.is_dir()]
