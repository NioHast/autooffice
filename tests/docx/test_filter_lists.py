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


def _context(captions: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bangun konteks filter dengan judul daftar dan label caption."""
    caption_labels = {
        "table": {"label": "Tabel"},
        "figure": {"label": "Gambar"},
        "equation": {"label": "Persamaan"},
    }
    if captions is not None:
        caption_labels.update(captions)
    return {
        "metadata": {
            "titles": {
                "tables": "DAFTAR TABEL",
                "figures": "DAFTAR GAMBAR",
                "equations": "DAFTAR PERSAMAAN",
                "appendices": "DAFTAR LAMPIRAN",
            },
            "captions": caption_labels,
        }
    }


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


def test_caption_lists_use_toc_c_with_label_identifier() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-persamaan"),
        _table("Tabel 2.1 Data"),
        _figure("Gambar 2.1 Diagram"),
        {"t": "Para", "c": [{"t": "Math", "c": [{"t": "DisplayMath"}, "x = y"]}]},
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TOC \\c "Tabel" \\h') == 1
    assert _count(result, 'TOC \\c "Gambar" \\h') == 1
    assert _count(result, 'TOC \\c "Persamaan" \\h') == 1
    assert _count(result, "TOC \\f") == 0
    assert _count(result, 'TC "') == 0


def test_custom_labels_become_toc_identifiers() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-persamaan"),
    )
    context = _context(
        {
            "table": {"label": "Grafik"},
            "figure": {"label": "Diagram"},
            "equation": {"label": "Rumus"},
        }
    )

    result = lists.apply(document, context)

    assert _count(result, 'TOC \\c "Grafik" \\h') == 1
    assert _count(result, 'TOC \\c "Diagram" \\h') == 1
    assert _count(result, 'TOC \\c "Rumus" \\h') == 1


def test_layout_table_caption_has_no_list_entry() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("tabel-transparan"),
        _table("Tata letak"),
        _table("Tabel 1.1 Data"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TOC \\c "Tabel"') == 1
    assert _count(result, "TC ") == 0
    assert "Tata letak" in " ".join(_strings(result))


def test_canonical_order_ignores_marker_order() -> None:
    document = _document(
        _marker("daftar-lampiran"),
        _marker("daftar-persamaan"),
        _marker("daftar-gambar"),
        _marker("daftar-tabel"),
        _table("Tabel 3.1 Data"),
        _figure("Gambar 3.1 Diagram"),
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


def test_missing_equation_label_is_rejected_for_equation_list() -> None:
    document = _document(_marker("daftar-persamaan"))
    context = {
        "metadata": {
            "titles": {"equations": "DAFTAR PERSAMAAN"},
            "captions": {
                "table": {"label": "Tabel"},
                "figure": {"label": "Gambar"},
            },
        }
    }

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        lists.apply(document, context)

    assert "equation" in error.value.message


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


def test_appendix_heading_gets_tc_and_list() -> None:
    document = _document(
        _marker("daftar-lampiran"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    assert _count(result, 'TC "Lampiran 1 Data" \\f "Appendix" \\l 1') == 1
    assert _titles(result) == ["DAFTAR LAMPIRAN"]
    assert _count(result, 'TOC \\f "Appendix" \\h') == 1


def test_appendix_tc_is_not_duplicated_on_repeat() -> None:
    document = _document(
        _marker("daftar-lampiran"),
        _header(1, "Lampiran 1 Data"),
    )

    first = lists.apply(document, _context())
    repeated = lists.apply(
        {**first, "blocks": [*first["blocks"], _marker("daftar-lampiran")]},
        _context(),
    )

    assert _count(repeated, 'TC "Lampiran 1 Data"') == 1
    assert _count(repeated, "TC ") == 1


def test_toc_fields_use_c_for_captions_and_f_for_appendix() -> None:
    document = _document(
        _marker("daftar-tabel"),
        _marker("daftar-gambar"),
        _marker("daftar-persamaan"),
        _marker("daftar-lampiran"),
        _header(1, "Lampiran 1 Data"),
    )

    result = lists.apply(document, _context())

    toc_fields = _instructions(result, "TOC ")
    assert len(toc_fields) == 4
    caption_fields = [text for text in toc_fields if '\\c "' in text]
    appendix_fields = [text for text in toc_fields if '\\f "Appendix"' in text]
    assert len(caption_fields) == 3
    assert len(appendix_fields) == 1
    assert all("\\f" not in text for text in caption_fields)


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
    assert _count(result, "TOC ") == 0
