"""Tes loader spec grid/frame area dan matematika rect area."""

from importlib import resources

import pytest
from ruamel.yaml import YAML

from autooffice.deck.template.spec import (
    SLOT_KINDS,
    Area,
    Grid,
    SpecError,
    area_rect,
    default_spec,
    matrix_text_rects,
    parse_spec,
    row_heights,
    row_rect,
    surface_rect,
    text_rect,
    validate_frame_bounds,
)
from autooffice.design.theme import resolve_theme


def _spec_text() -> str:
    """Teks spec bawaan sebagai sumber kasus uji berbasis YAML."""
    return (
        resources.files("autooffice.deck")
        .joinpath("data", "template-spec.yaml")
        .read_text(encoding="utf-8")
    )


def _spec_mapping() -> dict[str, object]:
    """Baca spec bawaan sebagai mapping yang bisa dimutasi kasus uji."""
    text = _spec_text()
    loader = YAML(typ="safe", pure=True)
    loaded = loader.load(text)
    assert isinstance(loaded, dict)
    return loaded


def _area(mapping: dict[str, object], layout: str, name: str) -> dict[str, object]:
    """Ambil mapping area berdasarkan layout dan nama area."""
    layouts = mapping["layouts"]
    assert isinstance(layouts, dict)
    raw_layout = layouts[layout]
    assert isinstance(raw_layout, dict)
    areas = raw_layout["areas"]
    assert isinstance(areas, list)
    for area in areas:
        assert isinstance(area, dict)
        if area["name"] == name:
            return area
    raise AssertionError(f"area {name!r} tidak ada")


def _as_grid(
    mapping: dict[str, object],
    layout: str,
    rows: tuple[float, ...],
    areas: tuple[dict[str, object], ...],
) -> None:
    """Ubah satu layout frame menjadi layout grid untuk menguji parser grid."""
    layouts = mapping["layouts"]
    assert isinstance(layouts, dict)
    raw_layout = layouts[layout]
    assert isinstance(raw_layout, dict)
    raw_layout.pop("frame")
    raw_layout["rows"] = [{"weight": weight} for weight in rows]
    raw_layout["areas"] = [dict(area) for area in areas]


def _grid_prose_mapping() -> dict[str, object]:
    """Spec dengan layout prose berupa grid tiga row."""
    mapping = _spec_mapping()
    _as_grid(
        mapping,
        "prose",
        (1.0, 4.6, 0.9),
        (
            {"name": "title", "row": 0, "column": 0, "column_span": 12},
            {
                "name": "body",
                "row": 1,
                "column": 0,
                "column_span": 12,
                "surface": "card",
            },
            {
                "name": "note",
                "row": 2,
                "column": 0,
                "column_span": 12,
                "surface": "note",
            },
        ),
    )
    return mapping


def _grid_image_split_mapping() -> dict[str, object]:
    """Spec dengan layout image-split berupa grid dua kolom."""
    mapping = _spec_mapping()
    _as_grid(
        mapping,
        "image-split",
        (1.0, 4.6),
        (
            {"name": "title", "row": 0, "column": 0, "column_span": 12},
            {"name": "body", "row": 1, "column": 0, "column_span": 7},
            {"name": "image1", "row": 1, "column": 7, "column_span": 5},
        ),
    )
    return mapping


def _grid_matrix_mapping() -> dict[str, object]:
    """Spec dengan layout matrix berupa grid dua row kuadran."""
    mapping = _spec_mapping()
    _as_grid(
        mapping,
        "matrix",
        (1.0, 0.7, 2.0, 0.7, 2.0, 1.12),
        (
            {"name": "title", "row": 0, "column": 0, "column_span": 12},
            {
                "name": "q1",
                "row": 1,
                "column": 0,
                "column_span": 6,
                "row_span": 2,
                "surface": "card",
            },
            {
                "name": "q2",
                "row": 1,
                "column": 6,
                "column_span": 6,
                "row_span": 2,
                "surface": "card",
            },
            {
                "name": "q3",
                "row": 3,
                "column": 0,
                "column_span": 6,
                "row_span": 2,
                "surface": "card",
            },
            {
                "name": "q4",
                "row": 3,
                "column": 6,
                "column_span": 6,
                "row_span": 2,
                "surface": "card",
            },
            {
                "name": "note",
                "row": 5,
                "column": 0,
                "column_span": 12,
                "surface": "note",
            },
        ),
    )
    return mapping


def test_default_spec_is_version_two_grid_area() -> None:
    spec = default_spec()

    assert spec.version == 2
    assert spec.columns == 12
    assert len(spec.layouts) == 17
    content = spec.layout("content")
    assert content.frame is True
    assert tuple(area.name for area in content.areas) == (
        "kicker",
        "title",
        "points",
        "note",
    )
    assert all(area.column_span >= 1 for layout in spec.layouts for area in layout.areas)


def test_diagram_slot_is_an_image_and_diagram_kind_is_gone() -> None:
    slot = default_spec().slots["diagram1"]

    assert slot.kind == "image"
    assert slot.accepted_kinds == ("image",)
    assert "diagram" not in SLOT_KINDS


def test_matrix_frame_areas_fill_content_region() -> None:
    spec = default_spec()
    grid = Grid.from_theme(resolve_theme("indigo"))
    matrix = spec.layout("matrix")
    quadrants = {area.name: area for area in matrix.areas if area.name.startswith("q")}

    assert matrix.frame is True
    assert tuple(quadrants) == ("q1", "q2", "q3", "q4")
    assert all(area.rect is not None for area in quadrants.values())
    assert round(area_rect(quadrants["q1"], (), grid)[1] / 914400, 2) == 1.95
    assert round(area_rect(quadrants["q3"], (), grid)[1] / 914400, 2) == 4.12
    assert (
        round(
            (area_rect(quadrants["q3"], (), grid)[1] + area_rect(quadrants["q3"], (), grid)[3])
            / 914400,
            2,
        )
        == 6.18
    )


def test_frame_areas_use_absolute_inches() -> None:
    spec = default_spec()
    cover = spec.layout("cover")
    content = spec.layout("content")
    title = next(area for area in cover.areas if area.name == "title")
    points = next(area for area in content.areas if area.name == "points")

    assert cover.frame is True
    assert content.frame is True
    assert title.rect is not None
    assert points.rect is not None
    assert tuple(round(value / 914400, 3) for value in title.rect) == (0.9, 1.28, 10.9, 2.2)
    assert tuple(round(value / 914400, 3) for value in points.rect) == (
        0.9,
        1.95,
        11.53,
        4.23,
    )


def test_frame_bounds_use_canvas_dimensions() -> None:
    mapping = _spec_mapping()
    _area(mapping, "cover", "title")["x"] = 12.0
    spec = parse_spec(mapping)

    with pytest.raises(SpecError) as caught:
        validate_frame_bounds(spec, 12192000, 6858000)

    assert caught.value.path == "layouts.cover.areas[1].width"
    assert "kanvas" in caught.value.message


def test_background_uses_frame_header_at_reference_offsets() -> None:
    spec = default_spec()
    layout = spec.layout("background")
    grid = Grid.from_theme(resolve_theme("indigo"))
    kicker = next(area for area in layout.areas if area.name == "kicker")
    title = next(area for area in layout.areas if area.name == "title")
    point = next(area for area in layout.areas if area.name == "point1")

    assert layout.frame is True
    assert tuple(round(value / 914400, 2) for value in area_rect(kicker, (), grid)[:2]) == (
        0.9,
        0.55,
    )
    assert tuple(round(value / 914400, 2) for value in area_rect(title, (), grid)[:2]) == (
        0.9,
        0.78,
    )
    point_rect = area_rect(point, (), grid)
    assert tuple(
        round(value / 914400, 2) for value in (point_rect[0], point_rect[1], point_rect[3])
    ) == (
        0.9,
        1.95,
        4.91,
    )


def test_all_non_cover_closing_headers_use_reference_geometry() -> None:
    spec = default_spec()
    grid = Grid.from_theme(resolve_theme("indigo"))

    for layout in spec.layouts:
        if layout.layout_id in {"cover", "closing"}:
            continue
        title = next(area for area in layout.areas if area.name == "title")
        title_rect = area_rect(title, (), grid)
        assert round(title_rect[1] / 914400, 2) == 0.78, layout.layout_id
        assert round(title_rect[3] / 914400, 2) == 1.02, layout.layout_id
        after_title = False
        first_content = None
        for area in layout.areas:
            if area.name == "kicker":
                continue
            if after_title:
                first_content = area
                break
            if area.name == "title":
                after_title = True
        assert first_content is not None, layout.layout_id
        assert round(area_rect(first_content, (), grid)[1] / 914400, 2) == 1.95, layout.layout_id


def test_content_areas_do_not_overlap_note() -> None:
    spec = default_spec()
    grid = Grid.from_theme(resolve_theme("indigo"))

    for layout in spec.layouts:
        if layout.layout_id == "cover":
            continue
        note = next((area for area in layout.areas if area.name == "note"), None)
        limit = 6.18 if note is not None else 6.86
        for area in layout.areas:
            if area.name in {"title", "note"}:
                continue
            rect = area_rect(area, (), grid)
            assert round((rect[1] + rect[3]) / 914400, 2) <= limit, (layout.layout_id, area.name)


def test_media_layouts_have_no_subtitle_area() -> None:
    spec = default_spec()
    grid = Grid.from_theme(resolve_theme("indigo"))

    for layout_id in ("diagram", "image-full"):
        layout = spec.layout(layout_id)
        assert all(area.name != "subtitle" for area in layout.areas), layout_id
    image_layout = spec.layout("image-full")
    image = next(area for area in image_layout.areas if area.name == "image1")
    credit = next(area for area in image_layout.areas if area.name == "credit")
    image_rect = area_rect(image, (), grid)
    credit_rect = area_rect(credit, (), grid)
    assert round(image_rect[1] / 914400, 2) == 1.95
    assert round(image_rect[3] / 914400, 2) == 4.33
    assert round(credit_rect[1] / 914400, 2) == 6.38
    assert round((credit_rect[1] + credit_rect[3]) / 914400, 2) == 6.86


def test_lead_area_is_removed_from_every_layout() -> None:
    spec = default_spec()

    assert "lead" not in spec.slots
    assert all(area.name != "lead" for layout in spec.layouts for area in layout.areas)


@pytest.mark.parametrize(
    ("layout_id", "companion"),
    [("chart", "legend"), ("chart-split", "text1")],
)
def test_chart_plot_unit_and_note_do_not_overlap(layout_id: str, companion: str) -> None:
    spec = default_spec()
    grid = Grid.from_theme(resolve_theme("indigo"))
    layout = spec.layout(layout_id)
    plot = next(area for area in layout.areas if area.name == "chart1")
    side = next(area for area in layout.areas if area.name == companion)
    unit = next(area for area in layout.areas if area.name == "unit")
    note = next(area for area in layout.areas if area.name == "note")

    plot_rect = area_rect(plot, (), grid)
    side_rect = area_rect(side, (), grid)
    unit_rect = area_rect(unit, (), grid)
    note_rect = area_rect(note, (), grid)

    assert plot_rect[1] + plot_rect[3] <= unit_rect[1]
    assert unit_rect[1] + unit_rect[3] <= note_rect[1]
    assert side_rect[1] == plot_rect[1]
    assert side_rect[1] + side_rect[3] <= note_rect[1]
    assert side_rect[0] >= plot_rect[0] + plot_rect[2]
    assert round(plot_rect[1] / 914400, 2) == 1.95
    assert round(plot_rect[3] / 914400, 2) == 3.90
    assert round(unit_rect[1] / 914400, 2) == 5.90
    assert round(note_rect[1] / 914400, 2) == 6.18


def test_note_bar_must_fit_inside_area() -> None:
    theme = resolve_theme("indigo")
    grid = Grid.from_theme(theme)
    area = Area(name="note", rect=(0, 0, 914400, 457200), surface="note")

    with pytest.raises(SpecError) as caught:
        surface_rect(area, (), grid, theme)

    assert "melebihi area" in caught.value.message


def test_content_card_and_note_inset_text_boxes() -> None:
    spec = default_spec()
    theme = resolve_theme("indigo")
    grid = Grid.from_theme(theme)
    layout = spec.layout("content")
    heights: tuple[int, ...] = ()
    points = next(area for area in layout.areas if area.name == "points")
    note = next(area for area in layout.areas if area.name == "note")

    card = surface_rect(points, heights, grid, theme)
    card_text = text_rect(points, heights, grid, theme)
    note_bar = surface_rect(note, heights, grid, theme)
    note_text = text_rect(note, heights, grid, theme)
    note_area = area_rect(note, heights, grid)

    assert points.surface == "card"
    assert card == area_rect(points, heights, grid)
    assert card_text == (
        card[0] + theme.card.padding_x_emu,
        card[1] + theme.card.padding_y_emu,
        card[2] - 2 * theme.card.padding_x_emu,
        card[3] - 2 * theme.card.padding_y_emu,
    )
    assert note.surface == "note"
    assert note_bar[3] == theme.note.height_emu
    assert note_bar[1] + note_bar[3] == note_area[1] + note_area[3]
    assert note_text[0] == note_bar[0] + theme.note.padding_x_emu
    assert note_text[2] == note_bar[2] - 2 * theme.note.padding_x_emu


def test_matrix_text_rects_respect_card_padding() -> None:
    spec = default_spec()
    theme = resolve_theme("indigo")
    grid = Grid.from_theme(theme)
    layout = spec.layout("matrix")
    q1 = next(area for area in layout.areas if area.name == "q1")

    card = surface_rect(q1, (), grid, theme)
    heading, text = matrix_text_rects(q1, (), grid, theme)

    assert heading[0] == card[0] + theme.card.padding_x_emu
    assert heading[1] == card[1] + theme.card.padding_y_emu
    assert text[0] == heading[0]
    assert text[1] == heading[1] + heading[3] + grid.row_gap_emu
    assert text[3] > 0


def test_unknown_surface_is_rejected() -> None:
    mapping = _spec_mapping()
    _area(mapping, "content", "points")["surface"] = "panel"

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.content.areas[2].surface"
    assert "surface" in caught.value.message


def test_row_span_rect_covers_rows_and_gap() -> None:
    spec = parse_spec(_grid_matrix_mapping())
    grid = Grid.from_theme(resolve_theme("indigo"))
    layout = spec.layout("matrix")
    heights = row_heights(layout.rows, grid.content_height_emu, grid.row_gap_emu)
    q1 = next(area for area in layout.areas if area.name == "q1")

    heading = row_rect(q1, q1.row, heights, grid)
    rect = area_rect(q1, heights, grid)

    assert rect[0] == heading[0]
    assert rect[1] == heading[1]
    assert rect[2] == heading[2]
    assert rect[3] == heights[q1.row] + grid.row_gap_emu + heights[q1.row + 1]
    text_top = heading[1] + heading[3] + grid.row_gap_emu
    assert text_top == row_rect(q1, q1.row + 1, heights, grid)[1]


def test_column_span_rect_is_contiguous() -> None:
    spec = parse_spec(_grid_image_split_mapping())
    grid = Grid.from_theme(resolve_theme("indigo"))
    layout = spec.layout("image-split")
    heights = row_heights(layout.rows, grid.content_height_emu, grid.row_gap_emu)
    body = next(area for area in layout.areas if area.name == "body")
    image = next(area for area in layout.areas if area.name == "image1")

    body_rect = area_rect(body, heights, grid)
    image_rect = area_rect(image, heights, grid)

    assert body_rect[0] == grid.content_left_emu
    assert image_rect[0] == body_rect[0] + body_rect[2] + grid.gutter_emu
    assert image_rect[0] + image_rect[2] == grid.content_right_emu


def test_overlapping_area_is_rejected() -> None:
    mapping = _grid_prose_mapping()
    body = _area(mapping, "prose", "body")
    body["row"] = 0
    body["column"] = 0

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].name"
    assert "bertumpuk" in caught.value.message


def test_area_outside_grid_is_rejected() -> None:
    mapping = _grid_prose_mapping()
    body = _area(mapping, "prose", "body")
    body["column"] = 8
    body["column_span"] = 5

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].column"


def test_area_outside_rows_is_rejected() -> None:
    mapping = _grid_prose_mapping()
    body = _area(mapping, "prose", "body")
    body["row"] = 3
    body["row_span"] = 2

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].row"


def test_column_span_must_be_positive() -> None:
    mapping = _grid_prose_mapping()
    _area(mapping, "prose", "body")["column_span"] = 0

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].column_span"


def test_row_span_must_be_positive() -> None:
    mapping = _grid_matrix_mapping()
    _area(mapping, "matrix", "q1")["row_span"] = 0

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.matrix.areas[1].row_span"


def test_matrix_area_requires_two_rows() -> None:
    mapping = _grid_matrix_mapping()
    _area(mapping, "matrix", "q1")["row_span"] = 1

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.matrix.areas[1].row_span"


def test_duplicate_area_name_is_rejected() -> None:
    mapping = _spec_mapping()
    _area(mapping, "prose", "body")["name"] = "title"

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].name"
    assert "duplikat" in caught.value.message


def test_unknown_area_name_is_rejected() -> None:
    mapping = _spec_mapping()
    _area(mapping, "prose", "body")["name"] = "tidak_ada"

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].name"
    assert "tidak ada di slots" in caught.value.message


def test_missing_column_span_is_rejected() -> None:
    mapping = _grid_prose_mapping()
    del _area(mapping, "prose", "body")["column_span"]

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.areas[1].column_span"


@pytest.mark.parametrize("weight", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_row_weight_is_rejected(weight: float) -> None:
    mapping = _grid_prose_mapping()
    layouts = mapping["layouts"]
    assert isinstance(layouts, dict)
    prose = layouts["prose"]
    assert isinstance(prose, dict)
    rows = prose["rows"]
    assert isinstance(rows, list)
    rows[0]["weight"] = weight

    with pytest.raises(SpecError) as caught:
        parse_spec(mapping)

    assert caught.value.path == "layouts.prose.rows[0].weight"
    assert "finite" in caught.value.message
