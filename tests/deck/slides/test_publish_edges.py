"""Tes edge publisher Slides: validasi snapshot, state, dan client bundle."""

from pathlib import Path

import pytest

from autooffice.deck.errors import DECK_SLIDES, DeckError
from autooffice.deck.model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR
from autooffice.deck.slides.publish import (
    ChartRequirement,
    Placeholder,
    PresentationSnapshot,
    PublishClients,
    Rect,
    SlideSnapshot,
    _block_kind,
    _coerce_deck,
    _coerce_state,
    _resolve_clients,
    chart_requirements,
    preflight,
    snapshot_from_api,
)
from autooffice.deck.slides.state import SlidesState


def _chart() -> ChartIR:
    return ChartIR(
        kind="bar",
        title="Chart",
        alt="Alt chart",
        categories=("A", "B"),
        series=(SeriesIR(name="S", values=(1.0, 2.0)),),
    )


def _deck(*blocks: BlockIR) -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck"},
        theme_name="indigo",
        slides=(SlideIR(slide_id="s01", layout="chart", order=0, blocks=blocks),),
    )


def _requirement() -> ChartRequirement:
    return ChartRequirement(
        chart_key="s01.chart1",
        slide_id="s01",
        slot="chart1",
        slide_index=0,
        chart=_chart(),
    )


def _placeholder(**overrides: object) -> Placeholder:
    values: dict[str, object] = {
        "shape_id": "shape-1",
        "name": "autooffice-chart:s01.chart1",
        "rect": Rect(left=1, top=2, width=300, height=200),
        "page_index": 0,
    }
    values.update(overrides)
    return Placeholder(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"left": "x", "top": 0, "width": 1, "height": 1},
        {"left": True, "top": 0, "width": 1, "height": 1},
        {"left": -1, "top": 0, "width": 1, "height": 1},
        {"left": 0, "top": -1, "width": 1, "height": 1},
        {"left": 0, "top": 0, "width": 0, "height": 1},
        {"left": 0, "top": 0, "width": 1, "height": 0},
    ],
)
def test_rect_rejects_invalid_geometry(kwargs: dict[str, object]) -> None:
    with pytest.raises(DeckError, match=DECK_SLIDES):
        Rect(**kwargs)  # type: ignore[arg-type]


def test_placeholder_rejects_empty_shape_and_wrong_prefix() -> None:
    with pytest.raises(DeckError, match="shape ID"):
        _placeholder(shape_id=" ")
    with pytest.raises(DeckError, match="bukan placeholder"):
        _placeholder(name="rectangle")


def test_preflight_reports_missing_duplicate_and_wrong_page() -> None:
    requirement = _requirement()
    with pytest.raises(DeckError, match="tidak ditemukan"):
        preflight(PresentationSnapshot(presentation_id="p"), (requirement,))

    duplicate = PresentationSnapshot(
        presentation_id="p",
        slides=(
            SlideSnapshot(
                object_id="s1",
                index=0,
                placeholders=(_placeholder(), _placeholder(shape_id="shape-2")),
            ),
        ),
    )
    with pytest.raises(DeckError, match="2 kali"):
        preflight(duplicate, (requirement,))

    wrong_page = PresentationSnapshot(
        presentation_id="p",
        slides=(
            SlideSnapshot(object_id="s1", index=0, placeholders=(_placeholder(page_index=1),)),
        ),
    )
    with pytest.raises(DeckError, match="slide index"):
        preflight(wrong_page, (requirement,))


def test_preflight_accepts_missing_page_index_and_returns_placeholder() -> None:
    snapshot = PresentationSnapshot(
        presentation_id="p",
        slides=(
            SlideSnapshot(object_id="s1", index=0, placeholders=(_placeholder(page_index=None),)),
        ),
    )

    placements = preflight(snapshot, (_requirement(),))

    assert placements["s01.chart1"].shape_id == "shape-1"


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        {"slides": []},
        {"presentationId": "p", "slides": "x"},
        {"presentationId": "p", "slides": [1]},
        {"presentationId": "p", "slides": [{"objectId": ""}]},
        {"presentationId": "p", "slides": [{"objectId": "s1", "placeholders": 1}]},
        {"presentationId": "p", "slides": [{"objectId": "s1", "placeholders": [1]}]},
        {"presentationId": "p", "slides": [{"objectId": "s1", "placeholders": [{"name": "x"}]}]},
    ],
)
def test_snapshot_from_api_rejects_malformed_payloads(raw: object) -> None:
    with pytest.raises(DeckError, match=DECK_SLIDES):
        snapshot_from_api(raw)


def test_snapshot_from_api_accepts_rect_mapping_and_list() -> None:
    payload = {
        "presentationId": "p",
        "slides": [
            {
                "objectId": "s1",
                "pageElements": [
                    {
                        "objectId": "shape-1",
                        "name": "autooffice-chart:s01.chart1",
                        "rect": {"x": 1, "y": 2, "width": 300, "height": 200},
                    },
                    {
                        "objectId": "shape-2",
                        "title": "autooffice-chart:s01.chart2",
                        "rect": [3, 4, 300, 200],
                    },
                ],
            }
        ],
    }

    snapshot = snapshot_from_api(payload)

    assert snapshot.slides[0].placeholders[0].rect == Rect(left=1, top=2, width=300, height=200)
    assert snapshot.slides[0].placeholders[1].rect.top == 4


def test_snapshot_from_api_accepts_size_transform_with_units() -> None:
    payload = {
        "presentationId": "p",
        "slides": [
            {
                "object_id": "s1",
                "elements": [
                    {
                        "id": "shape-1",
                        "description": "autooffice-chart:s01.chart1",
                        "size": {
                            "width": {"magnitude": 100, "unit": "PT"},
                            "height": {"magnitude": 50, "unit": "PT"},
                        },
                        "transform": {
                            "scaleX": 2,
                            "scaleY": 1,
                            "translateX": 10,
                            "translateY": 20,
                            "unit": "PT",
                        },
                    }
                ],
            }
        ],
    }

    placeholder = snapshot_from_api(payload).slides[0].placeholders[0]

    assert placeholder.rect.width == 200 * 12700
    assert placeholder.rect.height == 50 * 12700
    assert placeholder.rect.left == 10 * 12700


@pytest.mark.parametrize(
    "placeholder",
    [
        {"name": "autooffice-chart:s01.chart1", "shape_id": "s", "size": {}},
        {"name": "autooffice-chart:s01.chart1", "shape_id": "s", "size": {"width": True}},
        {
            "name": "autooffice-chart:s01.chart1",
            "shape_id": "s",
            "size": {
                "width": {"magnitude": 1, "unit": "MM"},
                "height": {"magnitude": 1},
            },
        },
        {
            "name": "autooffice-chart:s01.chart1",
            "shape_id": "s",
            "rect": {"left": 1.5, "top": 0, "width": 1, "height": 1},
        },
        {"name": "autooffice-chart:s01.chart1", "shape_id": "s", "rect": [1, 2, 3]},
    ],
)
def test_snapshot_from_api_rejects_invalid_geometry(placeholder: dict[str, object]) -> None:
    payload = {"presentationId": "p", "slides": [{"objectId": "s1", "placeholders": [placeholder]}]}

    with pytest.raises(DeckError, match=DECK_SLIDES):
        snapshot_from_api(payload)


def test_chart_requirements_rejects_missing_chart_and_duplicate_key() -> None:
    missing = _deck(BlockIR(slot="chart1", kind="chart", payload={}))
    with pytest.raises(DeckError, match="tidak memiliki data chart"):
        chart_requirements(missing)

    duplicate = _deck(
        BlockIR(slot="chart1", kind="chart", payload={}, chart=_chart()),
        BlockIR(slot="chart1", kind="chart", payload={}, chart=_chart()),
    )
    with pytest.raises(DeckError, match="duplikat"):
        chart_requirements(duplicate)


def test_block_kind_falls_back_to_legacy_attribute() -> None:
    assert _block_kind(BlockIR(slot="t", kind="text", payload={})) == "text"

    class Legacy:
        block_type = "table"

    class Unknown:
        pass

    assert _block_kind(Legacy()) == "table"  # type: ignore[arg-type]
    assert _block_kind(Unknown()) == ""  # type: ignore[arg-type]


def test_resolve_clients_accepts_mapping_and_sequence() -> None:
    drive = object()
    slides = object()
    sheets = object()

    from_mapping = _resolve_clients({"drive": drive, "slides": slides, "sheets": sheets})
    from_sequence = _resolve_clients([drive, slides, sheets])
    from_bundle = _resolve_clients(PublishClients(drive, slides, sheets))  # type: ignore[arg-type]

    assert from_mapping.drive is drive
    assert from_sequence.slides is slides
    assert from_bundle.sheets is sheets


def test_resolve_clients_rejects_incomplete_bundles() -> None:
    with pytest.raises(DeckError, match="kehilangan"):
        _resolve_clients({"drive": object(), "slides": object()})
    with pytest.raises(DeckError, match="posisional"):
        _resolve_clients([object(), object()])
    with pytest.raises(DeckError, match="tidak dikenali"):
        _resolve_clients(object())  # type: ignore[arg-type]


def test_coerce_state_accepts_mapping_path_and_none(tmp_path: Path) -> None:
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(b"pptx")
    state = SlidesState(deck_sha256="a" * 64)

    assert _coerce_state(state, pptx) is state
    assert _coerce_state(state.to_dict(), pptx).deck_sha256 == "a" * 64
    assert _coerce_state(tmp_path / "state.json", pptx).path == tmp_path / "state.json"
    assert _coerce_state(None, pptx).deck_sha256


def test_coerce_state_rejects_unsupported_value(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="State publisher"):
        _coerce_state(1, tmp_path / "deck.pptx")  # type: ignore[arg-type]


def test_coerce_deck_loads_path(tmp_path: Path) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(
        "schema: autooffice.deck/v2\n"
        "meta:\n  title: Deck\n  author: Tim\n"
        "theme:\n  name: indigo\n"
        "slides:\n  - id: s01\n    layout: cover\n    title: Deck\n    author: Tim\n",
        encoding="utf-8",
    )

    assert _coerce_deck(source).slides[0].slide_id == "s01"
