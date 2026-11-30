"""Tes spec dan generator template deck v2."""

import shutil
import subprocess
import sys
import zipfile
from importlib import resources
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from ruamel.yaml import YAML

from autooffice.deck.template.spec import Grid, area_rect, default_spec
from autooffice.design.contrast import contrast_ratio
from autooffice.design.theme import resolve_theme

ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = ROOT / "tools" / "deck_template" / "build.py"
SPEC_PATH = resources.files("autooffice.deck").joinpath("data", "template-spec.yaml")
TEMPLATE_DIR = ROOT / "src" / "autooffice" / "deck" / "data" / "templates"
THEME_NAMES = ("indigo", "hitam")
LAYOUT_ORDER = (
    "cover",
    "toc",
    "content",
    "background",
    "flow",
    "kpi",
    "table",
    "chart",
    "diagram",
    "closing",
    "prose",
    "image-full",
    "image-split",
    "chart-split",
    "comparison",
    "matrix",
    "cards-3",
    "cards-2",
    "image-split-cards",
    "list",
)
REQUIRED_SLOTS = {
    "cover": ("title", "author"),
    "toc": ("title",),
    "content": ("title", "points"),
    "background": ("title", "point1", "point2", "point3"),
    "flow": ("title", "step1", "step2", "step3", "step4"),
    "kpi": ("title",),
    "table": ("title", "table1"),
    "chart": ("title", "chart1"),
    "diagram": ("title", "diagram1"),
    "closing": ("title", "contact"),
    "prose": ("title", "body"),
    "image-full": ("title", "image1"),
    "image-split": ("title", "body", "image1"),
    "chart-split": ("title", "chart1", "text1"),
    "comparison": (
        "title",
        "left_heading",
        "right_heading",
        "left_points",
        "right_points",
    ),
    "matrix": (
        "title",
        "q1",
        "q2",
        "q3",
        "q4",
    ),
    "cards-3": ("kicker", "title"),
    "cards-2": ("kicker", "title"),
    "image-split-cards": ("kicker", "title", "image1"),
    "list": ("kicker", "title", "items"),
}
NEW_LAYOUTS = (
    "prose",
    "image-full",
    "image-split",
    "chart-split",
    "comparison",
    "matrix",
    "cards-3",
    "cards-2",
    "image-split-cards",
    "list",
)
MIN_ONE_OF = {
    "toc": ("group1", "group2", "group3"),
    "kpi": ("kpi1", "kpi2", "kpi3", "kpi4"),
}


def _run(*arguments: Path | str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), *(str(item) for item in arguments)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _first_byte_difference(actual: bytes, expected: bytes) -> str:
    """Deskripsikan perbedaan byte pertama antara hasil generator dan template."""
    for offset in range(min(len(actual), len(expected))):
        if actual[offset] != expected[offset]:
            return (
                f"offset {offset}: generator 0x{actual[offset]:02x}, "
                f"template 0x{expected[offset]:02x}"
            )
    if len(actual) != len(expected):
        return f"panjang {len(actual)} byte != {len(expected)} byte"
    return "tidak ada perbedaan"


def _load_spec() -> dict[str, object]:
    loader = YAML(typ="safe", pure=True)
    data = loader.load(SPEC_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _area_names(spec: dict[str, object], layout_id: str) -> tuple[str, ...]:
    layouts = spec["layouts"]
    assert isinstance(layouts, dict)
    layout = layouts[layout_id]
    assert isinstance(layout, dict)
    areas = layout["areas"]
    assert isinstance(areas, list)
    result: list[str] = []
    for area in areas:
        assert isinstance(area, dict)
        result.append(str(area["name"]))
    return tuple(result)


def _expected_shapes(spec: dict[str, object]) -> dict[str, dict[str, str]]:
    slots = spec["slots"]
    assert isinstance(slots, dict)
    expected: dict[str, dict[str, str]] = {}
    for layout_id in LAYOUT_ORDER:
        shapes: dict[str, str] = {}
        for area_name in _area_names(spec, layout_id):
            slot = slots[area_name]
            assert isinstance(slot, dict)
            if slot["type"] == "metric":
                shapes[f"ph_{area_name}_value"] = str(slot["sample"])
                shapes[f"ph_{area_name}_label"] = str(slot["sample_label"])
            elif slot["type"] == "matrix":
                shapes[f"ph_{area_name}_heading"] = str(slot["sample"])
                shapes[f"ph_{area_name}_text"] = str(slot["sample_text"])
            elif slot["type"] == "card":
                shapes[f"ph_{area_name}_kicker"] = str(slot["sample_kicker"])
                shapes[f"ph_{area_name}_title"] = str(slot["sample"])
                shapes[f"ph_{area_name}_body"] = str(slot["sample_body"])
                if layout_id != "cards-3":
                    shapes[f"ph_{area_name}_bullets"] = str(slot["sample_bullets"])
                if layout_id != "image-split-cards":
                    shapes[f"ph_{area_name}_metric"] = str(slot["sample_metric"])
                    shapes[f"ph_{area_name}_metric_label"] = str(slot["sample_metric_label"])
                    shapes[f"ph_{area_name}_source"] = str(slot["sample_source"])
            elif slot["type"] == "toc_group":
                lines = str(slot["sample"]).split("\n")
                start = 1 + 5 * (int(area_name.removeprefix("group")) - 1)
                for row, line in enumerate(lines, start=1):
                    shapes[f"ph_{area_name}_num{row}"] = str(start + row - 1)
                    shapes[f"ph_{area_name}_text{row}"] = line
            elif slot["type"] == "list_items":
                lines = str(slot["sample"]).split("\n")
                for row, line in enumerate(lines, start=1):
                    shapes[f"ph_item{row}_num"] = str(row)
                    shapes[f"ph_item{row}_text"] = line
            else:
                shapes[f"ph_{area_name}"] = str(slot["sample"])
        expected[layout_id] = shapes
    return expected


def _shape_names(slide: object) -> list[str]:
    return [
        shape.name
        for shape in slide.shapes  # type: ignore[attr-defined]
        if shape.name.startswith("ph_")
    ]


def _shapes_by_name(slide: object) -> dict[str, object]:
    return {shape.name: shape for shape in slide.shapes}  # type: ignore[attr-defined]


def _alignments(shape: object) -> tuple[PP_ALIGN | None, ...]:
    return tuple(
        paragraph.alignment
        for paragraph in shape.text_frame.paragraphs  # type: ignore[attr-defined]
    )


def test_build_twice_is_byte_identical(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first_run = _run("--out-dir", first)
    second_run = _run("--out-dir", second)

    assert first_run.returncode == 0, first_run.stderr
    assert second_run.returncode == 0, second_run.stderr
    for theme in THEME_NAMES:
        name = f"template-{theme}.pptx"
        assert (first / name).read_bytes() == (second / name).read_bytes()

    with zipfile.ZipFile(first / "template-indigo.pptx") as archive:
        entries = [info.filename for info in archive.infolist()]
        assert entries == sorted(entries)
        assert len({info.date_time for info in archive.infolist()}) == 1


def test_generated_templates_match_committed_bytes(tmp_path: Path) -> None:
    result = _run("--out-dir", tmp_path)

    assert result.returncode == 0, result.stderr
    for theme in THEME_NAMES:
        name = f"template-{theme}.pptx"
        generated = (tmp_path / name).read_bytes()
        committed = (TEMPLATE_DIR / name).read_bytes()
        assert generated == committed, (
            f"template-{theme}: hasil generator berbeda dari template committed; "
            f"perbedaan pertama {_first_byte_difference(generated, committed)}"
        )


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_template_layouts_and_shapes_match_spec(theme: str) -> None:
    expected = _expected_shapes(_load_spec())
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")

    assert len(presentation.slides) == len(LAYOUT_ORDER)
    for slide, layout_id in zip(presentation.slides, LAYOUT_ORDER, strict=True):
        names = _shape_names(slide)
        assert len(names) == len(set(names))
        assert set(names) == set(expected[layout_id])


def test_template_catalog_contains_all_contract_layouts() -> None:
    spec = _load_spec()

    assert tuple(spec["layouts"]) == LAYOUT_ORDER
    assert len(LAYOUT_ORDER) == 20


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_new_layouts_place_text_left(theme: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    for layout_id in NEW_LAYOUTS:
        for name, shape in _shapes_by_name(slides[layout_id]).items():
            if (
                name in {"ph_image1", "ph_chart1"}
                or name.startswith("surface_")
                or name.startswith("decor_")
            ):
                continue
            alignments = _alignments(shape)
            assert alignments
            assert all(alignment == PP_ALIGN.LEFT for alignment in alignments), (
                layout_id,
                name,
            )


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_template_samples_match_spec(theme: str) -> None:
    expected = _expected_shapes(_load_spec())
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")

    for slide, layout_id in zip(presentation.slides, LAYOUT_ORDER, strict=True):
        by_name = {shape.name: shape for shape in slide.shapes}
        for name, text in expected[layout_id].items():
            shape = by_name[name]
            assert shape.text_frame.text == text


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_cover_and_closing_text_is_left(theme: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))
    cover = _shapes_by_name(slides["cover"])
    closing = _shapes_by_name(slides["closing"])
    content = _shapes_by_name(slides["content"])

    assert _alignments(cover["ph_title"]) == (PP_ALIGN.LEFT,)
    assert _alignments(cover["ph_author"]) == (PP_ALIGN.LEFT,)
    assert _alignments(closing["ph_title"]) == (PP_ALIGN.LEFT,)
    assert _alignments(cover["ph_summary_value"]) == (PP_ALIGN.LEFT,)
    assert _alignments(cover["ph_summary_label"]) == (PP_ALIGN.LEFT,)
    assert _alignments(closing["ph_kicker"]) == (PP_ALIGN.LEFT,)

    points = _alignments(content["ph_points"])
    assert points
    assert all(alignment == PP_ALIGN.LEFT for alignment in points)


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_titles_use_theme_ink_and_body_stays_ink(theme: str) -> None:
    colors = resolve_theme(theme).colors
    ink = colors.ink.lstrip("#").upper()
    accent = colors.accent.lstrip("#").upper()
    assert accent != ink or theme == "hitam"
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    for layout_id in LAYOUT_ORDER:
        title = _shapes_by_name(slides[layout_id])["ph_title"]
        run = title.text_frame.paragraphs[0].runs[0]  # type: ignore[attr-defined]
        assert str(run.font.color.rgb) == ink, layout_id

    points = _shapes_by_name(slides["content"])["ph_points"]
    points_run = points.text_frame.paragraphs[0].runs[0]  # type: ignore[attr-defined]
    assert str(points_run.font.color.rgb) == ink


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_required_placeholders_are_present(theme: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme}.pptx")

    for slide, layout_id in zip(presentation.slides, LAYOUT_ORDER, strict=True):
        names = set(_shape_names(slide))
        for slot_id in REQUIRED_SLOTS[layout_id]:
            if slot_id == "items":
                assert "ph_item1_num" in names
                continue
            assert any(
                name in names
                for name in (
                    f"ph_{slot_id}",
                    f"ph_{slot_id}_heading",
                    f"ph_{slot_id}_text",
                    f"ph_{slot_id}_value",
                )
            )
        group = MIN_ONE_OF.get(layout_id, ())
        if group:
            assert any(
                f"ph_{slot_id}_num1" in names
                or f"ph_{slot_id}" in names
                or f"ph_{slot_id}_value" in names
                for slot_id in group
            )


def test_surface_and_cover_decor_shapes_match_tokens() -> None:
    spec = default_spec()
    theme = resolve_theme("indigo")
    grid = Grid.from_theme(theme)
    presentation = Presentation(TEMPLATE_DIR / "template-indigo.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    layout = spec.layout("content")
    heights: tuple[int, ...] = ()
    points = next(area for area in layout.areas if area.name == "points")
    content = _shapes_by_name(slides["content"])
    card = content["surface_points"]
    points_shape = content["ph_points"]
    card_rect = area_rect(points, heights, grid)

    assert (card.left, card.top, card.width, card.height) == card_rect
    assert str(card.fill.fore_color.rgb) == theme.card.fill.lstrip("#")
    assert card.line.width == theme.card.border_emu
    assert points_shape.left - card.left == theme.card.padding_x_emu
    assert card.top + card.height - (points_shape.top + points_shape.height) == (
        theme.card.padding_y_emu
    )

    cover = _shapes_by_name(slides["cover"])
    bar = cover["decor_cover_bar"]
    rule = cover["decor_cover_rule"]
    assert (bar.left, bar.top, bar.width, bar.height) == (
        0,
        0,
        theme.cover.bar_width_emu,
        grid.slide_height_emu,
    )
    assert (rule.width, rule.height) == (
        theme.cover.rule_width_emu,
        theme.cover.rule_height_emu,
    )
    assert str(bar.fill.fore_color.rgb) == theme.colors.accent.lstrip("#")
    assert str(rule.fill.fore_color.rgb) == theme.colors.accent.lstrip("#")


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_prose_body_has_no_surface_and_narrow_text_column(theme_name: str) -> None:
    theme = resolve_theme(theme_name)
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")
    slide = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))["prose"]
    shapes = _shapes_by_name(slide)
    body = shapes["ph_body"]
    inch = 914400

    assert "surface_body" not in shapes
    assert not any(name.startswith("surface_") for name in shapes)
    assert (body.left, body.top, body.width, body.height) == (
        round(0.9 * inch),
        round(1.95 * inch),
        round(9.5 * inch),
        round(4.91 * inch),
    )
    paragraph = body.text_frame.paragraphs[0]  # type: ignore[attr-defined]
    assert paragraph.runs[0].font.size.pt == theme.typography.body_pt
    assert paragraph.line_spacing == theme.typography.line_height


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_slide_number_uses_muted_color_with_contrast(theme_name: str) -> None:
    theme = resolve_theme(theme_name)
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    for layout_id in LAYOUT_ORDER:
        if layout_id == "cover":
            continue
        shapes = _shapes_by_name(slides[layout_id])
        run = shapes["decor_slide_number"].text_frame.paragraphs[0].runs[0]
        number_color = str(run.font.color.rgb)
        assert number_color == theme.colors.muted.lstrip("#").upper()
        background = theme.colors.surface if layout_id == "closing" else theme.colors.background
        assert contrast_ratio(f"#{number_color}", background) >= 4.5, layout_id


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_templates_have_no_note_shapes(theme_name: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")

    for slide in presentation.slides:
        names = {shape.name for shape in slide.shapes}
        assert "ph_note" not in names
        assert "surface_note" not in names
        assert "note" not in names


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_slide_number_is_present_on_all_layouts_except_cover(theme_name: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    for layout_id in LAYOUT_ORDER:
        names = _shapes_by_name(slides[layout_id])
        assert ("decor_slide_number" in names) is (layout_id != "cover"), layout_id


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_surface_shapes_are_drawn_before_their_text(theme_name: str) -> None:
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))

    for layout_id in LAYOUT_ORDER:
        names = [shape.name for shape in slides[layout_id].shapes]
        for index, name in enumerate(names):
            if not name.startswith("surface_"):
                continue
            area = name.removeprefix("surface_")
            placeholders = [
                position
                for position, candidate in enumerate(names)
                if candidate == f"ph_{area}" or candidate.startswith(f"ph_{area}_")
            ]
            assert placeholders, (layout_id, name)
            assert index < min(placeholders), (layout_id, name)


@pytest.mark.parametrize("theme_name", THEME_NAMES)
def test_all_non_cover_layouts_have_kicker(theme_name: str) -> None:
    theme = resolve_theme(theme_name)
    presentation = Presentation(TEMPLATE_DIR / f"template-{theme_name}.pptx")
    slides = dict(zip(LAYOUT_ORDER, presentation.slides, strict=True))
    accent = theme.colors.accent.lstrip("#").upper()

    for layout_id in LAYOUT_ORDER:
        if layout_id == "cover":
            continue
        kicker = _shapes_by_name(slides[layout_id])["ph_kicker"]
        assert (kicker.left, kicker.top, kicker.width, kicker.height) == (
            822960,
            502920,
            10543032,
            219456,
        ), layout_id
        run = kicker.text_frame.paragraphs[0].runs[0]
        assert run.font.size.pt == 11.0, layout_id
        assert run.font.bold is True, layout_id
        assert str(run.font.color.rgb) == accent, layout_id
        assert run.font._rPr.get("cap") == "all", layout_id


def test_check_accepts_repository_templates() -> None:
    result = _run("--check")

    assert result.returncode == 0, result.stderr
    assert "cocok" in result.stdout


def test_check_rejects_changed_template(tmp_path: Path) -> None:
    for theme in THEME_NAMES:
        name = f"template-{theme}.pptx"
        shutil.copy2(TEMPLATE_DIR / name, tmp_path / name)
    shutil.copy2(TEMPLATE_DIR / "templates.sha256", tmp_path / "templates.sha256")

    changed = tmp_path / "template-indigo.pptx"
    changed.write_bytes(changed.read_bytes() + b"\0")
    result = _run("--check", "--out-dir", tmp_path)

    assert result.returncode == 1
    assert "BEDA" in result.stderr
