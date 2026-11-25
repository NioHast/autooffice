"""Tes variant PPTX Slides: placeholder chart dan determinisme."""

import zipfile
from pathlib import Path

from pptx import Presentation

from autooffice.deck_next.model.ir import DeckIR
from autooffice.deck_next.slides.variant import CHART_PLACEHOLDER_PREFIX, build_slides_variant


def _shape_snapshot(
    path: Path,
    *,
    skip_chart: bool = False,
    skip_placeholder: bool = False,
) -> list[tuple[object, ...]]:
    presentation = Presentation(str(path))
    result: list[tuple[object, ...]] = []
    for slide_index, slide in enumerate(presentation.slides):
        for shape in slide.shapes:
            if skip_chart and getattr(shape, "has_chart", False):
                continue
            if skip_placeholder and shape.name.startswith(CHART_PLACEHOLDER_PREFIX):
                continue
            text = shape.text_frame.text if getattr(shape, "has_text_frame", False) else ""
            result.append(
                (
                    slide_index,
                    shape.name,
                    shape.left,
                    shape.top,
                    shape.width,
                    shape.height,
                    text,
                )
            )
    return result


def test_variant_replaces_chart_with_rectangle(
    native_pptx: Path,
    deck: DeckIR,
    tmp_path: Path,
) -> None:
    source = Presentation(str(native_pptx))
    chart = next(
        shape
        for shape in source.slides[0].shapes
        if getattr(shape, "has_chart", False)
    )
    before_other = _shape_snapshot(native_pptx, skip_chart=True)

    output = build_slides_variant(native_pptx, tmp_path / "variant.pptx", deck)

    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
    assert not [name for name in names if name.startswith("ppt/charts/")]
    assert not [name for name in names if name.startswith("ppt/embeddings/")]

    presentation = Presentation(str(output))
    placeholders = [
        shape
        for shape in presentation.slides[0].shapes
        if shape.name == f"{CHART_PLACEHOLDER_PREFIX}s01.chart1"
    ]
    assert len(placeholders) == 1
    rectangle = placeholders[0]
    assert abs(rectangle.left - chart.left) <= 1
    assert abs(rectangle.top - chart.top) <= 1
    assert abs(rectangle.width - chart.width) <= 1
    assert abs(rectangle.height - chart.height) <= 1
    assert rectangle._element.xpath(".//p:cNvPr")[0].get("descr") == (
        "Grafik batang penjualan per bulan"
    )
    assert _shape_snapshot(output, skip_placeholder=True) == before_other


def test_variant_is_deterministic(
    native_pptx: Path,
    deck: DeckIR,
    tmp_path: Path,
) -> None:
    first = build_slides_variant(native_pptx, tmp_path / "first.pptx", deck)
    second = build_slides_variant(native_pptx, tmp_path / "second.pptx", deck)

    assert first.read_bytes() == second.read_bytes()


def test_variant_accepts_deck_as_second_argument(
    native_pptx: Path,
    deck: DeckIR,
) -> None:
    output = build_slides_variant(native_pptx, deck)

    try:
        assert output.name == f"{native_pptx.stem}.slides-upload.pptx"
        assert output.exists()
    finally:
        output.unlink(missing_ok=True)
