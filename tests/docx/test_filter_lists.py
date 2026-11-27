"""Tes filter daftar tabel, gambar, persamaan, dan lampiran."""

from typing import Any

import pytest

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import lists


def _str(text: str) -> dict[str, Any]:
    """Bangun inline ``Str``."""
    return {"t": "Str", "c": text}


def _space() -> dict[str, Any]:
    """Bangun inline ``Space``."""
    return {"t": "Space"}


def _inlines(text: str) -> list[dict[str, Any]]:
    """Bangun daftar inline sederhana dari kata yang dipisah spasi."""
    items: list[dict[str, Any]] = []
    for index, word in enumerate(text.split()):
        if index:
            items.append(_space())
        items.append(_str(word))
    return items


def _caption(text: str) -> list[dict[str, Any]]:
    """Bangun pasangan caption Pandoc ``[shortCaption, blocks]``."""
    return [None, [{"t": "Plain", "c": _inlines(text)}]]


def _table(text: str) -> dict[str, Any]:
    """Bangun node ``Table`` minimal dengan caption."""
    return {
        "t": "Table",
        "c": [
            ["", [], []],
            _caption(text),
            [],
            [["", [], []], []],
            [],
            [["", [], []], []],
        ],
    }


def _figure(text: str) -> dict[str, Any]:
    """Bangun node ``Figure`` minimal dengan caption."""
    return {"t": "Figure", "c": [["", [], []], _caption(text), []]}


def _header(level: int, text: str) -> dict[str, Any]:
    """Bangun node ``Header`` dengan teks inline."""
    return {"t": "Header", "c": [level, ["", [], []], _inlines(text)]}


def _equation(source: str, number: str = "") -> dict[str, Any]:
    """Bangun paragraf persamaan display dengan nomor literal opsional."""
    inlines: list[dict[str, Any]] = [
        {"t": "Math", "c": [{"t": "DisplayMath"}, source]},
    ]
    if number:
        inlines.extend([{"t": "Space"}, _str(number)])
    return {"t": "Para", "c": inlines}


def _equation_div(source: str, number: str = "", *, inline: bool = False) -> dict[str, Any]:
    """Bangun ``Div`` bergaya ``Equation`` dengan satu paragraf persamaan."""
    math_type = "InlineMath" if inline else "DisplayMath"
    inlines: list[dict[str, Any]] = [{"t": "Math", "c": [{"t": math_type}, source]}]
    if inline:
        inlines.append({"t": "RawInline", "c": ["openxml", "<w:r><w:tab/></w:r>"]})
    elif number:
        inlines.append(_space())
    if number:
        inlines.append(_str(number))
    return {
        "t": "Div",
        "c": [
            ["", [], [["custom-style", "Equation"]]],
            [{"t": "Para", "c": inlines}],
        ],
    }


def _inline_math(source: str = "x") -> dict[str, Any]:
    """Bangun inline matematika tanpa tipe display."""
    return {"t": "Math", "c": [{"t": "InlineMath"}, source]}


def _marker(name: str) -> dict[str, Any]:
    """Bangun blok marker daftar sebagai komentar HTML."""
    return {"t": "RawBlock", "c": ["html", f"<!-- {name} -->"]}


def _document(*blocks: dict[str, Any]) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal."""
    return {
        "pandoc-api-version": [1, 23, 1, 2],
        "meta": {},
        "blocks": list(blocks),
    }


def _title_metadata() -> dict[str, Any]:
    """Bangun metadata judul daftar yang wajib ada saat marker aktif."""
    return {
        "titles": {
            "tables": "DAFTAR TABEL",
            "figures": "DAFTAR GAMBAR",
            "equations": "DAFTAR PERSAMAAN",
            "appendices": "DAFTAR LAMPIRAN",
        }
    }


def _context() -> dict[str, Any]:
    """Bangun konteks filter dengan metadata judul."""
    return {"metadata": _title_metadata()}


def _raw_texts(value: object) -> list[str]:
    """Kumpulkan seluruh isi blok dan inline OOXML mentah."""
    if isinstance(value, dict):
        tag = value.get("t")
        content = value.get("c")
        found: list[str] = []
        if (
            tag in {"RawBlock", "RawInline"}
            and isinstance(content, list)
            and len(content) > 1
            and isinstance(content[1], str)
        ):
            found.append(content[1])
        for item in value.values():
            found.extend(_raw_texts(item))
        return found
    if isinstance(value, list):
        return [text for item in value for text in _raw_texts(item)]
    return []


def _strings(value: object) -> list[str]:
    """Kumpulkan teks ``Str`` dari AST untuk memeriksa caption yang tersisa."""
    if isinstance(value, dict):
        found = [value.get("c")] if value.get("t") == "Str" else []
        for item in value.values():
            found.extend(_strings(item))
        return [text for text in found if isinstance(text, str)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def _titles(document: dict[str, Any]) -> list[str]:
    """Ambil judul daftar sesuai urutan kemunculan blok."""
    names = ("DAFTAR TABEL", "DAFTAR GAMBAR", "DAFTAR PERSAMAAN", "DAFTAR LAMPIRAN")
    found: list[str] = []
    for text in _raw_texts(document):
        for name in names:
            if f">{name}<" in text:
                found.append(name)
                break
    return found


def _instructions(document: dict[str, Any], prefix: str) -> list[str]:
    """Ambil isi instruksi field yang diawali ``prefix``."""
    return [text for text in _raw_texts(document) if prefix in text]


def _count(document: dict[str, Any], needle: str) -> int:
    """Hitung kemunculan teks pada seluruh fragmen OOXML."""
    return sum(text.count(needle) for text in _raw_texts(document))


def test_two_tables_and_two_figures_get_one_tc_each() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _table("Tabel 2.1 Data"),
        _table("Tabel 2.2 Hasil"),
        _figure("Gambar 2.1 Diagram"),
        _figure("Gambar 2.2 Alur"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "Tabel 2.1 Data"') == 1
    assert _count(result, 'TC "Tabel 2.2 Hasil"') == 1
    assert _count(result, 'TC "Gambar 2.1 Diagram"') == 1
    assert _count(result, 'TC "Gambar 2.2 Alur"') == 1
    assert _count(result, '\\f "Table" \\l 1') == 2
    assert _count(result, '\\f "Figure" \\l 1') == 2
    assert _count(result, "TC ") == 4
    assert _count(result, "<w:vanish/>") == 4
    assert _count(result, 'w:val="ListHeading"') == 2
    assert _count(result, 'w:val="TableofFigures"') == 2


def test_layout_table_caption_has_no_tc_or_list_entry() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("tabel-transparan"),
        _table("Tata letak"),
        _table("Tabel 1.1 Data"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "Tata letak"') == 0
    assert _count(result, 'TC "Tabel 1.1 Data"') == 1
    assert _count(result, "TC ") == 1
    assert "Tata letak" in " ".join(_strings(result))


def test_canonical_order_ignores_marker_order() -> None:
    document = _document(
        _marker("daftar-lampiran"),
        _marker("daftar-persamaan"),
        _marker("daftar-gambar"),
        _marker("daftar-tabel"),
        _table("Tabel 3.1 Data"),
        _figure("Gambar 3.1 Diagram"),
        _equation("x = y", "(3.1)"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    assert _titles(result) == [
        "DAFTAR TABEL",
        "DAFTAR GAMBAR",
        "DAFTAR PERSAMAAN",
        "DAFTAR LAMPIRAN",
    ]
    assert _count(result, "<!-- daftar-") == 0


def test_every_list_title_starts_on_new_page() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-persamaan"),
        _marker("daftar-lampiran"),
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
        _equation("x = y", "(1.1)"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    raw = "".join(_raw_texts(result))
    for title in (
        "DAFTAR TABEL",
        "DAFTAR GAMBAR",
        "DAFTAR PERSAMAAN",
        "DAFTAR LAMPIRAN",
    ):
        heading = (
            f'<w:pStyle w:val="ListHeading"/><w:pageBreakBefore/></w:pPr><w:r><w:t>{title}</w:t>'
        )
        assert heading in raw
    assert _count(result, "<w:pageBreakBefore/>") == 4


def test_duplicate_markers_render_one_list_with_one_page_break() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-tabel"),
        _table("Tabel 1.1 Data"),
    )

    result = lists.apply(document, _context())

    assert _titles(result) == ["DAFTAR TABEL"]
    assert _count(result, "<w:pageBreakBefore/>") == 1
    assert _count(result, "TOC ") == 1


def test_missing_marker_inserts_nothing() -> None:
    document = _document(
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
        _equation("x = y", "(1.1)"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    assert result == document
    assert _count(result, "TC ") == 0
    assert _count(result, "TOC ") == 0
    assert _count(result, "<w:pageBreakBefore/>") == 0


def test_missing_title_is_rejected_when_marker_is_present() -> None:
    document = _document(_marker("daftar-tabel"), _table("Tabel 1.1 Data"))

    with pytest.raises(FilterError, match="LIST-TITLE") as error:
        lists.apply(document, {})

    assert error.value.code == "LIST-TITLE"
    assert "titles.tables" in error.value.message


def test_second_apply_is_idempotent() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-lampiran"),
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
        _header(1, "Lampiran 1 Data"),
    )

    first = lists.apply(document, _context())
    second = lists.apply(first, {})

    assert second == first
    assert _count(second, "<w:pageBreakBefore/>") == 3


def test_tc_is_written_once_per_caption_on_repeat() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _table("Tabel 1.1 Data"),
    )

    first = lists.apply(document, _context())
    second = lists.apply(first, {})

    assert _count(second, 'TC "Tabel 1.1 Data"') == 1
    assert _count(second, "TC ") == 1
    assert _titles(second) == ["DAFTAR TABEL"]


def test_caption_with_existing_tc_is_not_duplicated() -> None:
    table = _table("Tabel 1.1 Data")
    caption_blocks = table["c"][1][1]
    caption_blocks[0]["c"].append(
        {
            "t": "RawInline",
            "c": [
                "openxml",
                '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                '<w:r><w:instrText xml:space="preserve"> TC "Lama" \\f "Tabel" \\l 1 '
                "</w:instrText></w:r>"
                '<w:r><w:fldChar w:fldCharType="end"/></w:r>',
            ],
        }
    )
    document = _document(_marker("daftar-tabel"), table)

    result = lists.apply(document, _context())

    assert _count(result, "TC ") == 1
    assert _count(result, 'TC "Lama"') == 1
    assert _count(result, 'TC "Tabel 1.1 Data"') == 0


def test_equation_uses_literal_number_for_tc() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        _equation("x = y", "(2.1)"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "(2.1)" \\f "Equation" \\l 1') == 1
    assert _titles(result) == ["DAFTAR PERSAMAAN"]


def test_equation_inside_div_gets_one_tc() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        _equation_div("x = y", "(2.1)"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "(2.1)" \\f "Equation" \\l 1') == 1
    assert _count(result, "TC ") == 1


def test_numbered_equation_div_with_inline_math_gets_one_tc() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        _equation_div("x = y", "(2.1)", inline=True),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "(2.1)" \\f "Equation" \\l 1') == 1
    assert _count(result, "TC ") == 1


def test_two_equations_inside_divs_get_two_tc() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        _equation_div("x = y", "(2.1)"),
        _equation_div("a = b", "(2.2)"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "(2.1)" \\f "Equation" \\l 1') == 1
    assert _count(result, 'TC "(2.2)" \\f "Equation" \\l 1') == 1
    assert _count(result, "TC ") == 2


def test_equation_div_tc_is_not_duplicated_on_repeat() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        _equation_div("x = y", "(2.1)"),
        _equation_div("a = b", "(2.2)"),
    )

    first = lists.apply(document, _context())
    repeated = lists.apply(
        {**first, "blocks": [*first["blocks"], _marker("daftar-persamaan")]},
        _context(),
    )

    assert _count(repeated, 'TC "(2.1)" \\f "Equation" \\l 1') == 1
    assert _count(repeated, 'TC "(2.2)" \\f "Equation" \\l 1') == 1
    assert _count(repeated, "TC ") == 2


def test_inline_math_is_not_counted_as_equation() -> None:
    document = _document(
        _marker("daftar-persamaan"),
        {"t": "Para", "c": [_str("Nilai"), _space(), _inline_math()]},
        {
            "t": "Div",
            "c": [
                ["", [], [["custom-style", "BodyText"]]],
                [{"t": "Para", "c": [_inline_math()]}],
            ],
        },
    )

    result = lists.apply(document, _context())

    assert _count(result, "TC ") == 0


def test_appendix_heading_gets_tc_and_list() -> None:
    document = _document(
        _marker("daftar-lampiran"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "Lampiran 1 Data" \\f "Appendix" \\l 1') == 1
    assert _titles(result) == ["DAFTAR LAMPIRAN"]
    assert _count(result, 'TOC \\f "Appendix" \\h') == 1


def test_toc_fields_use_f_switch_not_c_switch() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-persamaan"),
        _marker("daftar-lampiran"),
    )

    result = lists.apply(document, _context())

    toc_fields = _instructions(result, "TOC ")
    assert len(toc_fields) == 4
    for text in toc_fields:
        assert 'TOC \\f "' in text
        assert "\\c " not in text


def test_marker_is_case_insensitive_and_trimmed() -> None:
    document = _document(
        _marker("  DAFTAR-TABEL  "),
        _table("Tabel 1.1 Data"),
    )

    result = lists.apply(document, _context())

    assert _titles(result) == ["DAFTAR TABEL"]


def test_unknown_marker_is_ignored() -> None:
    document = _document(
        _marker("daftar-pustaka"),
        _table("Tabel 1.1 Data"),
    )

    result = lists.apply(document, _context())

    assert result == document
    assert _count(result, "TC ") == 0
