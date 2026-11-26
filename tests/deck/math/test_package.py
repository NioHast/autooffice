"""Tes package pass OMML: targeting shape, idempotensi, dan error domain."""

import zipfile
from pathlib import Path

import pytest
from lxml import etree
from pptx import Presentation

import autooffice.deck.math.package as package_module
from autooffice.deck.errors import DECK_RENDER, DeckError
from autooffice.deck.math.package import inject_math
from autooffice.deck.math.plan import MathParagraph, MathShape
from autooffice.deck.math.text import Segment, split_math
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_NS = "http://www.w3.org/XML/1998/namespace"

A14_M = f"{{{A14_NS}}}m"
M_OMATH = f"{{{M_NS}}}oMath"

A_P = f"{{{A_NS}}}p"
A_PPR = f"{{{A_NS}}}pPr"
A_R = f"{{{A_NS}}}r"
A_RPR = f"{{{A_NS}}}rPr"
A_T = f"{{{A_NS}}}t"
A_ENDPARARPR = f"{{{A_NS}}}endParaRPr"
SLIDE_PART = "ppt/slides/slide1.xml"


class _FakeOmml:
    """Converter OMML palsu yang mencatat setiap permintaan."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def convert(self, latex: str, kind: str, *, path: str) -> etree._Element:
        self.calls.append((latex, kind, path))
        element = etree.Element(A14_M, nsmap={"a14": A14_NS, "m": M_NS})
        math = etree.SubElement(element, M_OMATH)
        content = etree.SubElement(math, f"{{{M_NS}}}t")
        content.text = latex
        return element


def _deck(text: str, *, slide_index: int = 0, total_slides: int = 1) -> DeckIR:
    """Bangun DeckIR dengan math pada satu slide."""
    slides = tuple(
        SlideIR(
            slide_id=f"s{index + 1:02d}",
            layout="content",
            order=index,
            blocks=(
                BlockIR(
                    "title",
                    "text",
                    {"text": text if index == slide_index else "biasa"},
                ),
            ),
        )
        for index in range(total_slides)
    )
    return DeckIR(schema="autooffice.deck/v2", meta={}, theme_name="indigo", slides=slides)


def _package(tmp_path: Path, shapes: tuple[tuple[str, str], ...]) -> Path:
    """Buat PPTX satu slide dengan shape bernama sesuai urutan."""
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    for index, (name, text) in enumerate(shapes):
        box = slide.shapes.add_textbox(914400, 914400 + index * 600000, 3000000, 500000)
        box.name = name
        box.text_frame.text = text
    path = tmp_path / "deck.pptx"
    presentation.save(path)
    return path


def _entries(package: Path) -> list[tuple[str, bytes]]:
    """Baca seluruh entry ZIP non-direktori."""
    with zipfile.ZipFile(package) as archive:
        return [
            (info.filename, archive.read(info.filename))
            for info in archive.infolist()
            if not info.is_dir()
        ]


def _rewrite_part(package: Path, part: str, data: bytes) -> None:
    """Ganti satu part ZIP tanpa mengubah entry lain."""
    entries = _entries(package)
    with zipfile.ZipFile(package, "w") as archive:
        for name, payload in entries:
            archive.writestr(name, data if name == part else payload)


def _remove_part(package: Path, part: str) -> None:
    """Hapus satu part ZIP."""
    entries = _entries(package)
    with zipfile.ZipFile(package, "w") as archive:
        for name, payload in entries:
            if name != part:
                archive.writestr(name, payload)


def _slide_root(package: Path) -> etree._Element:
    """Parse part slide pertama."""
    with zipfile.ZipFile(package) as archive:
        return etree.fromstring(archive.read(SLIDE_PART))


def _shape(root: etree._Element, name: str) -> etree._Element:
    """Cari shape berdasarkan nama."""
    for shape in root.iter(f"{{{P_NS}}}sp"):
        element = shape.find(f"{{{P_NS}}}nvSpPr/{{{P_NS}}}cNvPr")
        if element is not None and element.get("name") == name:
            return shape
    raise AssertionError(f"shape {name!r} tidak ditemukan")


def _shape_text(shape: etree._Element) -> str:
    """Gabungkan teks a:t pada satu shape."""
    return "".join(element.text or "" for element in shape.iter(A_T))


def _paragraphs(shape: etree._Element) -> list[etree._Element]:
    """Kumpulkan paragraf a:p pada shape."""
    return list(shape.iter(A_P))


def _math_elements(shape: etree._Element) -> list[etree._Element]:
    """Kumpulkan elemen a14:m pada shape."""
    return list(shape.iter(A14_M))


def test_inject_math_without_math_shapes_leaves_package_unchanged(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "biasa"),))
    before = package.read_bytes()
    converter = _FakeOmml()

    inject_math(package, _deck("biasa"), converter)

    assert package.read_bytes() == before
    assert converter.calls == []


def test_inject_math_targets_named_shape_and_preserves_other_shape(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$"), ("other", "$y$")))
    converter = _FakeOmml()

    inject_math(package, _deck("$x$"), converter)

    root = _slide_root(package)
    title = _shape(root, "title")
    other = _shape(root, "other")
    assert len(_math_elements(title)) == 1
    assert _math_elements(other) == []
    assert _shape_text(other) == "$y$"
    assert converter.calls == [("x", "inline", "slides[0].title")]
    assert etree.fromstring(etree.tostring(title)) is not None


def test_inject_math_preserves_timing_and_transition(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$"),))
    with zipfile.ZipFile(package) as archive:
        root = etree.fromstring(archive.read(SLIDE_PART))
    transition = etree.SubElement(root, f"{{{P_NS}}}transition")
    etree.SubElement(transition, f"{{{P_NS}}}fade")
    timing = etree.SubElement(root, f"{{{P_NS}}}timing")
    etree.SubElement(timing, f"{{{P_NS}}}tnLst")
    _rewrite_part(
        package,
        SLIDE_PART,
        etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True),
    )
    before = _slide_root(package)

    inject_math(package, _deck("$x$"), _FakeOmml())

    after = _slide_root(package)
    for tag in ("transition", "timing"):
        original = before.find(f"{{{P_NS}}}{tag}")
        injected = after.find(f"{{{P_NS}}}{tag}")
        assert original is not None
        assert injected is not None
        assert etree.tostring(injected, method="c14n") == etree.tostring(original, method="c14n")


def test_inject_math_skips_plain_paragraph_inside_math_shape(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$\nbiasa"),))
    before = _paragraphs(_shape(_slide_root(package), "title"))[1]
    before_xml = etree.tostring(before, method="c14n")

    inject_math(package, _deck("$x$\nbiasa"), _FakeOmml())

    paragraphs = _paragraphs(_shape(_slide_root(package), "title"))
    assert len(_math_elements(paragraphs[0])) == 1
    assert _math_elements(paragraphs[1]) == []
    assert etree.tostring(paragraphs[1], method="c14n") == before_xml


def test_inject_math_is_idempotent(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$"),))
    converter = _FakeOmml()

    inject_math(package, _deck("$x$"), converter)
    after_first = package.read_bytes()
    inject_math(package, _deck("$x$"), converter)

    assert package.read_bytes() == after_first
    assert len(converter.calls) == 1
    assert len(_math_elements(_shape(_slide_root(package), "title"))) == 1


def test_inject_math_rejects_corrupt_slide_xml(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$"),))
    _rewrite_part(package, SLIDE_PART, b"<p:sld")

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert caught.value.code == DECK_RENDER
    assert caught.value.path == SLIDE_PART
    assert "XML PPTX tidak valid" in caught.value.message


def test_inject_math_rejects_duplicate_zip_entries(tmp_path: Path) -> None:
    source = _package(tmp_path, (("title", "$x$"),))
    duplicate = tmp_path / "duplicate.pptx"
    entries = _entries(source)
    slide = dict(entries)[SLIDE_PART]
    with zipfile.ZipFile(duplicate, "w") as archive:
        for name, payload in entries:
            archive.writestr(name, payload)
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr(SLIDE_PART, slide)

    with pytest.raises(DeckError) as caught:
        inject_math(duplicate, _deck("$x$"), _FakeOmml())

    assert caught.value.code == DECK_RENDER
    assert "entry ZIP duplikat" in caught.value.message


def test_inject_math_rejects_unreadable_package(tmp_path: Path) -> None:
    package = tmp_path / "broken.pptx"
    package.write_bytes(b"bukan zip")

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert caught.value.code == DECK_RENDER
    assert "tidak dapat dibaca" in caught.value.message


def test_inject_math_rejects_package_without_required_parts(tmp_path: Path) -> None:
    package = tmp_path / "empty.pptx"
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("[Content_Types].xml", b"<Types/>")

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert caught.value.code == DECK_RENDER
    assert "kehilangan part wajib" in caught.value.message


def test_inject_math_reports_write_failure_and_cleans_temporary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    package = _package(tmp_path, (("title", "$x$"),))

    def fail_replace(*args: object, **kwargs: object) -> None:
        raise OSError("disk penuh")

    monkeypatch.setattr(package_module.os, "replace", fail_replace)

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert caught.value.code == DECK_RENDER
    assert "tidak dapat ditulis" in caught.value.message
    assert list(tmp_path.glob(f".{package.name}.*.tmp")) == []


def test_resolve_target_handles_absolute_and_relative_targets() -> None:
    assert package_module._resolve_target("/ppt/slides/slide1.xml") == SLIDE_PART
    assert package_module._resolve_target("slides/slide1.xml") == SLIDE_PART


def test_slide_part_names_rejects_missing_relationship() -> None:
    presentation = (
        f'<p:presentation xmlns:p="{P_NS}" xmlns:r="{R_NS}">'
        '<p:sldIdLst><p:sldId r:id="rId9"/></p:sldIdLst>'
        "</p:presentation>"
    ).encode()
    relationships = f'<Relationships xmlns="{REL_NS}"/>'.encode()

    with pytest.raises(DeckError) as caught:
        package_module._slide_part_names(
            {
                package_module.PRESENTATION_PART: presentation,
                package_module.PRESENTATION_RELS: relationships,
            }
        )

    assert "relationship slide 'rId9' tidak ditemukan" in caught.value.message


def test_shape_name_without_nv_sppr_is_none() -> None:
    shape = etree.fromstring(f'<p:sp xmlns:p="{P_NS}"/>')

    assert package_module._shape_name(shape) is None


def test_inject_math_requires_exactly_one_named_shape(tmp_path: Path) -> None:
    missing = _package(tmp_path, (("other", "$y$"),))

    with pytest.raises(DeckError) as caught:
        inject_math(missing, _deck("$x$"), _FakeOmml())
    assert caught.value.code == DECK_RENDER
    assert "ditemukan 0 kali" in caught.value.message

    duplicate = tmp_path / "duplicate"
    duplicate.mkdir()
    package = _package(duplicate, (("title", "$x$"), ("title", "$x$")))
    with pytest.raises(DeckError) as caught_duplicate:
        inject_math(package, _deck("$x$"), _FakeOmml())
    assert "ditemukan 2 kali" in caught_duplicate.value.message


def test_inject_math_rejects_paragraph_count_mismatch(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "satu"),))

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$\ndua"), _FakeOmml())

    assert "memuat 1 paragraf" in caught.value.message
    assert "wajib 2" in caught.value.message


def test_inject_math_rejects_text_mismatch(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "lain"),))

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert "tidak sama dengan IR" in caught.value.message


def test_inject_math_rejects_slide_index_out_of_range(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "biasa"),))

    with pytest.raises(DeckError) as caught:
        inject_math(
            package,
            _deck("$x$", slide_index=1, total_slides=2),
            _FakeOmml(),
        )

    assert "slide index 1 tidak ada di paket" in caught.value.message


def test_inject_math_rejects_missing_slide_part(tmp_path: Path) -> None:
    package = _package(tmp_path, (("title", "$x$"),))
    _remove_part(package, SLIDE_PART)

    with pytest.raises(DeckError) as caught:
        inject_math(package, _deck("$x$"), _FakeOmml())

    assert f"part slide {SLIDE_PART!r} tidak ada di paket" in caught.value.message


def test_run_properties_uses_end_paragraph_properties_as_fallback() -> None:
    paragraph = etree.fromstring(
        f'<a:p xmlns:a="{A_NS}"><a:endParaRPr lang="en-US" sz="1200"/></a:p>'
    )

    properties = package_module._run_properties(paragraph)

    assert properties is not None
    assert properties.tag == A_RPR
    assert properties.get("lang") == "en-US"


def test_run_properties_uses_end_properties_when_run_has_no_rpr() -> None:
    paragraph = etree.fromstring(
        f'<a:p xmlns:a="{A_NS}"><a:r><a:t>x</a:t></a:r><a:endParaRPr lang="en-US"/></a:p>'
    )

    properties = package_module._run_properties(paragraph)

    assert properties is not None
    assert properties.get("lang") == "en-US"


def test_run_properties_clones_first_run_properties() -> None:
    paragraph = etree.fromstring(
        f'<a:p xmlns:a="{A_NS}"><a:r><a:rPr lang="en-US" b="1"/><a:t>x</a:t></a:r></a:p>'
    )

    properties = package_module._run_properties(paragraph)

    assert properties is not None
    assert properties.get("b") == "1"
    properties.set("b", "0")
    assert paragraph.find(f"{A_R}/{A_RPR}") is not None
    assert paragraph.find(f"{A_R}/{A_RPR}").get("b") == "1"


def test_replace_paragraph_skips_empty_text_and_keeps_end_properties() -> None:
    paragraph = etree.fromstring(
        f'<a:p xmlns:a="{A_NS}"><a:pPr algn="l"/><a:endParaRPr lang="en-US"/></a:p>'
    )

    package_module._replace_paragraph(
        paragraph,
        (Segment("text", ""), Segment("inline", "x")),
        _FakeOmml(),
        path="slides[0]",
    )

    assert [child.tag for child in paragraph] == [A_PPR, A14_M, A_ENDPARARPR]


def test_replace_paragraph_preserves_outer_whitespace() -> None:
    paragraph = etree.fromstring(f'<a:p xmlns:a="{A_NS}"/>')

    package_module._replace_paragraph(
        paragraph,
        (Segment("text", " x "),),
        _FakeOmml(),
        path="slides[0]",
    )

    content = paragraph.find(f"{A_R}/{A_T}")
    assert content is not None
    assert content.text == " x "
    assert content.get(f"{{{XML_NS}}}space") == "preserve"


def test_fill_shape_rejects_missing_text_body() -> None:
    root = etree.fromstring(
        f'<p:sld xmlns:p="{P_NS}"><p:sp><p:nvSpPr><p:cNvPr name="title"/></p:nvSpPr></p:sp></p:sld>'
    )
    shape = MathShape(
        0,
        "title",
        (MathParagraph("$x$", "slides[0]", split_math("$x$")),),
    )

    with pytest.raises(DeckError) as caught:
        package_module._fill_shape(root, shape, _FakeOmml())

    assert "tidak memiliki txBody" in caught.value.message


def test_fake_converter_element_contains_math() -> None:
    element = _FakeOmml().convert("x", "inline", path="slides[0]")

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH}") is not None
