"""Tes variant Slides untuk math PNG dan chart placeholder."""

import zipfile
from pathlib import Path

import pytest
from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

import autooffice.deck_next.render.build as build_module
from autooffice.deck_next.config.loader import load_deck
from autooffice.deck_next.render.build import build_deck
from autooffice.deck_next.slides.variant import (
    CHART_PLACEHOLDER_PREFIX,
    build_slides_variant_result,
)

A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

MATH_CHART_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Grafik Uji
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: chart
    title: "Penjualan $x^2$"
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
    lead: "Nilai $x^2 + y^2$ benar"
    points: [Satu, Dua]
"""


class _FakeMathConverter:
    """Konverter OMML minimal agar test tidak memanggil Pandoc."""

    def convert(self, latex: str, kind: str, *, path: str) -> etree._Element:
        """Kembalikan elemen a14:m inline untuk satu ekspresi."""
        del kind, path
        return etree.fromstring(
            f'<a14:m xmlns:a14="{A14_NS}" xmlns:m="{M_NS}">'
            f"<m:oMath><m:r><m:t>{latex}</m:t></m:r></m:oMath></a14:m>"
        )


@pytest.fixture()
def math_chart_deck(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[Path, Path]:
    """Deck sumber dan PPTX native dengan chart serta math."""
    source = tmp_path / "deck.yaml"
    source.write_text(MATH_CHART_DECK, encoding="utf-8")
    monkeypatch.setattr(
        build_module,
        "_create_math_converter",
        lambda cache_dir: _FakeMathConverter(),
    )
    native = build_deck(source, tmp_path / "native" / "deck.pptx")
    return source, native.output


def _shape_by_name(slide: object, name: str) -> object:
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _descr(shape: object) -> str:
    properties = shape._element.xpath(".//p:cNvPr")  # type: ignore[attr-defined]
    value = properties[0].get("descr") if properties else None
    return value if isinstance(value, str) else ""


def test_variant_replaces_math_shape_with_picture_and_keeps_other_shapes(
    math_chart_deck: tuple[Path, Path],
    tmp_path: Path,
) -> None:
    source, native = math_chart_deck
    deck = load_deck(source)
    native_presentation = Presentation(str(native))
    native_title = _shape_by_name(native_presentation.slides[0], "title")
    native_lead = _shape_by_name(native_presentation.slides[1], "lead")

    result = build_slides_variant_result(native, tmp_path / "variant.pptx", deck)

    with zipfile.ZipFile(result.path) as archive:
        names = archive.namelist()
    assert not [name for name in names if name.startswith("ppt/charts/")]
    assert not [name for name in names if name.startswith("ppt/embeddings/")]

    presentation = Presentation(str(result.path))
    title = _shape_by_name(presentation.slides[0], "title")
    lead = _shape_by_name(presentation.slides[1], "lead")
    for picture, before, expected in (
        (title, native_title, "Penjualan x^2"),
        (lead, native_lead, "Nilai x^2 + y^2 benar"),
    ):
        assert picture.shape_type == MSO_SHAPE_TYPE.PICTURE
        assert _descr(picture) == expected
        assert "$" not in _descr(picture)
        assert picture.width <= before.width
        assert picture.height <= before.height
        assert picture.width == before.width or picture.height == before.height
        assert abs((picture.left - before.left) - (before.width - picture.width) / 2) <= 1
        assert abs((picture.top - before.top) - (before.height - picture.height) / 2) <= 1

    placeholder = _shape_by_name(
        presentation.slides[0],
        f"{CHART_PLACEHOLDER_PREFIX}s01.chart1",
    )
    assert placeholder.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE
    assert _descr(placeholder) == "Grafik batang penjualan per bulan"

    other = Presentation(str(native)).slides[1]
    variant_other = presentation.slides[1]
    for name in ("title", "points"):
        assert _shape_by_name(variant_other, name).text_frame.text == (
            _shape_by_name(other, name).text_frame.text
        )
        assert _shape_by_name(variant_other, name).left == _shape_by_name(other, name).left
        assert _shape_by_name(variant_other, name).top == _shape_by_name(other, name).top


def test_variant_with_math_is_byte_identical(
    math_chart_deck: tuple[Path, Path],
    tmp_path: Path,
) -> None:
    source, native = math_chart_deck
    deck = load_deck(source)

    first = build_slides_variant_result(native, tmp_path / "first.pptx", deck)
    second = build_slides_variant_result(native, tmp_path / "second.pptx", deck)

    assert first.path.read_bytes() == second.path.read_bytes()
