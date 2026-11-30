"""Tes TOC bernomor dan layout list: schema, binder, verifier, dan template."""

import json
from pathlib import Path

import pytest
from pptx import Presentation

from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FIT, DECK_OUTPUT, DECK_SCHEMA, DECK_UNKNOWN_KEY, DeckError
from autooffice.deck.quality import VISUAL_LAYOUTS
from autooffice.deck.render.build import build_deck
from autooffice.deck.template.contract import LAYOUT_NAMES
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import resolve_theme

TEMPLATE_DIR = (
    Path(__file__).resolve().parents[2] / "src" / "autooffice" / "deck" / "data" / "templates"
)
INCH = 914400
ROW_TOLERANCE = 12700


def _deck(slides: list[dict[str, object]], *, theme: str = "indigo") -> str:
    """Susun deck YAML dari daftar slide dengan tabel visual penutup."""
    if not any(slide.get("layout") in VISUAL_LAYOUTS for slide in slides):
        slides = [
            *slides,
            {
                "id": "s99",
                "layout": "table",
                "kicker": "DATA",
                "title": "Tabel",
                "table1": {"columns": ["Nama", "Nilai"], "rows": [["A", "1"]]},
            },
        ]
    payload = "\n".join(f"  - {json.dumps(slide, ensure_ascii=False)}" for slide in slides)
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: TOC dan List Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        f"  name: {theme}\n"
        "slides:\n"
        f"{payload}\n"
    )


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "deck.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _shape(slide: object, name: str) -> object:
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _names(slide: object) -> set[str]:
    return {shape.name for shape in slide.shapes}  # type: ignore[attr-defined]


def _run(shape: object) -> object:
    return shape.text_frame.paragraphs[0].runs[0]  # type: ignore[attr-defined]


def _expect_error(path: Path, code: str, field_path: str) -> DeckError:
    with pytest.raises(DeckError) as caught:
        load_deck(path)
    assert caught.value.code == code
    assert caught.value.path == field_path
    return caught.value


def _toc_slide(
    *,
    group1: list[str] | None = None,
    group2: list[str] | None = None,
    group3: list[str] | None = None,
) -> dict[str, object]:
    slide: dict[str, object] = {
        "id": "s01",
        "layout": "toc",
        "kicker": "PETA",
        "title": "Daftar Isi",
    }
    for name, items in (("group1", group1), ("group2", group2), ("group3", group3)):
        if items is not None:
            slide[name] = items
    return slide


def test_toc_two_and_five_items_number_globally_and_fill_cards(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                _toc_slide(
                    group1=["Satu", "Dua"],
                    group2=["Tiga", "Empat", "Lima", "Enam", "Tujuh"],
                )
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    presentation = Presentation(str(output))
    slide = presentation.slides[0]
    names = _names(slide)
    assert not any(name.startswith("ph_") for name in names)
    assert "surface_group1" in names
    assert "surface_group2" in names
    assert "surface_group3" not in names
    assert not any(name.startswith("group3_") for name in names)

    numbers = [
        _shape(slide, f"group{group}_num{row}").text_frame.text  # type: ignore[attr-defined]
        for group, count in ((1, 2), (2, 5))
        for row in range(1, count + 1)
    ]
    assert numbers == [str(number) for number in range(1, 8)]

    theme = resolve_theme("indigo")
    number_run = _run(_shape(slide, "group1_num1"))
    label_run = _run(_shape(slide, "group1_text1"))
    assert number_run.font.size.pt == theme.toc.number_pt  # type: ignore[attr-defined]
    assert number_run.font.bold is True  # type: ignore[attr-defined]
    assert str(number_run.font.color.rgb) == theme.colors.accent.lstrip("#").upper()  # type: ignore[attr-defined]
    assert label_run.font.size.pt == theme.toc.label_pt  # type: ignore[attr-defined]
    assert label_run.font.bold is False  # type: ignore[attr-defined]
    assert str(label_run.font.color.rgb) == theme.colors.ink.lstrip("#").upper()  # type: ignore[attr-defined]

    group1_rows = [_shape(slide, f"group1_text{row}") for row in (1, 2)]
    group1_surface = _shape(slide, "surface_group1")
    assert group1_rows[0].top == group1_surface.top + theme.card.padding_y_emu  # type: ignore[attr-defined]
    assert (
        abs(
            (group1_rows[-1].top + group1_rows[-1].height)
            - (group1_surface.top + group1_surface.height - theme.card.padding_y_emu)
        )
        <= ROW_TOLERANCE
    )  # type: ignore[attr-defined]
    heights = [row.height for row in group1_rows]  # type: ignore[attr-defined]
    assert max(heights) - min(heights) <= ROW_TOLERANCE

    group2_rows = [_shape(slide, f"group2_text{row}") for row in range(1, 6)]
    group2_surface = _shape(slide, "surface_group2")
    assert (
        abs(
            (group2_rows[-1].top + group2_rows[-1].height)
            - (group2_surface.top + group2_surface.height - theme.card.padding_y_emu)
        )
        <= ROW_TOLERANCE
    )  # type: ignore[attr-defined]
    group2_heights = [row.height for row in group2_rows]  # type: ignore[attr-defined]
    assert max(group2_heights) - min(group2_heights) <= ROW_TOLERANCE

    for group, count in ((1, 2), (2, 5)):
        for row in range(1, count + 1):
            divider = _shape(slide, f"decor_group{group}_div{row}")
            number = _shape(slide, f"group{group}_num{row}")
            text = _shape(slide, f"group{group}_text{row}")
            assert divider.height == theme.toc.divider_emu  # type: ignore[attr-defined]
            assert divider.left == number.left  # type: ignore[attr-defined]
            assert divider.width == text.width + theme.toc.number_width_emu  # type: ignore[attr-defined]
            assert divider.top + divider.height == text.top + text.height  # type: ignore[attr-defined]
            assert str(divider.fill.fore_color.rgb) == theme.colors.border.lstrip("#").upper()  # type: ignore[attr-defined]


def test_toc_group_numbering_starts_at_one_when_first_group_absent(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck([_toc_slide(group2=["Satu", "Dua"])]))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    names = _names(slide)
    assert "group1_num1" not in names
    assert "surface_group1" not in names
    assert _shape(slide, "group2_num1").text_frame.text == "1"  # type: ignore[attr-defined]
    assert _shape(slide, "group2_num2").text_frame.text == "2"  # type: ignore[attr-defined]


def test_list_one_and_seven_items_fill_rows_without_notes(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                {
                    "id": "s01",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Satu Butir",
                    "items": ["Butir tunggal"],
                },
                {
                    "id": "s02",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Tujuh Butir",
                    "items": [f"Butir {number}" for number in range(1, 8)],
                },
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    presentation = Presentation(str(output))
    theme = resolve_theme("indigo")
    for slide_index, count in enumerate((1, 7)):
        slide = presentation.slides[slide_index]
        assert slide.has_notes_slide is False
        names = _names(slide)
        assert not any(name.startswith("ph_") for name in names)
        for row in range(1, count + 1):
            assert _shape(slide, f"item{row}_num").text_frame.text == str(row)  # type: ignore[attr-defined]
            assert _shape(slide, f"item{row}_text").text_frame.text == (
                "Butir tunggal" if count == 1 else f"Butir {row}"
            )
            divider = _shape(slide, f"decor_item{row}_div")
            text = _shape(slide, f"item{row}_text")
            assert divider.height == theme.list.divider_emu  # type: ignore[attr-defined]
            assert divider.top + divider.height == text.top + text.height  # type: ignore[attr-defined]
        for row in range(count + 1, 8):
            assert f"item{row}_num" not in names
            assert f"item{row}_text" not in names
            assert f"decor_item{row}_div" not in names

        rows = [_shape(slide, f"item{row}_text") for row in range(1, count + 1)]
        heights = [row.height for row in rows]  # type: ignore[attr-defined]
        assert rows[0].top == round(1.95 * INCH)  # type: ignore[attr-defined]
        assert abs((rows[-1].top + rows[-1].height) - round(6.86 * INCH)) <= ROW_TOLERANCE  # type: ignore[attr-defined]
        assert max(heights) - min(heights) <= ROW_TOLERANCE

        number_run = _run(_shape(slide, "item1_num"))
        text_run = _run(_shape(slide, "item1_text"))
        assert number_run.font.size.pt == theme.list.number_pt  # type: ignore[attr-defined]
        assert number_run.font.bold is True  # type: ignore[attr-defined]
        assert str(number_run.font.color.rgb) == theme.colors.accent.lstrip("#").upper()  # type: ignore[attr-defined]
        assert text_run.font.size.pt == theme.list.text_pt  # type: ignore[attr-defined]
        assert text_run.font.bold is False  # type: ignore[attr-defined]
        assert str(text_run.font.color.rgb) == theme.colors.ink.lstrip("#").upper()  # type: ignore[attr-defined]


def test_list_note_and_notes_follow_speaker_notes(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                {
                    "id": "s01",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Dengan Catatan",
                    "items": ["Satu"],
                    "note": "Catatan pembicara untuk daftar.",
                },
                {
                    "id": "s02",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Tanpa Catatan",
                    "items": ["Satu"],
                    "note": False,
                },
                {
                    "id": "s03",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Dengan Alias",
                    "items": ["Satu"],
                    "notes": "Catatan alias untuk daftar.",
                },
                {
                    "id": "s04",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Tanpa Alias",
                    "items": ["Satu"],
                    "notes": False,
                },
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"
    deck = load_deck(source)

    assert deck.slides[0].notes == "Catatan pembicara untuk daftar."
    assert deck.slides[1].notes is None
    assert deck.slides[2].notes == "Catatan alias untuk daftar."
    assert deck.slides[3].notes is None

    build_deck(source, output)
    verify_output(output, deck)

    presentation = Presentation(str(output))
    assert presentation.slides[0].notes_slide.notes_text_frame.text == (
        "Catatan pembicara untuk daftar."
    )
    assert presentation.slides[1].has_notes_slide is False
    assert presentation.slides[2].notes_slide.notes_text_frame.text == (
        "Catatan alias untuk daftar."
    )
    assert presentation.slides[3].has_notes_slide is False


def test_numbered_rows_support_math(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                _toc_slide(group1=["Rumus $x^2$", "Tanpa math"]),
                {
                    "id": "s02",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Math",
                    "items": ["Nilai $y$", "Butir biasa"],
                },
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    assert output.exists()


def test_toc_overflow_is_deck_fit_on_group_path(tmp_path: Path) -> None:
    label = " ".join(["kata"] * 120)
    source = _write(tmp_path, _deck([_toc_slide(group1=[label])]))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].group1[0]"
    assert "maksimum 3" in caught.value.message
    assert not output.exists()


def test_list_overflow_is_deck_fit_on_item_path(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                {
                    "id": "s01",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Meluap",
                    "items": [" ".join(["kata"] * 120), "Butir kedua"],
                }
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].items[0]"
    assert "maksimum 3" in caught.value.message
    assert not output.exists()


def test_toc_rejects_six_items_and_unknown_keys(tmp_path: Path) -> None:
    too_many = _write(
        tmp_path,
        _deck([_toc_slide(group1=[f"Butir {number}" for number in range(1, 7)])]),
    )
    _expect_error(too_many, DECK_SCHEMA, "slides[0].group1")

    foreign_area = _write(
        tmp_path,
        _deck([_toc_slide(group1=["Satu"], group2=["Dua"])]).replace(
            '"title": "Daftar Isi"',
            '"title": "Daftar Isi", "items": ["Salah"]',
        ),
    )
    _expect_error(foreign_area, DECK_UNKNOWN_KEY, "slides[0].items")


def test_list_rejects_zero_and_eight_items(tmp_path: Path) -> None:
    empty = {
        "id": "s01",
        "layout": "list",
        "kicker": "DAFTAR",
        "title": "Kosong",
        "items": [],
    }
    _expect_error(_write(tmp_path, _deck([empty])), DECK_SCHEMA, "slides[0].items")

    too_many = dict(empty, items=[f"Butir {number}" for number in range(1, 9)])
    _expect_error(_write(tmp_path, _deck([too_many])), DECK_SCHEMA, "slides[0].items")

    foreign_area = dict(empty, items=["Satu"], group1=["Salah"])
    _expect_error(_write(tmp_path, _deck([foreign_area])), DECK_UNKNOWN_KEY, "slides[0].group1")


def test_template_numbered_shapes_use_tokens_and_z_order() -> None:
    theme = resolve_theme("indigo")
    presentation = Presentation(str(TEMPLATE_DIR / "template-indigo.pptx"))
    assert len(presentation.slides) == len(LAYOUT_NAMES)

    toc = presentation.slides[LAYOUT_NAMES.index("toc")]
    names = [shape.name for shape in toc.shapes]
    for group in range(1, 4):
        surface = names.index(f"surface_group{group}")
        for row in range(1, 6):
            divider = names.index(f"decor_group{group}_div{row}")
            number = names.index(f"ph_group{group}_num{row}")
            text = names.index(f"ph_group{group}_text{row}")
            assert surface < divider < number < text
        assert _shape(toc, f"ph_group{group}_text1").text_frame.text == (  # type: ignore[attr-defined]
            f"Bagian {group}"
        )
    assert _shape(toc, "ph_group1_num1").text_frame.text == "1"  # type: ignore[attr-defined]
    assert _shape(toc, "ph_group3_num5").text_frame.text == "15"  # type: ignore[attr-defined]
    toc_number = _run(_shape(toc, "ph_group1_num1"))
    toc_label = _run(_shape(toc, "ph_group1_text1"))
    assert toc_number.font.size.pt == theme.toc.number_pt  # type: ignore[attr-defined]
    assert toc_number.font.bold is True  # type: ignore[attr-defined]
    assert str(toc_number.font.color.rgb) == theme.colors.accent.lstrip("#").upper()  # type: ignore[attr-defined]
    assert toc_label.font.size.pt == theme.toc.label_pt  # type: ignore[attr-defined]
    assert str(toc_label.font.color.rgb) == theme.colors.ink.lstrip("#").upper()  # type: ignore[attr-defined]
    divider = _shape(toc, "decor_group1_div1")
    assert divider.height == theme.toc.divider_emu  # type: ignore[attr-defined]
    assert str(divider.fill.fore_color.rgb) == theme.colors.border.lstrip("#").upper()  # type: ignore[attr-defined]

    listing = presentation.slides[LAYOUT_NAMES.index("list")]
    list_names = [shape.name for shape in listing.shapes]
    assert list_names[:3] == ["ph_kicker", "ph_title", "decor_item1_div"]
    for row in range(1, 8):
        divider = list_names.index(f"decor_item{row}_div")
        number = list_names.index(f"ph_item{row}_num")
        text = list_names.index(f"ph_item{row}_text")
        assert divider < number < text
    assert _shape(listing, "ph_item1_num").text_frame.text == "1"  # type: ignore[attr-defined]
    assert _shape(listing, "ph_item7_num").text_frame.text == "7"  # type: ignore[attr-defined]
    list_number = _run(_shape(listing, "ph_item1_num"))
    list_text = _run(_shape(listing, "ph_item1_text"))
    assert list_number.font.size.pt == theme.list.number_pt  # type: ignore[attr-defined]
    assert list_number.font.bold is True  # type: ignore[attr-defined]
    assert str(list_number.font.color.rgb) == theme.colors.accent.lstrip("#").upper()  # type: ignore[attr-defined]
    assert list_text.font.size.pt == theme.list.text_pt  # type: ignore[attr-defined]
    assert str(list_text.font.color.rgb) == theme.colors.ink.lstrip("#").upper()  # type: ignore[attr-defined]


def test_verifier_rejects_wrong_number_and_missing_divider(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        _deck(
            [
                _toc_slide(group1=["Satu", "Dua"]),
                {
                    "id": "s02",
                    "layout": "list",
                    "kicker": "DAFTAR",
                    "title": "Butir",
                    "items": ["Satu", "Dua"],
                },
            ]
        ),
    )
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)

    presentation = Presentation(str(output))
    _shape(presentation.slides[0], "group1_num2").text_frame.text = "9"  # type: ignore[attr-defined]
    divider = _shape(presentation.slides[1], "decor_item2_div")
    divider._element.getparent().remove(divider._element)  # type: ignore[attr-defined]
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(source))

    assert caught.value.code == DECK_OUTPUT
    assert "group1[1] nomor" in caught.value.message
    assert "kehilangan baris" in caught.value.message
    assert "decor_item2_div" in caught.value.message
