"""Tes kontrak template PPTX terhadap spec dan placeholder."""

import shutil
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.slide import Slide
from ruamel.yaml import YAML

from autooffice.deck.errors import DECK_TEMPLATE, DeckError
from autooffice.deck.template.contract import (
    LAYOUT_NAMES,
    THEME_NAMES,
    assert_template,
    check_template,
)
from autooffice.deck.template.spec import SpecError, parse_spec
from autooffice.design.theme import resolve_theme

EXPECTED_COUNTS = (8, 9, 8, 10, 11, 17, 7, 7, 4, 8, 7, 5, 5, 7, 11, 17)


def _template_path(theme: str) -> Traversable:
    return resources.files("autooffice.deck").joinpath(
        "data", "templates", f"template-{theme}.pptx"
    )


def _copy_template(tmp_path: Path, theme: str) -> Path:
    target = tmp_path / f"template-{theme}.pptx"
    with resources.as_file(_template_path(theme)) as source:
        shutil.copy2(source, target)
    return target


def _presentation(path: Path) -> Presentation:
    return Presentation(str(path))


def _shape_named(slide: Slide, name: str) -> object:
    return next(shape for shape in slide.shapes if shape.name == name)


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_repository_templates_pass_contract(theme: str) -> None:
    report = check_template(theme)

    assert report.ok
    assert report.violations == ()
    assert report.theme == theme
    assert report.layouts == LAYOUT_NAMES
    assert len(report.layouts) == 16
    assert report.shape_counts == EXPECTED_COUNTS
    assert report.shape_count == sum(EXPECTED_COUNTS)


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_assert_template_accepts_repository_templates(theme: str) -> None:
    report = assert_template(theme)

    assert report.ok
    assert report.theme == theme


def test_missing_placeholder_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    _shape_named(presentation.slides[2], "ph_points").name = "ph_points_lama"
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert not report.ok
    assert any("kehilangan placeholder 'ph_points'" in item for item in report.violations)
    assert any("placeholder asing 'ph_points_lama'" in item for item in report.violations)
    assert any(item.startswith("slides[2]") for item in report.violations)


def test_foreign_placeholder_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "hitam")
    presentation = _presentation(path)
    _shape_named(presentation.slides[4], "ph_step4").name = "ph_tambahan"
    presentation.save(str(path))

    report = check_template("hitam", path=path)

    assert any("kehilangan placeholder 'ph_step4'" in item for item in report.violations)
    assert any("placeholder asing 'ph_tambahan'" in item for item in report.violations)


def test_foreign_surface_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    shape = _shape_named(presentation.slides[2], "decor_slide_number")
    shape.name = "surface_asing"
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert not report.ok
    assert any("surface asing 'surface_asing'" in item for item in report.violations)


def test_duplicate_placeholder_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    _shape_named(presentation.slides[2], "ph_lead").name = "ph_title"
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert any("menduplikasi placeholder 'ph_title'" in item for item in report.violations)


def test_swapped_slide_order_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    slide_ids = presentation.slides._sldIdLst
    first = slide_ids[0]
    slide_ids.remove(first)
    slide_ids.insert(1, first)
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert any(item.startswith("slides[0]") for item in report.violations)
    assert any(item.startswith("slides[1]") for item in report.violations)


def test_assert_template_rejects_broken_copy(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    _shape_named(presentation.slides[2], "ph_points").name = "ph_points_lama"
    presentation.save(str(path))

    with pytest.raises(DeckError) as caught:
        assert_template("indigo", path=path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "templates.indigo"


def test_missing_slide_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    slide_ids = presentation.slides._sldIdLst
    slide_ids.remove(slide_ids[-1])
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert any(
        "jumlah slide 15 tidak sama dengan jumlah layout 16" in item for item in report.violations
    )
    assert any("tidak ditemukan" in item for item in report.violations)
    assert len(report.shape_counts) == 16


def test_extra_slide_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    presentation.slides.add_slide(presentation.slide_layouts[0])
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert any(
        "jumlah slide 17 tidak sama dengan jumlah layout 16" in item for item in report.violations
    )
    assert any("kelebihan slide tanpa layout" in item for item in report.violations)
    assert len(report.shape_counts) == 17


def test_unknown_theme_is_rejected() -> None:
    with pytest.raises(DeckError) as caught:
        check_template("biru")
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "theme"


def test_missing_template_file_is_rejected(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pptx"

    with pytest.raises(DeckError) as caught:
        check_template("indigo", path=missing)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "templates.indigo"


def test_missing_spec_file_is_rejected(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=missing)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "spec"


def test_invalid_spec_yaml_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text("layouts: [\n", encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "spec"


def test_empty_spec_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text("slots: {}\n", encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "version"


def test_non_string_spec_key_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        "version: 2\ngrid: {columns: 12}\nslots:\n  1: {type: text}\nlayouts: {}\n",
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "slots"


def _spec_with_replacement(old: str, new: str) -> str:
    """Salin spec bawaan lalu ganti satu potongan teks."""
    text = (
        resources.files("autooffice.deck")
        .joinpath("data", "template-spec.yaml")
        .read_text(encoding="utf-8")
    )
    assert old in text
    return text.replace(old, new, 1)


def test_spec_layout_rows_not_array_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        _spec_with_replacement(
            "  prose:\n"
            "    rows:\n"
            "      - weight: 1.0\n"
            "      - weight: 0.8\n"
            "      - weight: 4.6\n"
            "      - weight: 0.9\n",
            "  prose:\n    rows: 12\n",
        ),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "layouts.prose.rows"


def test_spec_slot_without_type_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        "version: 2\ngrid: {columns: 12}\nslots:\n  title: {}\nlayouts: {}\n",
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "slots.title.type"


def test_spec_unknown_slot_type_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        "version: 2\ngrid: {columns: 12}\nslots:\n  title: {type: gambar}\nlayouts: {}\n",
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "slots.title.type"


def test_spec_undefined_area_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        _spec_with_replacement(
            "- {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.02, surface: card}",
            "- {name: tidak_ada, x: 0.9, y: 1.95, width: 11.53, height: 4.02, surface: card}",
        ),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "layouts.content.areas[3].name"
    assert "tidak ada di slots" in caught.value.message


def test_spec_unknown_layout_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        _spec_with_replacement("  cover:\n", "  hero:\n"),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "layouts.hero"


def test_spec_layout_order_is_enforced(tmp_path: Path) -> None:
    loader = YAML(typ="safe", pure=True)
    text = (
        resources.files("autooffice.deck")
        .joinpath("data", "template-spec.yaml")
        .read_text(encoding="utf-8")
    )
    data = loader.load(text)
    assert isinstance(data, dict)
    layouts = data["layouts"]
    assert isinstance(layouts, dict)
    data["layouts"] = {
        "toc": layouts["toc"],
        "cover": layouts["cover"],
        **{name: value for name, value in layouts.items() if name not in {"toc", "cover"}},
    }

    with pytest.raises(SpecError) as caught:
        parse_spec(data)
    assert caught.value.path == "layouts"


def test_spec_overlapping_area_is_rejected(tmp_path: Path) -> None:
    spec_path = tmp_path / "spec.yaml"
    source = resources.files("autooffice.deck").joinpath("data", "template-spec.yaml")
    text = source.read_text(encoding="utf-8").replace(
        "- {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.02, surface: card}",
        "- {name: points, x: 0.9, y: 0.78, width: 11.53, height: 4.02, surface: card}",
    )
    spec_path.write_text(text, encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)
    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "layouts.content.areas[3].name"
    assert "bertumpuk" in caught.value.message


def test_spec_grid_columns_must_match_theme(tmp_path: Path) -> None:
    expected = resolve_theme("indigo").grid.columns
    wrong = expected + 1
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        _spec_with_replacement(
            "grid:\n  columns: 12\n",
            f"grid:\n  columns: {wrong}\n",
        ),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        check_template("indigo", spec_path=spec_path)

    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == "grid.columns"
    assert str(expected) in caught.value.message
    assert str(wrong) in caught.value.message


def test_area_span_mismatch_is_detected(tmp_path: Path) -> None:
    path = _copy_template(tmp_path, "indigo")
    presentation = _presentation(path)
    shape = _shape_named(presentation.slides[2], "ph_points")
    shape.width = shape.width - 1000
    presentation.save(str(path))

    report = check_template("indigo", path=path)

    assert not report.ok
    assert any("area 'ph_points' memakai rect" in item for item in report.violations)
