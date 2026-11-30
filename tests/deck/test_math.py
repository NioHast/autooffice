"""Tes math OMML pada deck PPTX: parsing, konversi, injeksi, dan build."""

import json
import zipfile
from collections.abc import Sequence
from pathlib import Path
from subprocess import CompletedProcess

import pytest
from lxml import etree
from pptx import Presentation

import autooffice.deck.math.omml as omml_module
import autooffice.deck.render.build as build_module
from autooffice.deck.config.loader import load_deck
from autooffice.deck.errors import DECK_OUTPUT, DECK_RENDER, DECK_SCHEMA, DeckError
from autooffice.deck.math.omml import PandocOmml, omml_cache_dir
from autooffice.deck.math.package import inject_math
from autooffice.deck.math.plan import math_shapes
from autooffice.deck.math.text import Segment, split_math
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR
from autooffice.deck.render.build import build_deck
from autooffice.deck.verify.output import verify_output

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"

A14_M = f"{{{A14_NS}}}m"
M_OMATH = f"{{{M_NS}}}oMath"
M_OMATH_PARA = f"{{{M_NS}}}oMathPara"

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


def _content_deck(
    *,
    title: str = "Judul",
    note: str | None = None,
    points: Sequence[str] = ("Satu",),
) -> str:
    """Susun YAML satu slide content dengan nilai aman untuk YAML."""
    lines = [
        "schema: autooffice.deck/v2",
        "meta:",
        "  title: Math",
        "  author: Penulis",
        "theme:",
        "  name: indigo",
        "slides:",
        "  - id: s01",
        "    layout: content",
        "    kicker: KONTEKS",
        f"    title: {json.dumps(title, ensure_ascii=False)}",
    ]
    if note is not None:
        lines.append(f"    note: {json.dumps(note, ensure_ascii=False)}")
    lines.append(f"    points: {json.dumps(list(points), ensure_ascii=False)}")
    return "\n".join(lines) + "\n" + VISUAL_SLIDE


def _build(tmp_path: Path, yaml_text: str) -> Path:
    """Tulis deck lalu bangun PPTX."""
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(yaml_text, encoding="utf-8")
    return build_deck(source, tmp_path / "out" / "deck.pptx").output


def _slide_root(path: Path) -> etree._Element:
    """Parse part slide pertama pada PPTX."""
    with zipfile.ZipFile(path) as archive:
        names = sorted(
            name
            for name in archive.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        )
        assert names
        return etree.fromstring(archive.read(names[0]))


def _shape(root: etree._Element, name: str) -> etree._Element:
    """Cari shape berdasarkan nama pada XML slide."""
    for shape in root.iter(f"{{{P_NS}}}sp"):
        element = shape.find(f"{{{P_NS}}}nvSpPr/{{{P_NS}}}cNvPr")
        if element is not None and element.get("name") == name:
            return shape
    raise AssertionError(f"shape {name!r} tidak ditemukan")


def _shape_text(shape: etree._Element) -> str:
    """Gabungkan teks a:t pada satu shape."""
    return "".join(element.text or "" for element in shape.iter(f"{{{A_NS}}}t"))


def _math_elements(shape: etree._Element) -> list[etree._Element]:
    """Kumpulkan elemen a14:m pada shape."""
    return list(shape.iter(A14_M))


def _failing_runner(
    command: Sequence[str],
    data: bytes,
    timeout: float,
) -> CompletedProcess[bytes]:
    """Runner Pandoc palsu yang selalu gagal."""
    del data, timeout
    return CompletedProcess(list(command), 1, stdout=b"", stderr=b"pandoc rusak")


def test_split_math_parses_inline_display_and_escape() -> None:
    assert split_math("Nilai $E=mc^2$ benar") == (
        Segment("text", "Nilai "),
        Segment("inline", "E=mc^2"),
        Segment("text", " benar"),
    )
    assert split_math("$$\\int_0^1 x^2 dx$$") == (Segment("display", "\\int_0^1 x^2 dx"),)
    assert split_math("$a$ dan $b$") == (
        Segment("inline", "a"),
        Segment("text", " dan "),
        Segment("inline", "b"),
    )
    assert split_math(r"Harga \$5") == (Segment("text", "Harga $5"),)
    assert split_math("") == (Segment("text", ""),)


def test_split_math_rejects_unpaired_dollar_with_path() -> None:
    with pytest.raises(DeckError) as caught:
        split_math("Nilai $x", path="slides[0].title")

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].title"

    with pytest.raises(DeckError) as caught_display:
        split_math("$$x$", path="slides[0].note")

    assert caught_display.value.code == DECK_SCHEMA
    assert caught_display.value.path == "slides[0].note"


@pytest.mark.integration
def test_inline_math_builds_omml_without_delimiters(tmp_path: Path) -> None:
    output = _build(
        tmp_path,
        _content_deck(title="Rumus $E=mc^2$ fisika"),
    )

    shape = _shape(_slide_root(output), "title")
    elements = _math_elements(shape)

    assert len(elements) == 1
    assert elements[0].find(f".//{M_OMATH}") is not None
    assert elements[0].find(f".//{M_OMATH_PARA}") is None
    assert _shape_text(shape) == "Rumus  fisika"
    assert "$" not in _shape_text(shape)
    paragraph = shape.find(f".//{{{A_NS}}}p")
    assert paragraph is not None
    assert paragraph.find(f"{{{A_NS}}}pPr") is not None
    assert paragraph.find(f"{{{A_NS}}}r/{{{A_NS}}}rPr") is not None


@pytest.mark.integration
def test_display_math_builds_omathpara(tmp_path: Path) -> None:
    output = _build(
        tmp_path,
        _content_deck(points=("$$\\int_0^1 x^2 dx$$",)),
    )

    shape = _shape(_slide_root(output), "points")
    elements = _math_elements(shape)

    assert len(elements) == 1
    assert elements[0].find(f".//{M_OMATH_PARA}") is not None
    assert elements[0].find(f".//{M_OMATH}") is not None
    assert _shape_text(shape) == ""


@pytest.mark.integration
def test_two_inline_expressions_in_one_paragraph(tmp_path: Path) -> None:
    output = _build(
        tmp_path,
        _content_deck(points=("Nilai $a+b$ dan $c-d$.",)),
    )

    shape = _shape(_slide_root(output), "points")

    assert len(_math_elements(shape)) == 2
    assert _shape_text(shape) == "Nilai  dan ."
    assert "$" not in _shape_text(shape)


@pytest.mark.integration
def test_escaped_dollar_stays_literal(tmp_path: Path) -> None:
    output = _build(
        tmp_path,
        _content_deck(points=(r"Harga \$5",)),
    )

    shape = _shape(_slide_root(output), "points")

    assert _math_elements(shape) == []
    assert _shape_text(shape) == "Harga $5"


def test_unpaired_dollar_fails_schema_with_field_path(tmp_path: Path) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(
        _content_deck(title="Nilai $x", points=("$y",)),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        load_deck(source)

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].title"


def test_unpaired_dollar_in_bullet_uses_item_path(tmp_path: Path) -> None:
    source = tmp_path / "deck.yaml"
    source.write_text(
        _content_deck(points=("Aman", "Rusak $x")),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        load_deck(source)

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].points[1]"


def test_plan_covers_text_bullets_metric_and_heading() -> None:
    deck = DeckIR(
        schema="autooffice.deck/v2",
        meta={},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="content",
                order=0,
                blocks=(
                    BlockIR("title", "text", {"text": "Rumus $x$"}),
                    BlockIR("points", "bullets", {"items": ("$a$", "biasa")}),
                ),
            ),
            SlideIR(
                slide_id="s02",
                layout="kpi",
                order=1,
                blocks=(
                    BlockIR("title", "text", {"text": "KPI"}),
                    BlockIR("kpi1", "metric", {"value": "$v$", "label": "Nilai"}),
                ),
            ),
            SlideIR(
                slide_id="s03",
                layout="background",
                order=2,
                blocks=(
                    BlockIR(
                        "point1",
                        "text",
                        {"heading": "Judul $h$", "text": "Isi $t$"},
                    ),
                ),
            ),
        ),
    )

    shapes = math_shapes(deck)

    assert [(shape.slide_index, shape.shape_name) for shape in shapes] == [
        (0, "title"),
        (0, "points"),
        (1, "kpi1_value"),
        (2, "point1"),
    ]
    assert shapes[2].paragraphs[0].segments == (Segment("inline", "v"),)
    assert shapes[3].paragraphs[0].segments == (
        Segment("text", "Judul "),
        Segment("inline", "h"),
    )


def test_pandoc_failure_raises_render_error(tmp_path: Path) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_failing_runner)

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert caught.value.path == "slides[0].title"


@pytest.mark.integration
def test_build_fails_hard_when_pandoc_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir()
    source.write_text(_content_deck(title="Rumus $x$"), encoding="utf-8")
    monkeypatch.setattr(
        build_module,
        "_create_math_converter",
        lambda cache_dir: PandocOmml(cache_dir, runner=_failing_runner),
    )

    with pytest.raises(DeckError) as caught:
        build_deck(source, tmp_path / "out" / "deck.pptx")

    assert caught.value.code == DECK_RENDER


@pytest.mark.integration
def test_two_builds_are_byte_identical_and_reuse_pandoc_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []
    cache_dirs: list[Path] = []
    real_runner = omml_module._run_command

    def counting_runner(
        command: Sequence[str],
        data: bytes,
        timeout: float,
    ) -> CompletedProcess[bytes]:
        calls.append(tuple(command))
        return real_runner(command, data, timeout)

    def factory(cache_dir: Path) -> PandocOmml:
        cache_dirs.append(cache_dir)
        return PandocOmml(cache_dir, runner=counting_runner)

    monkeypatch.setattr(build_module, "_create_math_converter", factory)
    source = tmp_path / "deck" / "deck.yaml"
    source.parent.mkdir()
    source.write_text(_content_deck(title="Rumus $x+1$"), encoding="utf-8")

    first = build_deck(source, tmp_path / "first" / "deck.pptx")
    second = build_deck(source, tmp_path / "second" / "deck.pptx")

    assert first.output.read_bytes() == second.output.read_bytes()
    assert len(calls) == 1
    assert cache_dirs == [omml_cache_dir(source.parent), omml_cache_dir(source.parent)]


@pytest.mark.integration
def test_package_pass_leaves_other_shape_xml_unchanged(tmp_path: Path) -> None:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    title = slide.shapes.add_textbox(914400, 914400, 3000000, 500000)
    title.name = "title"
    title.text_frame.text = "$x$ di sini"
    other = slide.shapes.add_textbox(914400, 2000000, 3000000, 500000)
    other.name = "other"
    other.text_frame.text = "Tetap"
    package = tmp_path / "deck.pptx"
    presentation.save(package)
    deck = DeckIR(
        schema="autooffice.deck/v2",
        meta={},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="content",
                order=0,
                blocks=(BlockIR("title", "text", {"text": "$x$ di sini"}),),
            ),
        ),
    )
    before_root = _slide_root(package)
    before_other = etree.tostring(
        _shape(before_root, "other"),
        method="c14n",
    )

    inject_math(package, deck, PandocOmml(tmp_path / "cache"))

    after_root = _slide_root(package)
    after_other = etree.tostring(
        _shape(after_root, "other"),
        method="c14n",
    )
    assert before_other == after_other
    assert len(_math_elements(_shape(after_root, "title"))) == 1


@pytest.mark.integration
def test_verify_output_rejects_missing_omml(tmp_path: Path) -> None:
    output = _build(tmp_path, _content_deck(points=("$x$",)))
    with zipfile.ZipFile(output) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    slide_name = next(name for name in parts if name.startswith("ppt/slides/slide"))
    root = etree.fromstring(parts[slide_name])
    shape = _shape(root, "points")
    for element in _math_elements(shape):
        element.getparent().remove(element)
    parts[slide_name] = etree.tostring(
        root,
        xml_declaration=True,
        encoding="UTF-8",
        standalone=True,
    )
    with zipfile.ZipFile(output, mode="w") as archive:
        for name, data in parts.items():
            archive.writestr(name, data)

    with pytest.raises(DeckError) as caught:
        verify_output(output, load_deck(tmp_path / "deck" / "deck.yaml"))

    assert caught.value.code == DECK_OUTPUT
    assert "a14:m" in caught.value.message
