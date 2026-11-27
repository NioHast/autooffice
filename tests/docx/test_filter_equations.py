"""Tes filter nomor persamaan per bab, idempotensi, dan bukti ``pStyle``.

Tes integrasi memakai Pandoc dan ``reference.docx`` untuk membuktikan bahwa
mekanisme ``Div`` dengan ``custom-style="Equation"`` benar-benar menghasilkan
``w:pStyle`` bernilai ``Equation`` pada DOCX, bukan format langsung.
"""

import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import equations

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "tools" / "reference" / "reference.docx"
PANDOC = shutil.which("pandoc")

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
TAB_MARKUP = "<w:r><w:tab/></w:r>"


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""
    return f"{{{W}}}{local_name}"


def _m_tag(local_name: str) -> str:
    """Kembalikan nama tag Office Math Markup Language."""
    return f"{{{M}}}{local_name}"


def _header(level: int = 1, title: str = "Bab") -> dict[str, Any]:
    """Bangun blok ``Header`` Pandoc dengan level tertentu."""
    return {"t": "Header", "c": [level, ["bab", [], []], [{"t": "Str", "c": title}]]}


def _display(latex: str) -> dict[str, Any]:
    """Bangun inline ``Math`` bertipe ``DisplayMath``."""
    return {"t": "Math", "c": [{"t": "DisplayMath"}, latex]}


def _equation(latex: str = "x^2", *, spaced: bool = False) -> dict[str, Any]:
    """Bangun paragraf yang hanya memuat satu matematika tampilan."""
    inlines: list[Any] = [_display(latex)]
    if spaced:
        inlines = [{"t": "Space"}, *inlines, {"t": "Space"}]
    return {"t": "Para", "c": inlines}


def _document(*blocks: object) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal dengan blok yang diberikan."""
    return {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)}


def _caption_metadata() -> dict[str, Any]:
    """Metadata caption wajib untuk filter persamaan."""
    return {
        "captions": {
            "table": {"label": "Tabel"},
            "figure": {"label": "Gambar"},
            "equation": {"label": "Persamaan"},
        }
    }


def _role_context(*plan: str) -> dict[str, object]:
    """Bangun konteks filter dengan metadata peran section dan caption."""
    metadata = {"autooffice-roles": {"t": "MetaString", "c": ",".join(plan)}}
    metadata.update(_caption_metadata())
    return {"metadata": metadata}


def _context() -> dict[str, object]:
    """Konteks filter tanpa rencana peran section."""
    return {"metadata": _caption_metadata()}


def _applied(*blocks: object, context: dict[str, object] | None = None) -> dict[str, Any]:
    """Jalankan filter persamaan pada blok yang diberikan."""
    return equations.apply(_document(*blocks), _context() if context is None else context)


def _equation_blocks(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Ambil blok ``Div`` hasil penomoran persamaan."""
    return [
        block for block in document["blocks"] if isinstance(block, dict) and block.get("t") == "Div"
    ]


def _inlines(block: dict[str, Any]) -> list[Any]:
    """Ambil daftar inline paragraf di dalam ``Div`` persamaan."""
    return block["c"][1][0]["c"]


def _number_prefix(block: dict[str, Any]) -> str:
    """Teks di luar field pada inline nomor persamaan."""
    last = _inlines(block)[-1]
    assert last.get("t") == "RawInline"
    content = last.get("c")
    assert isinstance(content, list)
    assert content[0] == "openxml"
    root = etree.fromstring(f'<root xmlns:w="{W}">{content[1]}</root>')
    parts: list[str] = []
    depth = 0
    for element in root.iter():
        if element.tag == _tag("fldChar"):
            kind = element.get(_tag("fldCharType"))
            if kind == "begin":
                depth += 1
            elif kind == "end" and depth:
                depth -= 1
            continue
        if element.tag == _tag("t") and depth == 0:
            parts.append(element.text or "")
    return "".join(parts)


def _number_instructions(block: dict[str, Any]) -> list[str]:
    """Instruksi field pada inline nomor persamaan."""
    last = _inlines(block)[-1]
    content = last.get("c")
    assert isinstance(content, list)
    assert content[0] == "openxml"
    root = etree.fromstring(f'<root xmlns:w="{W}">{content[1]}</root>')
    return ["".join(element.itertext()).strip() for element in root.iter(_tag("instrText"))]


def _numbers(document: dict[str, Any]) -> list[str]:
    """Kumpulkan prefix nomor Arab pada ujung setiap paragraf persamaan."""
    return [_number_prefix(block) for block in _equation_blocks(document)]


def _visible_number(block: dict[str, Any]) -> str:
    """Nomor persamaan termasuk cache field."""
    last = _inlines(block)[-1]
    content = last.get("c")
    assert isinstance(content, list)
    root = etree.fromstring(f'<root xmlns:w="{W}">{content[1]}</root>')
    return "".join(element.text or "" for element in root.iter(_tag("t")))


def test_number_text_is_chapter_dot_ordinal() -> None:
    document = _applied(_header(title="Bab Satu"), _equation("x^2"))

    blocks = _equation_blocks(document)

    assert len(blocks) == 1
    assert blocks[0]["c"][0][2] == [["custom-style", "Equation"]]
    last = _inlines(blocks[0])[-1]
    assert last.get("t") == "RawInline"
    assert _numbers(document) == ["(1.)"]
    assert _number_instructions(blocks[0]) == [r"SEQ Persamaan \s 1"]


def test_chapter_reset_numbers_new_chapter_at_one() -> None:
    document = _applied(
        _header(title="Bab Satu"),
        _equation("a"),
        _header(title="Bab Dua"),
        _equation("b"),
    )

    assert _numbers(document) == ["(1.)", "(2.)"]


def test_two_equations_in_one_chapter_count_up() -> None:
    document = _applied(_header(), _equation("a"), _equation("b"))

    assert _numbers(document) == ["(1.)", "(1.)"]


def test_h1_resets_equation_cache_and_h2_keeps_ordinal() -> None:
    document = _applied(
        _header(),
        _equation("a"),
        _header(level=2),
        _equation("b"),
        _header(),
        _equation("c"),
    )

    assert [_visible_number(block) for block in _equation_blocks(document)] == [
        "(1.1)",
        "(1.2)",
        "(2.1)",
    ]


def test_appendix_h1_resets_equation_ordinal_but_keeps_chapter() -> None:
    document = equations.apply(
        _document(
            _header(),
            _equation("a"),
            _equation("b"),
            _header(),
            _equation("c"),
        ),
        _role_context("body", "back"),
    )

    assert [_visible_number(block) for block in _equation_blocks(document)] == [
        "(1.1)",
        "(1.2)",
        "(1.1)",
    ]


def test_non_equation_paragraphs_are_untouched() -> None:
    inline_math = {
        "t": "Para",
        "c": [
            {"t": "Str", "c": "Nilai"},
            {"t": "Space"},
            {"t": "Math", "c": [{"t": "InlineMath"}, "x"]},
        ],
    }
    display_with_prose = {
        "t": "Para",
        "c": [{"t": "Str", "c": "Bukti"}, {"t": "Space"}, _display("x^2")],
    }

    document = _applied(_header(), inline_math, display_with_prose)

    assert document["blocks"][1:] == [inline_math, display_with_prose]


def test_apply_twice_keeps_exactly_one_number() -> None:
    once = _applied(_header(), _equation("a"), _equation("b"))

    twice = equations.apply(once, _context())

    assert twice == once
    assert _numbers(twice) == ["(1.)", "(1.)"]


def test_spaced_equation_is_numbered_once() -> None:
    document = _applied(_header(), _equation("a", spaced=True))

    blocks = _equation_blocks(document)

    assert len(blocks) == 1
    assert _numbers(document) == ["(1.)"]


def test_right_tab_and_inline_math_are_emitted_before_number() -> None:
    document = _applied(_header(), _equation("x^2"))

    inlines = _inlines(_equation_blocks(document)[0])

    # Pandoc memecah DisplayMath menjadi paragraf ``m:oMathPara`` sendiri, maka
    # matematika yang sama ditulis sebagai inline dalam paragraf bergaya.
    assert inlines[0] == {"t": "Math", "c": [{"t": "InlineMath"}, "x^2"]}
    assert inlines[1] == {"t": "RawInline", "c": ["openxml", TAB_MARKUP]}


def test_front_and_back_headings_do_not_increment_chapter() -> None:
    blocks = (
        *(_header(title=f"Front {number}") for number in range(1, 6)),
        _header(title="Bab Satu"),
        _equation("a"),
        _header(title="Bab Dua"),
        _equation("b"),
        _header(title="Lampiran"),
    )

    document = equations.apply(
        _document(*blocks),
        _role_context("front", "front", "front", "front", "front", "body", "body", "back"),
    )

    assert _numbers(document) == ["(1.)", "(2.)"]


def test_equation_before_first_body_chapter_is_rejected() -> None:
    document = _document(_header(title="Lembar Pengesahan"), _equation("x^2"))

    with pytest.raises(FilterError, match="EQUATION-CHAPTER"):
        equations.apply(document, _role_context("front"))


def test_equation_before_chapter_is_rejected() -> None:
    with pytest.raises(FilterError, match="EQUATION-CHAPTER"):
        _applied(_equation("x^2"))


def test_malformed_div_is_ignored_without_equation_label() -> None:
    attributes = ["", [], [["custom-style", "Equation"]]]
    paragraph = {"t": "Para", "c": [_display("x^2")]}
    malformed = (
        {"t": "Div", "c": [attributes]},
        {"t": "Div", "c": [attributes, [paragraph], "extra"]},
    )
    document = _document(_header(), *malformed)

    assert equations.apply(document, {}) == document


def test_malformed_math_node_is_rejected() -> None:
    malformed = {"t": "Para", "c": [{"t": "Math", "c": [{"t": "DisplayMath"}]}]}

    with pytest.raises(FilterError, match="EQUATION-NODE"):
        _applied(_header(), malformed)


def test_styled_equation_without_display_math_is_rejected() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "Para", "c": [{"t": "Str", "c": "bukan persamaan"}]}],
        ],
    }

    with pytest.raises(FilterError, match="EQUATION-NODE"):
        _applied(_header(), styled)


def test_number_without_right_tab_is_rejected() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "Para", "c": [_display("x^2"), {"t": "Str", "c": "(1.1)"}]}],
        ],
    }

    with pytest.raises(FilterError, match="EQUATION-TAB"):
        _applied(_header(), styled)


def test_header_level_two_does_not_reset_counter() -> None:
    document = _applied(_header(), _equation("a"), _header(level=2), _equation("b"))

    assert _numbers(document) == ["(1.)", "(1.)"]


def test_non_equation_div_is_untouched() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Body Text"]]],
            [{"t": "Para", "c": [{"t": "Str", "c": "Teks"}]}],
        ],
    }
    bare = {
        "t": "Div",
        "c": [["", [], []], [{"t": "Para", "c": [{"t": "Str", "c": "Teks"}]}]],
    }

    document = _applied(_header(), styled, bare)

    assert document["blocks"][1:] == [styled, bare]


def test_styled_equation_with_two_blocks_is_rejected() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "Para", "c": [_display("a")]}, {"t": "Para", "c": [_display("b")]}],
        ],
    }

    with pytest.raises(FilterError, match="EQUATION-NODE"):
        _applied(_header(), styled)


def test_styled_equation_with_non_paragraph_child_is_rejected() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "CodeBlock", "c": [["", [], []], "x"]}],
        ],
    }

    with pytest.raises(FilterError, match="EQUATION-NODE"):
        _applied(_header(), styled)


def test_styled_equation_without_number_receives_number() -> None:
    styled = {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "Para", "c": [_display("x^2")]}],
        ],
    }

    document = _applied(_header(), styled)

    assert _numbers(document) == ["(1.)"]


def test_unknown_math_type_is_rejected() -> None:
    unknown = {"t": "Para", "c": [{"t": "Math", "c": [{"t": "UnknownMath"}, "x"]}]}

    with pytest.raises(FilterError, match="EQUATION-NODE"):
        _applied(_header(), unknown)


def test_missing_equation_label_is_rejected() -> None:
    context = {
        "metadata": {
            "captions": {
                "table": {"label": "Tabel"},
                "figure": {"label": "Gambar"},
            }
        }
    }

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        _applied(_header(), _equation("x^2"), context=context)

    assert "captions.equation.label" in error.value.message


def test_document_without_equations_needs_no_caption_config() -> None:
    document = _document(_header(), {"t": "Para", "c": [{"t": "Str", "c": "Teks"}]})

    assert equations.apply(document, {}) == document


def test_inline_math_needs_no_equation_label() -> None:
    inline = {
        "t": "Para",
        "c": [
            {"t": "Str", "c": "Nilai"},
            {"t": "Space"},
            {"t": "Math", "c": [{"t": "InlineMath"}, "x"]},
        ],
    }
    document = _document(_header(), inline)

    assert equations.apply(document, {}) == document


def test_unknown_block_node_is_ignored() -> None:
    foreign: list[object] = ["bukan blok", {"t": None}]

    document = _applied(_header(), *foreign)

    assert document["blocks"][1:] == foreign


def test_reference_equation_style_carries_right_tab() -> None:
    with zipfile.ZipFile(REFERENCE) as archive:
        styles = etree.fromstring(archive.read("word/styles.xml"))

    style = next(
        item for item in styles.findall(_tag("style")) if item.get(_tag("styleId")) == "Equation"
    )
    tab = style.find(f"{_tag('pPr')}/{_tag('tabs')}/{_tag('tab')}")

    assert tab is not None
    assert tab.get(_tag("val")) == "right"
    assert tab.get(_tag("pos")) == "7937"


@pytest.mark.integration
@pytest.mark.requires_pandoc
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_pandoc_writes_equation_pstyle_and_tab_to_xml(tmp_path: Path) -> None:
    markdown = tmp_path / "persamaan.md"
    markdown.write_text(
        "# Bab Satu\n\n$$x^2 + y^2 = z^2$$\n\n# Bab Dua\n\n$$E = mc^2$$\n",
        encoding="utf-8",
    )
    ast = subprocess.run(
        [PANDOC or "pandoc", "-f", "markdown", "-t", "json", str(markdown)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    filtered = equations.apply(json.loads(ast.stdout), _context())
    output = tmp_path / "persamaan.docx"
    subprocess.run(
        [
            PANDOC or "pandoc",
            "-f",
            "json",
            "-t",
            "docx",
            "--reference-doc",
            str(REFERENCE),
            "-o",
            str(output),
        ],
        input=json.dumps(filtered),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )

    with zipfile.ZipFile(output) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))

    math_paragraphs = [
        paragraph
        for paragraph in document.iter(_tag("p"))
        if paragraph.find(_m_tag("oMath")) is not None
    ]

    assert len(math_paragraphs) == 2
    for paragraph, prefix in zip(math_paragraphs, ("(1.", "(2."), strict=True):
        style = paragraph.find(f"{_tag('pPr')}/{_tag('pStyle')}")
        assert style is not None
        assert style.get(_tag("val")) == "Equation"
        assert paragraph.find(f"{_tag('r')}/{_tag('tab')}") is not None
        instructions = [
            "".join(element.itertext()).strip() for element in paragraph.iter(_tag("instrText"))
        ]
        assert instructions == [r"SEQ Persamaan \s 1"]
        text = "".join(element.text or "" for element in paragraph.iter(_tag("t")))
        assert prefix in text
