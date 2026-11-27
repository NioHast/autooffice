"""Tes edge helper binder PPTX tanpa membuka template Aspose."""

import io
from math import ceil
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree
from PIL import Image

from autooffice.deck.errors import DeckError
from autooffice.deck.render import binder

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _a(name: str) -> str:
    return f"{{{A_NS}}}{name}"


def _png_bytes() -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (2, 2), (1, 2, 3)).save(stream, format="PNG")
    return stream.getvalue()


def test_image_bytes_reads_png_dimensions(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    path.write_bytes(_png_bytes())

    data, width, height = binder._image_bytes(path)

    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert (width, height) == (2, 2)


def test_image_bytes_reports_missing_and_invalid(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak valid"):
        binder._image_bytes(tmp_path / "missing.png")

    invalid = tmp_path / "rusak.png"
    invalid.write_bytes(b"not an image")
    with pytest.raises(DeckError, match="tidak valid"):
        binder._image_bytes(invalid)


def test_text_frame_txbody_and_paragraph_require_elements() -> None:
    with pytest.raises(DeckError, match="text frame"):
        binder._text_frame(SimpleNamespace(), "shape")
    with pytest.raises(DeckError, match="txBody"):
        binder._txbody(SimpleNamespace(), "shape")
    with pytest.raises(DeckError, match="paragraf"):
        binder._paragraph_element(SimpleNamespace(), "shape")

    frame = SimpleNamespace(text_frame="frame")
    body = SimpleNamespace(_txbody_element="body")
    paragraph = SimpleNamespace(_p_element="element")
    assert binder._text_frame(frame, "shape") == "frame"
    assert binder._txbody(body, "shape") == "body"
    assert binder._paragraph_element(paragraph, "shape") == "element"


def test_run_properties_handles_run_and_end_para_variants() -> None:
    with_run = etree.Element(_a("p"))
    run = etree.SubElement(with_run, _a("r"))
    etree.SubElement(run, _a("rPr")).set("sz", "1200")
    assert binder._run_properties(with_run).get("sz") == "1200"

    with_end = etree.Element(_a("p"))
    etree.SubElement(with_end, _a("endParaRPr")).set("sz", "900")
    cloned = binder._run_properties(with_end)
    assert cloned.tag == _a("rPr")
    assert cloned.get("sz") == "900"

    assert binder._run_properties(etree.Element(_a("p"))) is None


def test_set_element_text_reuses_and_removes_runs() -> None:
    paragraph = etree.Element(_a("p"))
    first = etree.SubElement(paragraph, _a("r"))
    etree.SubElement(first, _a("t")).text = "old"
    etree.SubElement(paragraph, _a("r"))

    binder._set_element_text(paragraph, " new ")

    assert len(paragraph.findall(_a("r"))) == 1
    text = paragraph.find(_a("r")).find(_a("t"))
    assert text.text == " new "
    assert text.get("{http://www.w3.org/XML/1998/namespace}space") == "preserve"


def test_set_element_text_creates_run_before_end_para() -> None:
    paragraph = etree.Element(_a("p"))
    etree.SubElement(paragraph, _a("endParaRPr"))

    binder._set_element_text(paragraph, "baru")

    assert paragraph.find(_a("r")) is not None
    assert paragraph[-1].tag == _a("endParaRPr")


def test_lines_normalizes_crlf_and_text_width_empty() -> None:
    assert binder._lines("a\r\nb\rc") == ("a", "b", "c")
    assert binder._text_width_pt("", 10, bold=False) == 0.0
    assert binder._text_width_pt("A", 10, bold=False) > 0.0


def test_wrapped_line_count_splits_long_url_without_spaces() -> None:
    url = "https://example.com/" + "a" * 300
    width_pt = 120.0
    word_width = binder._text_width_pt(url, 15.0, bold=False)
    expected = max(1, ceil(word_width / width_pt))

    assert expected > 1
    assert binder._wrapped_line_count(url, width_pt, 15.0, bold=False) == expected
