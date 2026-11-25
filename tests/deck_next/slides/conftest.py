"""Fixture bersama tes adapter Slides."""

from pathlib import Path

import pytest

from autooffice.deck_next.config.loader import load_deck
from autooffice.deck_next.model.ir import DeckIR
from autooffice.deck_next.render.build import build_deck

CHART_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Grafik Uji
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    title: Penjualan
    lead: Tren penjualan
    chart1:
      kind: bar
      title: Penjualan per bulan
      alt: Grafik batang penjualan per bulan
      categories: [Jan, Feb, Mar, Apr]
      series:
        - name: Penjualan
          values: [10, 20, 30, 40]
      orientation: vertical
      unit: kunjungan
  - id: s02
    layout: content
    title: Ringkasan
    lead: Teks lain
    points: [Satu, Dua]
"""


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Deck YAML dengan satu chart native dan satu slide teks."""
    directory = tmp_path_factory.mktemp("slides-source")
    path = directory / "deck.yaml"
    path.write_text(CHART_DECK, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def native_pptx(source: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """PPTX native hasil build_deck."""
    directory = tmp_path_factory.mktemp("slides-native")
    return build_deck(source, directory / "deck.pptx").output


@pytest.fixture(scope="module")
def deck(source: Path) -> DeckIR:
    """DeckIR untuk source."""
    return load_deck(source)
