"""Tes layout cards-2 dan image-split-cards."""

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from pptx import Presentation
from pptx.oxml.ns import qn

from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FIT, DECK_OUTPUT, DECK_SCHEMA, DECK_UNKNOWN_KEY, DeckError
from autooffice.deck.render.build import build_deck
from autooffice.deck.template.contract import LAYOUT_NAMES
from autooffice.deck.verify.output import verify_output
from autooffice.design.theme import Theme, resolve_theme
from autooffice.media.validate import image_dimensions

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = ROOT / "src" / "autooffice" / "deck" / "data" / "templates"
ASSET = ROOT / "examples" / "demo-deck" / "assets" / "workspace.jpg"

CARDS_2 = [
    {
        "kicker": "KELEBIHAN",
        "title": "Data lapangan",
        "body": "Data sebelum-sesudah, angka operasional jelas, penerapan scanner/SAP nyata.",
    },
    {
        "kicker": "KEKURANGAN",
        "title": "Satu perusahaan",
        "bullets": [
            "Tanpa pembanding dan tanpa uji statistik.",
            "Angka tidak konsisten: 265 vs 269 dan 69% vs 70%.",
            "Biaya tidak dihitung; periode pengamatan pendek.",
        ],
    },
]
SPLIT_CARDS = [
    CARDS_2[0],
    {
        "kicker": "RETENSI DATA",
        "title": "Agregat non-identitas",
        "bullets": [
            "Data agregat tanpa identitas.",
            "Retensi mengikuti kebijakan arsip.",
        ],
    },
]


def _slide(cards: list[dict[str, object]], *, layout: str = "cards-2") -> dict[str, object]:
    slide: dict[str, object] = {
        "id": "s01",
        "layout": layout,
        "kicker": "EVALUASI",
        "title": "Kelebihan dan Kekurangan",
        "cards": cards,
        "note": "Status: paper konferensi Scopus Q3.",
    }
    if layout == "image-split-cards":
        slide["image1"] = {
            "source": "assets/workspace.jpg",
            "alt": "Meja kerja dengan laptop dan buku catatan",
        }
    return slide


def _write(tmp_path: Path, text: str) -> Path:
    (tmp_path / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ASSET, tmp_path / "assets" / "workspace.jpg")
    path = tmp_path / "deck.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _deck(
    cards: list[dict[str, object]],
    *,
    layout: str = "cards-2",
    note: str | None = "Status: paper konferensi Scopus Q3.",
) -> str:
    slide = _slide(cards, layout=layout)
    if note is None:
        del slide["note"]
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Kartu Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        f"  - {json.dumps(slide, ensure_ascii=False)}\n"
    )


def _shape(slide: object, name: str) -> object:
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _text(slide: object, name: str) -> str:
    return _shape(slide, name).text_frame.text  # type: ignore[attr-defined]


def _expect_deck_error(path: Path, code: str, field_path: str) -> DeckError:
    with pytest.raises(DeckError) as caught:
        load_deck(path)
    assert caught.value.code == code
    assert caught.value.path == field_path
    return caught.value


def test_cards2_builds_two_cards_with_body_and_bullets(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    names = {shape.name for shape in slide.shapes}
    for index in range(1, 3):
        assert f"surface_card{index}" in names
        assert f"card{index}_title" in names
        assert not any(name.startswith(f"decor_card{index}") for name in names)
    assert "card1_body" in names
    assert "card1_bullets" not in names
    assert "card2_body" not in names
    assert "card2_bullets" in names
    assert _text(slide, "card1_body") == CARDS_2[0]["body"]
    assert _text(slide, "card2_bullets") == "\n".join(CARDS_2[1]["bullets"])  # type: ignore[arg-type]
    assert "note" not in names
    assert "surface_note" not in names
    assert slide.notes_slide.notes_text_frame.text == "Status: paper konferensi Scopus Q3."


def test_cards2_bullets_use_bullet_char(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)

    shape = _shape(Presentation(str(output)).slides[0], "card2_bullets")
    for paragraph in shape.text_frame.paragraphs:  # type: ignore[attr-defined]
        properties = paragraph._p.pPr
        bullet = properties.find(qn("a:buChar")) if properties is not None else None
        assert bullet is not None
        assert bullet.get("char") == "\u2022"


def test_cards2_can_combine_body_bullets_and_metric(tmp_path: Path) -> None:
    cards = [
        {
            "kicker": "KELEBIHAN",
            "title": "Data lapangan",
            "body": "Data sebelum-sesudah.",
            "bullets": ["Angka operasional jelas.", "Penerapan scanner nyata."],
            "metric": "265",
            "metric_label": "Temuan",
            "source": "Laporan internal",
        },
        {"title": "Kartu dua", "body": "Isi kartu dua."},
    ]
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    assert _text(slide, "card1_body") == "Data sebelum-sesudah."
    assert _text(slide, "card1_bullets") == "Angka operasional jelas.\nPenerapan scanner nyata."
    assert _text(slide, "card1_metric") == "265"
    assert _text(slide, "card1_metric_label") == "Temuan"
    assert _text(slide, "card1_source") == "Laporan internal"


def test_cards2_minimal_hides_optional_shapes(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": "Isi kartu satu."},
        {"title": "Kartu dua", "bullets": ["Butir dua."]},
    ]
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    names = {shape.name for shape in slide.shapes}
    assert "card1_body" in names
    assert "card1_bullets" not in names
    assert "card2_body" not in names
    assert "card2_bullets" in names
    for index in range(1, 3):
        for optional in ("kicker", "metric", "metric_label", "source"):
            assert f"card{index}_{optional}" not in names


@pytest.mark.parametrize("count", [1, 3])
def test_cards2_requires_exactly_two_items(tmp_path: Path, count: int) -> None:
    cards = [{"title": f"Kartu {index}", "body": "Isi."} for index in range(count)]
    source = _write(tmp_path, _deck(cards))

    error = _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards")

    assert "tepat 2 kartu" in str(error)


def test_card_requires_title(tmp_path: Path) -> None:
    cards = [{"body": "Isi tanpa judul."}, {"title": "Kartu dua", "body": "Isi."}]
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].title")


def test_card_requires_body_or_bullets(tmp_path: Path) -> None:
    cards = [{"title": "Kartu satu"}, {"title": "Kartu dua", "body": "Isi."}]
    source = _write(tmp_path, _deck(cards))

    error = _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].body")

    assert "minimal satu dari body atau bullets" in str(error)


def test_card_bullets_reject_more_than_six(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "bullets": [f"Butir {index}" for index in range(7)]},
        {"title": "Kartu dua", "body": "Isi."},
    ]
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].bullets")


def test_card_bullets_reject_empty_list(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "bullets": []},
        {"title": "Kartu dua", "body": "Isi."},
    ]
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].bullets")


@pytest.mark.parametrize("newline", ["\n", "\r", "\r\n"])
def test_card_bullets_reject_internal_newline(tmp_path: Path, newline: str) -> None:
    cards = [
        {"title": "Kartu satu", "bullets": [f"Baris pertama{newline}baris kedua"]},
        {"title": "Kartu dua", "body": "Isi."},
    ]
    source = _write(tmp_path, _deck(cards))

    error = _expect_deck_error(
        source,
        DECK_SCHEMA,
        "slides[0].cards[0].bullets[0]",
    )

    assert "satu baris" in str(error)


def test_cards3_rejects_bullets_field(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": "Isi.", "bullets": ["Butir."]},
        {"title": "Kartu dua", "body": "Isi."},
        {"title": "Kartu tiga", "body": "Isi."},
    ]
    source = _write(tmp_path, _deck(cards, layout="cards-3"))

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].cards[0].bullets")


def test_card_rejects_unknown_item_key(tmp_path: Path) -> None:
    cards = [dict(card) for card in CARDS_2]
    cards[0]["badge"] = "Q3"
    source = _write(tmp_path, _deck(cards))

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].cards[0].badge")


def test_cards_are_rejected_on_other_layout(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2, layout="content"))

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].cards")


def test_cards2_body_overflow_is_deck_fit(tmp_path: Path) -> None:
    cards = [dict(card) for card in CARDS_2]
    cards[0]["body"] = " ".join(["Kata"] * 300)
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].body"
    assert "meluap setelah wrap" in str(caught.value)


def test_cards2_bullets_overflow_is_deck_fit(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "bullets": [" ".join(["Kata"] * 60)] * 6},
        {"title": "Kartu dua", "body": "Isi."},
    ]
    source = _write(tmp_path, _deck(cards))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].bullets"
    assert "meluap setelah wrap" in str(caught.value)


@pytest.mark.parametrize("layout", ["cards-3", "cards-2", "image-split-cards"])
def test_card_title_must_fit_one_line(tmp_path: Path, layout: str) -> None:
    count = 3 if layout == "cards-3" else 2
    title = "Judul kartu yang sangat panjang dan membungkus ke baris kedua"
    cards = [{"title": title, "body": "Isi."} for _ in range(count)]
    source = _write(tmp_path, _deck(cards, layout=layout))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].title"
    assert "maksimal satu baris" in str(caught.value)


def _body_lines(count: int) -> str:
    """Body dengan jumlah baris eksplisit yang masing-masing muat satu baris."""
    return "\n".join(f"Baris data {index}" for index in range(1, count + 1))


def test_image_split_cards_body_overflow_is_deck_fit(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": " ".join(["Kata"] * 120)},
        SPLIT_CARDS[1],
    ]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].body"


def test_image_split_cards_body_seven_lines_fit(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": _body_lines(7)},
        SPLIT_CARDS[1],
    ]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    assert _text(Presentation(str(output)).slides[0], "card1_body") == _body_lines(7)


def test_split_cards_body_capacity_is_seven_lines() -> None:
    """Kapasitas body = 7 baris; baris kedelapan melewati tinggi token.

    Tinggi token 1,55 in sama dengan 111,6 pt; tujuh baris 14 pt x 1,08
    memakai 105,84 pt dan delapan baris memakai 120,96 pt.
    """
    theme = resolve_theme("indigo")
    height_pt = theme.split_cards.body.height_emu / 12700
    line_pt = theme.cards.typography.body_pt * theme.typography.line_height

    assert height_pt == pytest.approx(111.6)
    assert 7 * line_pt == pytest.approx(105.84)
    assert 7 * line_pt <= height_pt
    assert 8 * line_pt > height_pt


def test_image_split_cards_body_eight_lines_is_deck_fit(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": _body_lines(8)},
        SPLIT_CARDS[1],
    ]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[0].body"
    assert "tersedia 111.6 pt" in str(caught.value)


def test_image_split_cards_bullets_five_lines_fit(tmp_path: Path) -> None:
    bullets = [
        "Data agregat tanpa identitas.",
        "Retensi mengikuti kebijakan arsip.",
        "Tanpa pembanding statistik.",
        "Periode pengamatan pendek.",
        "Satu perusahaan tanpa pembanding.",
    ]
    cards = [{"title": "Kartu satu", "body": "Isi."}, {"title": "Kartu dua", "bullets": bullets}]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    assert _text(Presentation(str(output)).slides[0], "card2_bullets") == "\n".join(bullets)


def test_image_split_cards_bullets_overflow_is_deck_fit(tmp_path: Path) -> None:
    cards = [
        {"title": "Kartu satu", "body": "Isi."},
        {
            "title": "Kartu dua",
            "bullets": [" ".join(["Kata"] * 15) for _ in range(6)],
        },
    ]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].cards[1].bullets"


def test_image_split_cards_rejects_body_and_bullets_together(tmp_path: Path) -> None:
    cards = [
        {
            "title": "Kartu satu",
            "body": "Isi singkat.",
            "bullets": ["Butir pertama."],
        },
        {"title": "Kartu dua", "body": "Isi kartu dua."},
    ]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))

    error = _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards[0].bullets")

    assert "satu area" in str(error)
    assert "tidak keduanya" in str(error)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("metric", "265"),
        ("metric_label", "Temuan"),
        ("source", "Laporan internal"),
    ],
)
def test_image_split_cards_rejects_metric_and_source(
    tmp_path: Path,
    field: str,
    value: str,
) -> None:
    card: dict[str, object] = {"title": "Kartu satu", "body": "Isi singkat."}
    card[field] = value
    cards = [card, {"title": "Kartu dua", "body": "Isi kartu dua."}]
    source = _write(tmp_path, _deck(cards, layout="image-split-cards"))

    error = _expect_deck_error(
        source,
        DECK_UNKNOWN_KEY,
        f"slides[0].cards[0].{field}",
    )

    assert field in str(error)


def test_cards2_verifier_rejects_wrong_card_count(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    deck = load_deck(source)
    one_card = replace(deck, slides=(replace(deck.slides[0], cards=deck.slides[0].cards[:1]),))

    with pytest.raises(DeckError) as caught:
        verify_output(output, one_card)

    assert caught.value.code == DECK_OUTPUT
    assert "memuat 1 kartu, wajib 2" in str(caught.value)


def test_cards2_verifier_rejects_missing_bullets_shape(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "card2_bullets")
    shape._element.getparent().remove(shape._element)  # type: ignore[attr-defined]
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(source))

    assert caught.value.code == DECK_OUTPUT
    assert "kehilangan teks bullets" in str(caught.value)


def test_cards2_verifier_rejects_missing_bullet_char(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2))
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    presentation = Presentation(str(output))
    shape = _shape(presentation.slides[0], "card2_bullets")
    for paragraph in shape.text_frame.paragraphs:  # type: ignore[attr-defined]
        bullet = paragraph._p.pPr.find(qn("a:buChar"))
        assert bullet is not None
        bullet.getparent().remove(bullet)
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(source))

    assert caught.value.code == DECK_OUTPUT
    assert "tidak memakai bullet char" in str(caught.value)


def test_image_split_cards_builds_image_and_two_cards(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(SPLIT_CARDS, layout="image-split-cards"))
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    slide = Presentation(str(output)).slides[0]
    ordered = [shape.name for shape in slide.shapes]
    names = set(ordered)
    assert {"surface_card1", "surface_card2", "card1_body", "card2_bullets"} <= names
    assert "image1" in names
    picture = _shape(slide, "image1")
    assert picture._element.nvPicPr.cNvPr.get("descr") == (  # type: ignore[attr-defined]
        "Meja kerja dengan laptop dan buku catatan"
    )
    inch = 914400
    image_width, image_height = image_dimensions(ASSET)
    assert picture.top == round(1.95 * inch)  # type: ignore[attr-defined]
    assert picture.left >= round(0.9 * inch)  # type: ignore[attr-defined]
    assert picture.width <= round(5.2 * inch)  # type: ignore[attr-defined]
    assert picture.height <= round(4.91 * inch)  # type: ignore[attr-defined]
    assert picture.width / picture.height == pytest.approx(  # type: ignore[attr-defined]
        image_width / image_height,
        rel=0.01,
    )
    for index in range(1, 3):
        surface_index = ordered.index(f"surface_card{index}")
        assert surface_index < ordered.index(f"card{index}_kicker")
        assert surface_index < ordered.index(f"card{index}_title")
    assert "note" not in names
    assert "surface_note" not in names
    assert slide.notes_slide.notes_text_frame.text == "Status: paper konferensi Scopus Q3."


def test_image_split_cards_requires_image_and_two_cards(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck(CARDS_2, layout="image-split-cards"))
    text = source.read_text(encoding="utf-8")
    text = text.replace('"image1": {', '"image_hilang": {')
    source.write_text(text, encoding="utf-8")

    _expect_deck_error(source, DECK_UNKNOWN_KEY, "slides[0].image_hilang")


def test_image_split_cards_requires_image1(tmp_path: Path) -> None:
    slide = _slide(SPLIT_CARDS, layout="image-split-cards")
    del slide["image1"]
    text = (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Kartu Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        f"  - {json.dumps(slide, ensure_ascii=False)}\n"
    )
    source = _write(tmp_path, text)

    _expect_deck_error(source, DECK_SCHEMA, "slides[0].image1")


def test_image_split_cards_requires_exactly_two_cards(tmp_path: Path) -> None:
    source = _write(tmp_path, _deck([CARDS_2[0]], layout="image-split-cards"))

    error = _expect_deck_error(source, DECK_SCHEMA, "slides[0].cards")

    assert "tepat 2 kartu" in str(error)


def test_image_split_cards_template_geometry_and_shapes() -> None:
    theme = resolve_theme("indigo")
    presentation = Presentation(str(TEMPLATE_DIR / "template-indigo.pptx"))
    slide = presentation.slides[LAYOUT_NAMES.index("image-split-cards")]
    names = [shape.name for shape in slide.shapes]
    inch = 914400

    assert names[:2] == ["ph_kicker", "ph_title"]
    image = _shape(slide, "ph_image1")
    assert (image.left, image.top, image.width, image.height) == (  # type: ignore[attr-defined]
        round(0.9 * inch),
        round(1.95 * inch),
        round(5.2 * inch),
        round(4.91 * inch),
    )
    for index, (top, height) in enumerate(((1.95, 2.35), (4.51, 2.35)), start=1):
        surface = _shape(slide, f"surface_card{index}")
        assert (surface.left, surface.top, surface.width, surface.height) == (  # type: ignore[attr-defined]
            round(6.45 * inch),
            round(top * inch),
            round(5.98 * inch),
            round(height * inch),
        )
        assert str(surface.fill.fore_color.rgb) == theme.card.fill.lstrip("#")  # type: ignore[attr-defined]
        assert str(surface.line.color.rgb) == theme.colors.border.lstrip("#")  # type: ignore[attr-defined]
        assert surface.line.width == theme.card.border_emu  # type: ignore[attr-defined]
        assert surface.adjustments[0] == theme.card.radius_ratio  # type: ignore[attr-defined]
        for role in ("kicker", "title", "body", "bullets"):
            assert f"ph_card{index}_{role}" in names
        for removed in ("metric", "metric_label", "source"):
            assert f"ph_card{index}_{removed}" not in names
        assert f"decor_card{index}" not in names
        _assert_split_card_text_rects(slide, surface, theme, index)


def _assert_split_card_text_rects(
    slide: Any,
    surface: Any,
    theme: Theme,
    index: int,
) -> None:
    """Rect teks kartu image-split-cards sama dengan token dan di dalam kartu."""
    text_left = surface.left + theme.card.padding_x_emu
    text_width = surface.width - 2 * theme.card.padding_x_emu
    card_bottom = surface.top + surface.height
    rects: dict[str, tuple[int, int, int, int]] = {}
    for role in ("kicker", "title", "body", "bullets"):
        geometry = getattr(theme.split_cards, role)
        shape = _shape(slide, f"ph_card{index}_{role}")
        rect = (shape.left, shape.top, shape.width, shape.height)
        assert rect == (
            text_left + geometry.left_emu,
            surface.top + geometry.top_emu,
            geometry.width_emu or text_width - geometry.left_emu,
            geometry.height_emu,
        ), role
        assert shape.left >= surface.left
        assert shape.left + shape.width <= surface.left + surface.width
        assert shape.top >= surface.top
        assert shape.top + shape.height <= card_bottom
        rects[role] = rect
    assert rects["body"] == rects["bullets"]
    assert rects["body"][1] + rects["body"][3] == surface.top + round(2.10 * 914400)
    assert (
        rects["body"][1] + rects["body"][3] + theme.card.padding_y_emu
        == surface.top + surface.height
    )


def test_cards2_template_geometry_and_no_strip() -> None:
    presentation = Presentation(str(TEMPLATE_DIR / "template-indigo.pptx"))
    slide = presentation.slides[LAYOUT_NAMES.index("cards-2")]
    names = [shape.name for shape in slide.shapes]
    inch = 914400

    for index, left in enumerate((0.9, 6.83), start=1):
        surface = _shape(slide, f"surface_card{index}")
        assert (surface.left, surface.top, surface.width, surface.height) == (  # type: ignore[attr-defined]
            round(left * inch),
            round(1.95 * inch),
            round(5.60 * inch),
            round(4.91 * inch),
        )
        assert not any(name.startswith(f"decor_card{index}") for name in names)
        assert f"ph_card{index}_bullets" in names
    assert not any(name.startswith("decor_card") for name in names)
