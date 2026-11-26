"""Tes edge helper variant Slides."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from pptx import Presentation

from autooffice.deck.errors import DeckError
from autooffice.deck.model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR
from autooffice.deck.slides import variant


def _chart_block(slot: str = "chart1", *, alt: str = "Alt") -> BlockIR:
    chart = ChartIR(
        kind="bar",
        title="Chart",
        alt=alt,
        categories=("A",),
        series=(SeriesIR(name="S", values=(1.0,)),),
    )
    return BlockIR(slot=slot, kind="chart", payload={}, chart=chart)


def _deck(slide_count: int = 1) -> DeckIR:
    slides = tuple(
        SlideIR(
            slide_id=f"s{index + 1:02d}",
            layout="chart",
            order=index,
            blocks=(_chart_block(),),
        )
        for index in range(slide_count)
    )
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck", "author": "Tim"},
        theme_name="indigo",
        slides=slides,
    )


def test_slide_ids_without_deck_and_mismatch() -> None:
    assert variant._slide_ids(None, 2) == ("s01", "s02")
    with pytest.raises(DeckError, match="PPTX memuat 2 slide"):
        variant._slide_ids(_deck(1), 2)


def test_chart_blocks_without_deck() -> None:
    assert variant._chart_blocks(None, 0) == ()


def test_chart_block_falls_back_to_only_or_ordinal_block() -> None:
    block = _chart_block()
    assert variant._chart_block((block,), "other", 0) is block
    assert variant._chart_block((block, _chart_block("chart2")), "missing", 1).slot == "chart2"
    assert variant._chart_block((block, _chart_block("chart2")), "missing", 9) is None


def test_slot_for_strips_prefix_and_falls_back() -> None:
    blocks = (_chart_block("chart1"), _chart_block("chart2"))

    assert variant._slot_for("ph_chart2", blocks, 0) == "chart2"
    assert variant._slot_for("unknown", blocks, 1) == "chart2"
    assert variant._slot_for("unknown", (_chart_block("only"),), 0) == "only"
    assert variant._slot_for("chart9", blocks, 0) == "chart9"
    assert variant._slot_for("image", blocks, 1) == "chart2"


def test_descr_handles_missing_element_xpath_and_missing_property() -> None:
    class Element:
        def xpath(self, _query: str) -> list[dict[str, str]]:
            return [{"descr": "Alt"}]

    class BadElement:
        def xpath(self, _query: str) -> list[dict[str, str]]:
            raise ValueError("rusak")

    assert variant._descr(SimpleNamespace()) == ""
    assert variant._descr(SimpleNamespace(_element=BadElement())) == ""
    assert variant._descr(SimpleNamespace(_element=SimpleNamespace(xpath=lambda _q: []))) == ""
    assert variant._descr(SimpleNamespace(_element=Element())) == "Alt"


def test_geometry_rejects_missing_and_non_positive_dimensions() -> None:
    with pytest.raises(DeckError, match="geometry lengkap"):
        variant._geometry(SimpleNamespace(left=1, top=2, width=3), name="shape")
    with pytest.raises(DeckError, match="tidak valid"):
        variant._geometry(
            SimpleNamespace(left=1, top=2, width=0, height=3),
            name="shape",
        )
    assert variant._geometry(
        SimpleNamespace(left=1, top=2, width=3, height=4),
        name="shape",
    ) == (1, 2, 3, 4)


def test_alt_for_uses_chart_alt_or_descr() -> None:
    assert variant._alt_for(_chart_block(alt="Chart alt"), "descr") == "Chart alt"
    assert variant._alt_for(None, "descr") == "descr"
    assert variant._alt_for(_chart_block(alt=" "), "descr") == "descr"


def test_slide_label_uses_deck_or_ids() -> None:
    assert variant._slide_label(_deck(), 0, ("x",)) == "s01"
    assert variant._slide_label(None, 1, ("x", "y")) == "y"


def test_theme_ink_uses_default_theme_without_deck() -> None:
    assert variant._theme_ink(None).startswith("#")


def test_math_plan_without_deck_and_out_of_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert variant._math_plan(None, 1) == {}

    shape = SimpleNamespace(slide_index=2, shape_name="ph_math")
    monkeypatch.setattr(variant, "math_shapes", lambda _deck: (shape,))
    with pytest.raises(DeckError, match="PPTX hanya memuat 1 slide"):
        variant._math_plan(_deck(), 1)


def test_math_plan_groups_shapes(monkeypatch: pytest.MonkeyPatch) -> None:
    first = SimpleNamespace(slide_index=0, shape_name="a")
    second = SimpleNamespace(slide_index=0, shape_name="b")
    monkeypatch.setattr(variant, "math_shapes", lambda _deck: (first, second))

    assert variant._math_plan(_deck(), 1) == {0: (first, second)}


def test_find_shape_requires_exact_single_match() -> None:
    slide = SimpleNamespace(
        shapes=(
            SimpleNamespace(name="other"),
            SimpleNamespace(name="ph_math"),
        )
    )

    assert variant._find_shape(slide, "ph_math", slide_id="s01").name == "ph_math"  # type: ignore[arg-type]
    with pytest.raises(DeckError, match="0 kali"):
        variant._find_shape(slide, "missing", slide_id="s01")  # type: ignore[arg-type]


def test_contain_rect_rejects_invalid_image_and_scales_both_axes() -> None:
    with pytest.raises(DeckError, match="ukuran tidak valid"):
        variant._contain_rect((0, 0, 10, 10), 0, 1)

    wide = variant._contain_rect((0, 0, 100, 100), 200, 100)
    tall = variant._contain_rect((0, 0, 100, 100), 100, 200)

    assert wide == (0.0, 25.0, 100.0, 50.0)
    assert tall == (25.0, 0.0, 50.0, 100.0)


def test_variant_package_wraps_normalize_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakePresentation:
        def save(self, path: str) -> None:
            Path(path).write_bytes(b"pptx")

    def fail(*_args: object, **_kwargs: object) -> bytes:
        raise OSError("disk penuh")

    monkeypatch.setattr(variant, "normalize_package", fail)

    with pytest.raises(DeckError, match="tidak dapat ditulis"):
        variant._variant_package(
            FakePresentation(),  # type: ignore[arg-type]
            tmp_path / "out.pptx",
            title="T",
            author="A",
        )


def test_build_variant_rejects_missing_pptx_and_double_deck(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak dapat dibaca"):
        variant.build_slides_variant_result(tmp_path / "missing.pptx")
    with pytest.raises(DeckError, match="dua kali"):
        variant.build_slides_variant_result(
            tmp_path / "missing.pptx",
            _deck(),
            _deck(),
        )


def test_build_variant_uses_core_properties_fallback(
    native_pptx: Path,
    tmp_path: Path,
) -> None:
    result = variant.build_slides_variant_result(
        native_pptx,
        tmp_path / "out.pptx",
        title="",
        author="",
    )

    presentation = Presentation(str(result.path))
    assert presentation.core_properties.title
    assert presentation.core_properties.author
