"""Tes build enam layout tambahan deck v2 dan binder gambar."""

import io
import json
import textwrap
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_FIT, DECK_INPUT, DECK_OUTPUT, DeckError
from autooffice.deck.quality import VISUAL_LAYOUTS
from autooffice.deck.render.build import build_deck
from autooffice.deck.verify.output import verify_output

NEW_LAYOUT_BODIES = {
    "prose": """\
    title: Prosa Uji
    body: "Paragraf pertama.\\n\\nParagraf kedua."
    note: Sumber prosa
    """,
    "image-full": """\
    title: Gambar Penuh
    image1: {source: assets/foto.png, alt: Foto suasana kegiatan}
    credit: "Foto: dokumentasi tim"
    """,
    "image-split": """\
    title: Gambar Samping
    body: Paragraf yang menjelaskan gambar di samping.
    image1: {source: assets/foto.png, alt: Foto suasana kegiatan}
    """,
    "chart-split": """\
    title: Grafik dan Teks
    chart1:
      kind: bar
      alt: Grafik tren uji
      categories: [Jan, Feb]
      series:
        - name: A
          values: [1, 2]
    text1: Teks pendamping grafik.
    note: Sumber grafik
    """,
    "comparison": """\
    title: Perbandingan
    left_heading: Sebelum
    left_points: [Butir kiri satu, Butir kiri dua]
    right_heading: Sesudah
    right_points: [Butir kanan satu, Butir kanan dua]
    note: Sumber perbandingan
    """,
    "matrix": """\
    title: Matriks
    q1: {heading: Kekuatan internal, text: Modal internal yang kuat}
    q2: {heading: Peluang pasar, text: Permintaan eksternal meningkat}
    q3: {heading: Kelemahan proses, text: Kapasitas internal terbatas}
    q4: {heading: Ancaman regulasi, text: Aturan eksternal berubah}
    note: Sumber matriks
    """,
}

EXPECTED_TEXTS = {
    "prose": {
        "title": "Prosa Uji",
        "body": "Paragraf pertama.\n\nParagraf kedua.",
    },
    "image-full": {
        "title": "Gambar Penuh",
        "credit": "Foto: dokumentasi tim",
    },
    "image-split": {
        "title": "Gambar Samping",
        "body": "Paragraf yang menjelaskan gambar di samping.",
    },
    "chart-split": {
        "title": "Grafik dan Teks",
        "text1": "Teks pendamping grafik.",
    },
    "comparison": {
        "title": "Perbandingan",
        "left_heading": "Sebelum",
        "left_points": "Butir kiri satu\nButir kiri dua",
        "right_heading": "Sesudah",
        "right_points": "Butir kanan satu\nButir kanan dua",
    },
    "matrix": {
        "title": "Matriks",
        "q1_heading": "Kekuatan internal",
        "q2_heading": "Peluang pasar",
        "q3_heading": "Kelemahan proses",
        "q4_heading": "Ancaman regulasi",
        "q1_text": "Modal internal yang kuat",
        "q2_text": "Permintaan eksternal meningkat",
        "q3_text": "Kapasitas internal terbatas",
        "q4_text": "Aturan eksternal berubah",
    },
}

EXPECTED_NOTES = {
    "prose": "Sumber prosa",
    "chart-split": "Sumber grafik",
    "comparison": "Sumber perbandingan",
    "matrix": "Sumber matriks",
}

VISUAL_SLIDE = """\
  - id: s99
    layout: table
    kicker: DATA
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
"""


def _deck_text(layout: str, body: str, *, slide_id: str = "s01") -> str:
    """Susun satu deck minimal dari layout dan field contoh."""
    text = textwrap.dedent(body).strip()
    if layout != "cover" and "kicker:" not in text:
        text = f"kicker: KONTEKS\n{text}"
    fields = f"layout: {layout}\n{text}"
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Deck Uji\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n"
        f"  - id: {slide_id}\n"
        f"{textwrap.indent(fields, '    ')}\n"
    )


def _write_deck(root: Path, layout: str) -> Path:
    """Tulis deck satu layout, tabel visual bila perlu, dan gambar uji."""
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    stream = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(stream, format="PNG")
    (assets / "foto.png").write_bytes(stream.getvalue())
    text = _deck_text(layout, NEW_LAYOUT_BODIES[layout])
    if layout not in VISUAL_LAYOUTS:
        text += VISUAL_SLIDE
    source = root / "deck.yaml"
    source.write_text(text, encoding="utf-8")
    return source


def _write_image_split_body(root: Path, payload: dict[str, object]) -> Path:
    """Tulis deck image-split dengan payload body yang diberikan."""
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    stream = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(stream, format="PNG")
    (assets / "foto.png").write_bytes(stream.getvalue())
    body = json.dumps(payload, ensure_ascii=False)
    source = root / "deck.yaml"
    source.write_text(
        _deck_text(
            "image-split",
            f"title: Gambar Samping\nbody: {body}\nimage1: {{source: assets/foto.png, alt: Foto}}",
        ),
        encoding="utf-8",
    )
    return source


def _shape(slide: object, name: str) -> object:
    """Cari shape berdasarkan nama."""
    return next(shape for shape in slide.shapes if shape.name == name)  # type: ignore[attr-defined]


def _shape_text(slide: object, name: str) -> str:
    """Teks satu shape berdasarkan nama."""
    return _shape(slide, name).text_frame.text  # type: ignore[attr-defined]


def _picture(slide: object) -> object:
    """Ambil satu-satunya picture pada slide."""
    pictures = [
        shape
        for shape in slide.shapes  # type: ignore[attr-defined]
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]
    assert len(pictures) == 1
    return pictures[0]


@pytest.mark.parametrize("layout", tuple(NEW_LAYOUT_BODIES))
def test_new_layout_builds_and_verifies(tmp_path: Path, layout: str) -> None:
    source = _write_deck(tmp_path, layout)
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    presentation = Presentation(str(output))
    slide = presentation.slides[0]
    for name, expected in EXPECTED_TEXTS[layout].items():
        assert _shape_text(slide, name) == expected
    expected_note = EXPECTED_NOTES.get(layout)
    if expected_note is None:
        assert slide.has_notes_slide is False
    else:
        assert slide.notes_slide.notes_text_frame.text == expected_note


@pytest.mark.parametrize(
    ("suffix", "image_format"),
    [("png", "PNG"), ("jpg", "JPEG"), ("jpeg", "JPEG")],
)
def test_image_sources_support_all_declared_formats(
    tmp_path: Path,
    suffix: str,
    image_format: str,
) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    path = assets / f"foto.{suffix}"
    stream = io.BytesIO()
    Image.new("RGB", (320, 180), "white").save(stream, format=image_format)
    path.write_bytes(stream.getvalue())
    alt = f"Foto format {suffix}"
    body = f"title: Gambar\nimage1: {{source: assets/foto.{suffix}, alt: {alt}}}"
    source = tmp_path / "deck.yaml"
    source.write_text(_deck_text("image-full", body), encoding="utf-8")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)
    verify_output(output, load_deck(source))

    picture = _picture(Presentation(str(output)).slides[0])
    assert picture._element.nvPicPr.cNvPr.get("descr") == alt


def test_image_picture_is_contained_and_alt_is_exact(tmp_path: Path) -> None:
    source = _write_deck(tmp_path, "image-full")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    presentation = Presentation(str(output))
    picture = _picture(presentation.slides[0])
    template = Presentation(
        str(
            Path(__file__).resolve().parents[2]
            / "src"
            / "autooffice"
            / "deck"
            / "data"
            / "templates"
            / "template-indigo.pptx"
        )
    )
    placeholder = next(
        shape for slide in template.slides for shape in slide.shapes if shape.name == "ph_image1"
    )
    image_ratio = 400 / 200
    if image_ratio >= placeholder.width / placeholder.height:
        expected_width = placeholder.width
        expected_height = round(placeholder.width * 200 / 400)
    else:
        expected_height = placeholder.height
        expected_width = round(placeholder.height * 400 / 200)
    expected_left = placeholder.left + (placeholder.width - expected_width) // 2
    expected_top = placeholder.top

    assert picture.width <= placeholder.width
    assert picture.height <= placeholder.height
    assert abs(picture.width - expected_width) <= 1
    assert abs(picture.height - expected_height) <= 1
    assert abs(picture.left - expected_left) <= 1
    assert abs(picture.top - expected_top) <= 1
    assert abs(picture.width - picture.height * image_ratio) <= 1
    assert picture._element.nvPicPr.cNvPr.get("descr") == "Foto suasana kegiatan"


def test_image_split_top_aligns_picture_with_body_card(tmp_path: Path) -> None:
    source = _write_deck(tmp_path, "image-split")
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    slide = Presentation(str(output)).slides[0]
    picture = _picture(slide)
    surface = _shape(slide, "surface_body")
    body = _shape(slide, "body")
    template = Presentation(
        str(
            Path(__file__).resolve().parents[2]
            / "src"
            / "autooffice"
            / "deck"
            / "data"
            / "templates"
            / "template-indigo.pptx"
        )
    )
    placeholder = next(
        shape
        for item in template.slides
        for shape in item.shapes
        if shape.name == "ph_image1" and shape.left > 6_000_000
    )

    assert abs(picture.top - body.top) <= round(0.02 * 914400)
    assert abs(body.top - surface.top) <= 1
    assert body.text_frame.margin_top > 0
    assert picture.left >= placeholder.left
    assert abs(picture.top - placeholder.top) <= 1
    assert picture.left + picture.width <= placeholder.left + placeholder.width + 1
    assert picture.top + picture.height <= placeholder.top + placeholder.height + 1
    assert abs(picture.width - picture.height * (400 / 200)) <= 1


@pytest.mark.parametrize(("kind", "lines"), [("code", 20), ("quote", 15)])
def test_image_split_body_capacity_excludes_top_padding(
    tmp_path: Path,
    kind: str,
    lines: int,
) -> None:
    payload = {"kind": kind, "text": "\n".join(["kata"] * lines)}
    source = _write_image_split_body(tmp_path, payload)
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_FIT
    assert caught.value.path == "slides[0].body"
    assert "tersedia 317.5 pt" in caught.value.message
    assert not output.exists()


@pytest.mark.parametrize(("kind", "lines"), [("code", 19), ("quote", 14)])
def test_image_split_body_capacity_accepts_text_that_fits(
    tmp_path: Path,
    kind: str,
    lines: int,
) -> None:
    payload = {"kind": kind, "text": "\n".join(["kata"] * lines)}
    source = _write_image_split_body(tmp_path, payload)
    output = tmp_path / "out" / "deck.pptx"

    build_deck(source, output)

    assert output.exists()


def test_missing_image_source_fails_with_deck_input(tmp_path: Path) -> None:
    source = tmp_path / "deck.yaml"
    body = "title: Gambar\nimage1: {source: assets/hilang.png, alt: Foto hilang}"
    source.write_text(_deck_text("image-full", body), encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        build_deck(source, tmp_path / "out" / "deck.pptx")

    assert caught.value.code == DECK_INPUT
    assert caught.value.path == str(source)
    assert "slide 's01', block 'image1' (image)" in caught.value.message
    assert "aset tidak ditemukan" in caught.value.message
    assert "assets/hilang.png" in caught.value.message


def test_verify_output_requires_exact_image_alt(tmp_path: Path) -> None:
    source = _write_deck(tmp_path, "image-full")
    output = tmp_path / "out" / "deck.pptx"
    build_deck(source, output)
    deck = load_deck(source)
    presentation = Presentation(str(output))
    picture = _picture(presentation.slides[0])
    picture._element.nvPicPr.cNvPr.set("descr", "Foto lain")
    presentation.save(str(output))

    with pytest.raises(DeckError) as caught:
        verify_output(output, deck)

    assert caught.value.code == DECK_OUTPUT
    assert "Foto suasana kegiatan" in caught.value.message
    assert "Foto lain" in caught.value.message


def _combined_deck() -> str:
    """Susun fixture yang memuat seluruh enam layout tambahan."""
    slides: list[str] = []
    for index, (layout, body) in enumerate(NEW_LAYOUT_BODIES.items(), start=1):
        slides.append(_deck_text(layout, body, slide_id=f"s{index:02d}").split("slides:\n", 1)[1])
    return (
        "schema: autooffice.deck/v2\n"
        "meta:\n"
        "  title: Deck Enam Layout\n"
        "  author: Penulis\n"
        "theme:\n"
        "  name: indigo\n"
        "slides:\n" + "".join(slides)
    )


def test_new_layouts_build_is_byte_identical(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    stream = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(stream, format="PNG")
    (assets / "foto.png").write_bytes(stream.getvalue())
    source = tmp_path / "deck.yaml"
    source.write_text(_combined_deck(), encoding="utf-8")

    first = build_deck(source, tmp_path / "first" / "deck.pptx")
    second = build_deck(source, tmp_path / "second" / "deck.pptx")

    assert first.output.read_bytes() == second.output.read_bytes()
    assert first.output_sha256 == second.output_sha256
    first_manifest = json.loads(first.manifest.read_text(encoding="utf-8"))
    second_manifest = json.loads(second.manifest.read_text(encoding="utf-8"))
    first_manifest.pop("duration_ms")
    second_manifest.pop("duration_ms")
    assert first_manifest == second_manifest
