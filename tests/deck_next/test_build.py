"""Tes build pipeline deck v2: teks, tabel native, dan diagram."""

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from autooffice.deck_next.config.loader import load_deck
from autooffice.deck_next.errors import DECK_OUTPUT, DECK_UNSUPPORTED, DeckError
from autooffice.deck_next.render.build import build_deck
from autooffice.deck_next.verify.output import verify_output

DECK_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Laporan Uji
  author: Penulis Uji
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Judul Uji
    author: Penulis Uji
  - id: s02
    layout: content
    title: Isi
    lead: Ringkasan
    points:
      - Satu
      - Dua
      - Tiga
    note: Sumber internal
  - id: s03
    layout: table
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
        - [B, "2"]
  - id: s04
    layout: diagram
    title: Diagram
    diagram1:
      source: diagram.puml
      alt: Diagram alur proses
"""

CHART_YAML = """\
schema: autooffice.deck/v2
meta:
  title: Grafik
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    title: Grafik
    chart1:
      kind: bar
      title: Tren
      alt: Grafik tren
      categories: [Jan, Feb]
      series:
        - name: A
          values: [1, 2]
"""

KPI_YAML = """\
schema: autooffice.deck/v2
meta:
  title: KPI
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: kpi
    title: KPI
    kpi1:
      value: "92%"
      label: Kepuasan
      status: success
    kpi2:
      value: "12"
      label: Mitra
"""


@pytest.fixture()
def deck_root(tmp_path: Path) -> Path:
    """Fixture deck kecil dengan diagram PNG pratinjau."""
    root = tmp_path / "deck"
    root.mkdir()
    (root / "diagram.puml").write_text("@startuml\nA -> B\n@enduml\n", encoding="utf-8")
    Image.new("RGB", (64, 32), (255, 255, 255)).save(root / "diagram.png")
    (root / "deck.yaml").write_text(DECK_YAML, encoding="utf-8")
    return root


def _shape(slide: object, name: str) -> object:
    """Cari shape berdasarkan nama."""
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _shape_text(slide: object, name: str) -> str:
    """Teks satu shape berdasarkan nama."""
    return _shape(slide, name).text_frame.text  # type: ignore[attr-defined]


def _manifest(path: Path) -> dict[str, object]:
    """Baca manifest JSON."""
    return json.loads(path.read_text(encoding="utf-8"))


def test_build_produces_verified_pptx(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(deck_root / "deck.yaml", output)

    assert result.output == output
    assert result.slide_count == 4
    assert result.warnings == ()
    assert result.manifest == output.parent / "build.json"
    assert result.output_sha256 == hashlib.sha256(output.read_bytes()).hexdigest()
    verify_output(output, load_deck(deck_root / "deck.yaml"))

    presentation = Presentation(str(output))
    assert len(presentation.slides) == 4
    assert _shape_text(presentation.slides[0], "title") == "Judul Uji"
    assert _shape_text(presentation.slides[1], "title") == "Isi"
    assert _shape_text(presentation.slides[1], "points") == "Satu\nDua\nTiga"
    table_shape = next(shape for shape in presentation.slides[2].shapes if shape.has_table)
    assert table_shape.table.cell(0, 0).text == "A"
    assert table_shape.table.cell(1, 1).text == "2"
    pictures = [
        shape
        for shape in presentation.slides[3].shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]
    assert len(pictures) == 1
    assert pictures[0]._element.nvPicPr.cNvPr.get("descr") == "Diagram alur proses"
    assert all(
        not shape.name.startswith("ph_") for slide in presentation.slides for shape in slide.shapes
    )


def test_absent_optional_slots_are_removed(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"

    build_deck(deck_root / "deck.yaml", output)

    presentation = Presentation(str(output))
    cover = presentation.slides[0]
    names = {shape.name for shape in cover.shapes}
    assert "kicker" not in names
    assert "subtitle" not in names
    assert "role" not in names
    assert "summary_value" not in names
    assert "summary_label" not in names
    texts = {shape.text_frame.text for shape in cover.shapes if shape.has_text_frame}
    assert "Subjudul yang menjelaskan isi deck" not in texts
    assert "LAPORAN KINERJA 2026" not in texts


def test_build_is_byte_identical(deck_root: Path, tmp_path: Path) -> None:
    first = build_deck(deck_root / "deck.yaml", tmp_path / "first" / "deck.pptx")
    second = build_deck(deck_root / "deck.yaml", tmp_path / "second" / "deck.pptx")

    assert first.output.read_bytes() == second.output.read_bytes()
    first_manifest = _manifest(first.manifest)
    second_manifest = _manifest(second.manifest)
    first_manifest.pop("duration_ms")
    second_manifest.pop("duration_ms")
    assert first_manifest == second_manifest
    assert first_manifest["output_sha256"] == first.output_sha256


def test_failed_build_keeps_existing_output(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    output.parent.mkdir()
    output.write_bytes(b"output lama")

    with pytest.raises(DeckError, match="DECK-TEMPLATE"):
        build_deck(deck_root / "deck.yaml", output, theme="tidak-ada")

    assert output.read_bytes() == b"output lama"


def test_build_fills_metric_value_and_label(tmp_path: Path) -> None:
    source = tmp_path / "kpi.yaml"
    source.write_text(KPI_YAML, encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    assert len(presentation.slides) == 1
    assert _shape_text(presentation.slides[0], "kpi1_value") == "92%"
    assert _shape_text(presentation.slides[0], "kpi1_label") == "Kepuasan"
    assert _shape_text(presentation.slides[0], "kpi2_value") == "12"


def test_keep_preserves_intermediate_artifacts(deck_root: Path, tmp_path: Path) -> None:
    result = build_deck(deck_root / "deck.yaml", tmp_path / "out" / "deck.pptx", keep=True)

    assert result.work_dir is not None
    assert result.work_dir.is_dir()
    assert list(result.work_dir.glob("*.draft.pptx"))


def test_chart_is_rejected_until_renderer_exists(tmp_path: Path) -> None:
    source = tmp_path / "chart.yaml"
    source.write_text(CHART_YAML, encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        build_deck(source, tmp_path / "out" / "deck.pptx")

    assert caught.value.code == DECK_UNSUPPORTED
    assert not (tmp_path / "out" / "deck.pptx").exists()


def test_verify_output_rejects_leftover_template_sample(deck_root: Path, tmp_path: Path) -> None:
    output = tmp_path / "out" / "deck.pptx"
    build_deck(deck_root / "deck.yaml", output)
    deck = load_deck(deck_root / "deck.yaml")
    presentation = Presentation(str(output))
    shape = presentation.slides[0].shapes.add_textbox(0, 0, 100, 100)
    shape.name = "ph_asing"
    shape.text_frame.text = "Subjudul yang menjelaskan isi deck"
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "ph_asing" in caught.value.message
    assert "Subjudul yang menjelaskan isi deck" in caught.value.message
