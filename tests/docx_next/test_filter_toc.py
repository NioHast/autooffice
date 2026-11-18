"""Tes filter daftar isi: marker, judul, field, dan idempotensi."""

import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from autooffice.docx_next.errors import FilterError
from autooffice.docx_next.filter import toc

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "tools" / "reference" / "reference.docx"
PANDOC = shutil.which("pandoc")
W_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NAMESPACE}}}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _meta_text(text: str) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaString``."""
    return {"t": "MetaString", "c": text}


def _meta_bool(value: bool) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaBool``."""
    return {"t": "MetaBool", "c": value}


def _meta_map(values: dict[str, Any]) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaMap``."""
    return {"t": "MetaMap", "c": values}


def _titles(title: str = "DAFTAR ISI") -> dict[str, Any]:
    """Bangun metadata ``titles.toc`` yang wajib ada."""
    return {"titles": _meta_map({"toc": _meta_text(title)})}


def _marker() -> dict[str, Any]:
    """Bangun ``RawBlock`` HTML berisi marker daftar isi."""
    return {"t": "RawBlock", "c": ["html", "<!-- daftar-isi -->"]}


def _paragraph(text: str) -> dict[str, Any]:
    """Bangun paragraf sederhana."""
    return {"t": "Para", "c": [{"t": "Str", "c": text}]}


def _header(text: str) -> dict[str, Any]:
    """Bangun ``Header`` level satu."""
    return {"t": "Header", "c": [1, ["", [], []], [{"t": "Str", "c": text}]]}


def _code_block(text: str) -> dict[str, Any]:
    """Bangun ``CodeBlock`` tanpa atribut."""
    return {"t": "CodeBlock", "c": [["", [], []], text]}


def _apply(
    blocks: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Jalankan filter pada blok dan kembalikan blok hasil."""
    document = {"blocks": blocks}
    merged = _titles()
    if metadata is not None:
        merged.update(metadata)
    context = {"metadata": merged}
    result = toc.apply(document, context)
    output = result["blocks"]
    assert isinstance(output, list)
    return output


def _toc_fields(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kumpulkan ``RawBlock`` OpenXML yang memuat instruksi TOC utama."""
    return [
        block
        for block in blocks
        if block.get("t") == "RawBlock"
        and isinstance(block.get("c"), list)
        and block["c"][0] == "openxml"
        and toc.FIELD_INSTRUCTION in block["c"][1]
    ]


def _is_marker(block: dict[str, Any]) -> bool:
    """True bila blok berupa marker daftar isi."""
    content = block.get("c")
    return (
        block.get("t") == "RawBlock"
        and isinstance(content, list)
        and content == ["html", "<!-- daftar-isi -->"]
    )


def _title_root(block: dict[str, Any]) -> ElementTree.Element:
    """Parse ``RawBlock`` OpenXML judul daftar isi sebagai pohon XML."""
    content = block.get("c")
    assert isinstance(content, list)
    assert len(content) == 2
    assert content[0] == "openxml"
    return ElementTree.fromstring(f'<root xmlns:w="{W_NAMESPACE}">{content[1]}</root>')


def _title_text(block: dict[str, Any]) -> str:
    """Ambil teks dari paragraf judul bergaya ``TOCHeading``."""
    return "".join(_title_root(block).itertext())


def _field_root(block: dict[str, Any]) -> ElementTree.Element:
    """Parse ``RawBlock`` OpenXML sebagai pohon XML."""
    content = block.get("c")
    assert isinstance(content, list)
    assert len(content) == 2
    return ElementTree.fromstring(f'<root xmlns:w="{W_NAMESPACE}">{content[1]}</root>')


def _title_style(block: dict[str, Any]) -> str | None:
    """Ambil ``w:pStyle`` paragraf judul daftar isi."""
    paragraph = _title_root(block).find(W + "p")
    assert paragraph is not None
    style = paragraph.find(f"{W}pPr/{W}pStyle")
    assert style is not None
    return style.get(W + "val")


def _section_break() -> dict[str, Any]:
    """Bangun ``RawBlock`` HTML untuk marker section-break."""
    return {"t": "RawBlock", "c": ["html", "<!-- section-break -->"]}


def _materialized_section_break() -> dict[str, Any]:
    """Bangun ``RawBlock`` OpenXML hasil materialisasi marker section-break."""
    return {
        "t": "RawBlock",
        "c": [
            "openxml",
            '<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/></w:sectPr></w:pPr></w:p>',
        ],
    }


def _role_metadata(*plan: str) -> dict[str, Any]:
    """Bangun metadata ``autooffice-roles`` berisi rencana peran section."""
    return {"autooffice-roles": _meta_text(",".join(plan))}


def _field_types(root: ElementTree.Element) -> list[str | None]:
    """Ambil urutan tipe ``w:fldChar``."""
    return [element.get(W + "fldCharType") for element in root.iter(W + "fldChar")]


def _instruction(root: ElementTree.Element) -> str:
    """Gabungkan seluruh teks ``w:instrText``."""
    return "".join(element.text or "" for element in root.iter(W + "instrText"))


def test_marker_is_replaced_by_title_and_single_field() -> None:
    blocks = _apply([_paragraph("Awal"), _marker(), _paragraph("Akhir")])

    assert [block["t"] for block in blocks] == ["Para", "RawBlock", "RawBlock", "Para"]
    assert _title_text(blocks[1]) == "DAFTAR ISI"
    assert _title_style(blocks[1]) == "TOCHeading"
    assert len(_toc_fields(blocks)) == 1
    assert not any(_is_marker(block) for block in blocks)
    assert blocks[0] == _paragraph("Awal")
    assert blocks[-1] == _paragraph("Akhir")


def test_title_is_toc_heading_paragraph_with_openxml_style() -> None:
    blocks = _apply([_marker()])

    assert blocks[0]["c"] == [
        "openxml",
        '<w:p><w:pPr><w:pStyle w:val="TOCHeading"/></w:pPr><w:r><w:t>DAFTAR ISI</w:t></w:r></w:p>',
    ]


def test_document_without_marker_inserts_before_first_header() -> None:
    blocks = _apply([_paragraph("Awal"), _header("BAB I"), _paragraph("Isi")])

    assert blocks[0] == _paragraph("Awal")
    assert _title_text(blocks[1]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1
    assert blocks[3]["t"] == "Header"


def test_without_marker_inserts_before_first_body_header() -> None:
    blocks = _apply(
        [
            _header("LEMBAR PENGESAHAN"),
            _header("KATA PENGANTAR"),
            _header("PENDAHULUAN"),
        ],
        _role_metadata("front", "front", "body"),
    )

    assert blocks[0] == _header("LEMBAR PENGESAHAN")
    assert blocks[1] == _header("KATA PENGANTAR")
    assert _title_text(blocks[2]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1
    assert blocks[4] == _header("PENDAHULUAN")


def test_section_break_offsets_role_plan_before_body_header() -> None:
    blocks = _apply(
        [_section_break(), _header("LEMBAR PENGESAHAN"), _header("PENDAHULUAN")],
        _role_metadata("cover", "front", "body"),
    )

    assert blocks[0] == _section_break()
    assert blocks[1] == _header("LEMBAR PENGESAHAN")
    assert _title_text(blocks[2]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1
    assert blocks[4] == _header("PENDAHULUAN")


def test_materialized_section_break_offsets_role_plan_before_body_header() -> None:
    blocks = _apply(
        [
            _materialized_section_break(),
            _header("LEMBAR PENGESAHAN"),
            _header("PENDAHULUAN"),
        ],
        _role_metadata("cover", "front", "body"),
    )

    assert blocks[0] == _materialized_section_break()
    assert blocks[1] == _header("LEMBAR PENGESAHAN")
    assert _title_text(blocks[2]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1
    assert blocks[4] == _header("PENDAHULUAN")


def test_document_without_body_header_is_unchanged_without_marker() -> None:
    document = {"blocks": [_header("LEMBAR PENGESAHAN")]}

    result = toc.apply(
        document,
        {"metadata": {**_titles(), **_role_metadata("front")}},
    )

    assert result == document


def test_document_without_marker_or_header_is_unchanged() -> None:
    document = {"blocks": [_paragraph("Awal")]}

    assert toc.apply(document, {"metadata": _titles()}) == document


def test_disabled_toc_removes_marker_without_field() -> None:
    blocks = _apply(
        [_paragraph("Awal"), _marker(), _paragraph("Akhir")],
        {toc.TOC_METADATA_KEY: _meta_bool(False)},
    )

    assert blocks == [_paragraph("Awal"), _paragraph("Akhir")]
    assert _toc_fields(blocks) == []


def test_legacy_toc_key_does_not_control_filter() -> None:
    blocks = _apply([_marker()], {"toc": _meta_bool(False)})

    assert len(_toc_fields(blocks)) == 1


def test_missing_toc_key_enables_toc_by_default() -> None:
    blocks = _apply([_marker()])

    assert _title_text(blocks[0]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1


def test_custom_title_comes_from_metadata() -> None:
    blocks = _apply([_marker()], _titles("DAFTAR SINGKAT"))

    assert _title_text(blocks[0]) == "DAFTAR SINGKAT"
    assert len(_toc_fields(blocks)) == 1


def test_missing_title_is_rejected() -> None:
    with pytest.raises(FilterError, match="TOC-TITLE") as error:
        toc.apply({"blocks": [_marker()]}, {"metadata": {}})

    assert error.value.code == "TOC-TITLE"


def test_two_markers_keep_single_field() -> None:
    blocks = _apply(
        [_paragraph("Awal"), _marker(), _paragraph("Tengah"), _marker(), _paragraph("Akhir")]
    )

    assert len(_toc_fields(blocks)) == 1
    assert not any(_is_marker(block) for block in blocks)
    assert [block["t"] for block in blocks] == [
        "Para",
        "RawBlock",
        "RawBlock",
        "Para",
        "Para",
    ]
    assert _title_text(blocks[1]) == "DAFTAR ISI"


def test_transform_is_idempotent() -> None:
    original = {
        "meta": {},
        "blocks": [_paragraph("Awal"), _marker(), _header("BAB I")],
    }

    first = toc.apply(original, {"metadata": _titles()})
    second = toc.apply(first, {"metadata": _titles()})

    assert second == first
    assert len(_toc_fields(second["blocks"])) == 1


def test_field_instruction_is_complete_and_uncached() -> None:
    blocks = _apply([_marker()])
    fields = _toc_fields(blocks)
    assert len(fields) == 1

    root = _field_root(fields[0])

    assert _instruction(root) == r'TOC \o "1-3" \h \z \u'
    assert _field_types(root) == ["begin", "separate", "end"]
    assert list(root.iter(W + "t")) == []
    instruction = next(root.iter(W + "instrText"))
    assert instruction.get(XML_SPACE) == "preserve"


def test_marker_inside_code_block_is_ignored() -> None:
    code = _code_block("<!-- daftar-isi -->")
    blocks = _apply([code, _header("BAB I")])

    assert blocks[0] == code
    assert _title_text(blocks[1]) == "DAFTAR ISI"
    assert len(_toc_fields(blocks)) == 1
    assert blocks[3]["t"] == "Header"


def test_malformed_existing_toc_field_is_rejected() -> None:
    malformed = {
        "t": "RawBlock",
        "c": [
            "openxml",
            '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:instrText>TOC \\o "1-3"</w:instrText></w:r></w:p>',
        ],
    }

    with pytest.raises(FilterError, match="TOC-FIELD"):
        _apply([malformed])


def test_non_text_title_is_rejected() -> None:
    with pytest.raises(FilterError, match="TOC-TITLE"):
        _apply([_marker()], {"titles": _meta_map({"toc": _meta_bool(True)})})


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_pandoc_writes_toc_heading_paragraph_style(tmp_path: Path) -> None:
    markdown = tmp_path / "daftar-isi.md"
    markdown.write_text("# LEMBAR PENGESAHAN\n\n# PENDAHULUAN\n", encoding="utf-8")
    ast = subprocess.run(
        [PANDOC or "pandoc", "-f", "markdown", "-t", "json", str(markdown)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    filtered = toc.apply(
        json.loads(ast.stdout),
        {
            "metadata": {
                **_titles(),
                **_role_metadata("front", "body"),
            }
        },
    )
    output = tmp_path / "daftar-isi.docx"
    subprocess.run(
        [
            PANDOC or "pandoc",
            "-f",
            "json",
            "-t",
            "docx",
            "--top-level-division=chapter",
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
        document = ElementTree.fromstring(archive.read("word/document.xml"))

    paragraphs = list(document.iter(W + "p"))
    texts = ["".join(paragraph.itertext()).strip() for paragraph in paragraphs]
    toc_index = texts.index("DAFTAR ISI")
    assert texts.index("LEMBAR PENGESAHAN") < toc_index < texts.index("PENDAHULUAN")
    style = paragraphs[toc_index].find(f"{W}pPr/{W}pStyle")
    assert style is not None
    assert style.get(W + "val") == "TOCHeading"
    run = paragraphs[toc_index].find(W + "r")
    assert run is not None
    assert run.find(f"{W}rPr/{W}rStyle") is None
