"""Tes filter caption tabel dan gambar dengan field Word native."""

from typing import Any
from xml.etree import ElementTree

import pytest

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions

_ATTR: list[Any] = ["", [], []]
_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_W = f"{{{_W_NS}}}"


def _text_node(value: str) -> dict[str, Any]:
    """Bangun inline ``Str``."""
    return {"t": "Str", "c": value}


def _space_node() -> dict[str, Any]:
    """Bangun inline ``Space``."""
    return {"t": "Space", "c": []}


def _paragraph(value: str) -> dict[str, Any]:
    """Bangun blok ``Para`` dengan satu inline teks."""
    return {"t": "Para", "c": [_text_node(value)]}


def _caption(value: str) -> dict[str, Any]:
    """Bangun node ``Caption`` berisi satu paragraf teks."""
    return {"t": "Caption", "c": [None, [_paragraph(value)]]}


def _empty_caption() -> dict[str, Any]:
    """Bangun node ``Caption`` tanpa blok."""
    return {"t": "Caption", "c": [None, []]}


def _header(level: int, value: str) -> dict[str, Any]:
    """Bangun blok ``Header`` dengan level tertentu."""
    return {"t": "Header", "c": [level, list(_ATTR), [_text_node(value)]]}


def _figure(caption_node: dict[str, Any], blocks: list[Any] | None = None) -> dict[str, Any]:
    """Bangun blok ``Figure`` minimal."""
    return {"t": "Figure", "c": [list(_ATTR), caption_node, [] if blocks is None else blocks]}


def _cell(blocks: list[Any]) -> dict[str, Any]:
    """Bangun satu ``Cell`` tabel dengan blok isi."""
    return {"t": "Cell", "c": [list(_ATTR), "AlignDefault", 1, 1, blocks]}


def _table(caption_node: Any, cell_blocks: list[Any] | None = None) -> dict[str, Any]:
    """Bangun blok ``Table`` dengan satu baris isi opsional."""
    blocks = [] if cell_blocks is None else cell_blocks
    row = {"t": "Row", "c": [list(_ATTR), [_cell(blocks)]]}
    body = {"t": "TableBody", "c": [list(_ATTR), 0, [], [row], []]}
    head = {"t": "TableHead", "c": [list(_ATTR), []]}
    foot = {"t": "TableFoot", "c": [list(_ATTR), []]}
    return {"t": "Table", "c": [list(_ATTR), caption_node, [], head, [body], foot]}


def _document(blocks: list[Any], captions_meta: object = None) -> dict[str, Any]:
    """Bangun dokumen Pandoc dengan metadata caption opsional."""
    metadata: dict[str, Any] = {}
    if captions_meta is not None:
        metadata["captions"] = captions_meta
    return {"pandoc-api-version": [1, 23, 1], "meta": metadata, "blocks": blocks}


def _meta_string(value: str) -> dict[str, Any]:
    """Bangun node ``MetaString``."""
    return {"t": "MetaString", "c": value}


def _role_context(*plan: str) -> dict[str, object]:
    """Bangun konteks filter dengan metadata peran section."""
    return {"metadata": {"autooffice-roles": _meta_string(",".join(plan))}}


def _meta_bool(value: bool) -> dict[str, Any]:
    """Bangun node ``MetaBool``."""
    return {"t": "MetaBool", "c": value}


def _meta_map(values: dict[str, Any]) -> dict[str, Any]:
    """Bangun node ``MetaMap``."""
    return {"t": "MetaMap", "c": values}


def _labels(
    table: str = "Tabel",
    figure: str = "Gambar",
    separator: str | None = None,
) -> dict[str, Any]:
    """Bangun metadata caption lengkap dengan label yang dapat diganti."""
    values: dict[str, Any] = {
        "table": _meta_map({"label": _meta_string(table)}),
        "figure": _meta_map({"label": _meta_string(figure)}),
    }
    if separator is not None:
        values["separator"] = _meta_string(separator)
    return _meta_map(values)


def _caption_blocks(caption_node: object) -> list[Any]:
    """Ambil daftar blok dari node caption bertag maupun pasangan Pandoc."""
    content = caption_node.get("c") if isinstance(caption_node, dict) else caption_node
    return content[1] if isinstance(content, list) and len(content) > 1 else []


def _first_inlines(caption_node: object) -> list[Any]:
    """Ambil inline pada blok teks pertama caption."""
    for block in _caption_blocks(caption_node):
        if isinstance(block, dict) and block.get("t") in {"Para", "Plain"}:
            inlines = block.get("c")
            if isinstance(inlines, list):
                return inlines
    return []


def _raw_prefix(caption_node: object) -> str:
    """Ambil fragmen OpenXML prefix caption."""
    inlines = _first_inlines(caption_node)
    assert inlines
    assert inlines[0].get("t") == "RawInline"
    content = inlines[0].get("c")
    assert isinstance(content, list)
    assert content[0] == "openxml"
    return content[1]


def _outside_text(caption_node: object) -> str:
    """Teks terlihat di luar hasil field pada prefix caption."""
    root = ElementTree.fromstring(f'<root xmlns:w="{_W_NS}">{_raw_prefix(caption_node)}</root>')
    parts: list[str] = []
    depth = 0
    for element in root.iter():
        if element.tag == _W + "fldChar":
            kind = element.get(_W + "fldCharType")
            if kind == "begin":
                depth += 1
            elif kind == "end" and depth:
                depth -= 1
            continue
        if element.tag == _W + "t" and depth == 0:
            parts.append(element.text or "")
    return "".join(parts)


def _field_instructions(caption_node: object) -> list[str]:
    """Instruksi field pada prefix caption."""
    root = ElementTree.fromstring(f'<root xmlns:w="{_W_NS}">{_raw_prefix(caption_node)}</root>')
    return ["".join(element.itertext()).strip() for element in root.iter(_W + "instrText")]


def _caption_title(caption_node: object) -> str:
    """Teks judul setelah inline prefix, atau seluruh inline tanpa prefix."""
    inlines = _first_inlines(caption_node)
    start = 1 if inlines and inlines[0].get("t") == "RawInline" else 0
    parts: list[str] = []
    for inline in inlines[start:]:
        tag = inline.get("t") if isinstance(inline, dict) else None
        if tag == "Str":
            parts.append(str(inline.get("c")))
        elif tag == "Space":
            parts.append(" ")
    return "".join(parts)


def _top_level_captions(blocks: list[Any]) -> list[dict[str, Any]]:
    """Ambil node caption tabel dan gambar pada level blok teratas."""
    return [block["c"][1] for block in blocks if block.get("t") in {"Table", "Figure"}]


def _prefix_visible_text(caption_node: object) -> str:
    """Teks prefix termasuk hasil cache field."""
    root = ElementTree.fromstring(f'<root xmlns:w="{_W_NS}">{_raw_prefix(caption_node)}</root>')
    return "".join(element.text or "" for element in root.iter(_W + "t"))


def _caption_visible_text(caption_node: object) -> str:
    """Teks caption lengkap dengan cache field, atau judulnya bila tanpa prefix."""
    inlines = _first_inlines(caption_node)
    if inlines and inlines[0].get("t") == "RawInline":
        return _prefix_visible_text(caption_node) + _caption_title(caption_node)
    return _caption_title(caption_node)


def _top_level_texts(blocks: list[Any]) -> list[str]:
    """Teks caption tabel dan gambar pada level blok teratas."""
    return [_caption_visible_text(caption) for caption in _top_level_captions(blocks)]


def _find_nodes(value: object, tag: str) -> list[dict[str, Any]]:
    """Kumpulkan semua node bertag tertentu secara rekursif."""
    found: list[dict[str, Any]] = []
    if isinstance(value, list):
        for item in value:
            found.extend(_find_nodes(item, tag))
        return found
    if not isinstance(value, dict):
        return found
    if value.get("t") == tag:
        found.append(value)
    for child in value.values():
        found.extend(_find_nodes(child, tag))
    return found


def test_caption_prefix_uses_arabic_chapter_and_seq_field() -> None:
    document = _document(
        [
            _header(1, "Pendahuluan"),
            _header(2, "Subbab"),
            _table(_caption("Pertama")),
            _table(_caption("Kedua")),
            _header(1, "Pembahasan"),
            _table(_caption("Ketiga")),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Tabel 1. ", "Tabel 1. ", "Tabel 2. "]
    assert [_caption_title(node) for node in nodes] == ["Pertama", "Kedua", "Ketiga"]
    assert [_field_instructions(node) for node in nodes] == [
        ["SEQ Tabel \\s 1"],
        ["SEQ Tabel \\s 1"],
        ["SEQ Tabel \\s 1"],
    ]


def test_figure_and_table_use_their_own_labels() -> None:
    document = _document(
        [
            _header(1, "Bab"),
            _figure(_caption("Diagram")),
            _table(_caption("Data")),
            _figure(_caption("Skema")),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Gambar 1. ", "Tabel 1. ", "Gambar 1. "]
    assert [_field_instructions(node)[0] for node in nodes] == [
        "SEQ Gambar \\s 1",
        "SEQ Tabel \\s 1",
        "SEQ Gambar \\s 1",
    ]


def test_figure_inside_table_cell_is_untouched() -> None:
    inner = _figure(_caption("Logo"))
    document = _document([_header(1, "Bab"), _table(_caption("Data"), [inner])], _labels())

    result = captions.apply(document, {})

    figures = _find_nodes(result, "Figure")
    assert len(figures) == 1
    assert _caption_title(figures[0]["c"][1]) == "Logo"
    assert _outside_text(_top_level_captions(result["blocks"])[0]) == "Tabel 1. "


def test_nested_table_inside_cell_is_untouched() -> None:
    inner = _table(_caption("Dalam"))
    document = _document([_header(1, "Bab"), _table(_caption("Luar"), [inner])], _labels())

    result = captions.apply(document, {})

    tables = _find_nodes(result, "Table")
    assert [_caption_title(table["c"][1]) for table in tables] == ["Luar", "Dalam"]
    assert _outside_text(tables[0]["c"][1]) == "Tabel 1. "


def test_untagged_pandoc_caption_pair_is_supported() -> None:
    document = _document(
        [
            _header(1, "Bab"),
            _table([None, [_paragraph("Data")]]),
            _figure([None, [_paragraph("Diagram")]]),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Tabel 1. ", "Gambar 1. "]
    assert [_caption_title(node) for node in nodes] == ["Data", "Diagram"]


def test_labels_and_separator_come_from_metadata() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data")), _figure(_caption("Diagram"))],
        _labels("Tab", "Gbr", ": "),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Tab 1.: ", "Gbr 1.: "]
    assert [_caption_title(node) for node in nodes] == ["Data", "Diagram"]


def test_separator_defaults_to_single_space() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data")), _figure(_caption("Diagram"))],
        _labels(),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Tabel 1. ", "Gambar 1. "]


def test_context_metadata_can_supply_caption_labels() -> None:
    context = {"metadata": {"captions": _labels("Tab", "Gbr")}}
    document = _document([_header(1, "Bab"), _table(_caption("Data"))])

    result = captions.apply(document, context)

    assert _outside_text(_top_level_captions(result["blocks"])[0]) == "Tab 1. "


def test_filter_writes_one_field_and_no_styleref() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], _labels())

    result = captions.apply(document, {})

    node = _top_level_captions(result["blocks"])[0]
    raw = _raw_prefix(node)
    assert raw.count("SEQ Tabel") == 1
    assert "STYLEREF" not in raw
    assert _outside_text(node) == "Tabel 1. "
    assert _caption_title(node) == "Data"


def test_table_source_prefix_is_rejected() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Tabel 1.1 Data"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-TEXT-PREFIX") as error:
        captions.apply(document, {})

    assert error.value.code == "CAPTION-TEXT-PREFIX"
    assert "Tabel 1.1" in error.value.message
    assert "tulis judul saja" in error.value.message


def test_caption_with_chapter_only_prefix_is_rejected() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Tabel 1. Hasil"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-TEXT-PREFIX") as error:
        captions.apply(document, {})

    assert error.value.code == "CAPTION-TEXT-PREFIX"
    assert "Tabel 1" in error.value.message


def test_second_apply_is_rejected_with_prefix_error() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], _labels())

    written = captions.apply(document, {})

    with pytest.raises(FilterError, match="CAPTION-TEXT-PREFIX") as error:
        captions.apply(written, {})

    assert error.value.code == "CAPTION-TEXT-PREFIX"


def test_english_source_prefix_is_rejected() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Table 1.1 Data"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-TEXT-PREFIX") as error:
        captions.apply(document, {})

    assert error.value.code == "CAPTION-TEXT-PREFIX"


def test_figure_source_prefix_with_colon_is_rejected() -> None:
    document = _document([_header(1, "Bab"), _figure(_caption("Gambar:2.3 Diagram"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-TEXT-PREFIX") as error:
        captions.apply(document, {})

    assert error.value.code == "CAPTION-TEXT-PREFIX"


def test_label_without_number_is_allowed() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Tabel kebenaran data"))], _labels())

    result = captions.apply(document, {})

    node = _top_level_captions(result["blocks"])[0]
    assert _outside_text(node) == "Tabel 1. "
    assert _caption_title(node) == "Tabel kebenaran data"


def test_figure_3d_title_is_allowed() -> None:
    document = _document([_header(1, "Bab"), _figure(_caption("Gambar 3D"))], _labels())

    result = captions.apply(document, {})

    node = _top_level_captions(result["blocks"])[0]
    assert _outside_text(node) == "Gambar 1. "
    assert _caption_title(node) == "Gambar 3D"


def test_empty_caption_is_left_empty() -> None:
    document = _document(
        [
            _header(1, "Bab"),
            _table(_empty_caption()),
            _figure(_empty_caption()),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    nodes = _top_level_captions(result["blocks"])
    assert [_first_inlines(node) for node in nodes] == [[], []]


def test_code_and_math_are_untouched() -> None:
    code_block = {"t": "CodeBlock", "c": [list(_ATTR), "Tabel 1.1"]}
    code_inline = {"t": "Code", "c": [list(_ATTR), "Gambar 1.1"]}
    math_inline = {"t": "Math", "c": ["InlineMath", "x^2"]}
    paragraph = {"t": "Para", "c": [code_inline, _space_node(), math_inline]}
    document = _document(
        [_header(1, "Bab"), code_block, paragraph, _table(_caption("Data"))],
        _labels(),
    )

    result = captions.apply(document, {})

    assert result["blocks"][1] == code_block
    assert result["blocks"][2] == paragraph
    assert _outside_text(_top_level_captions(result["blocks"])[0]) == "Tabel 1. "


@pytest.mark.parametrize(
    "marker",
    ["<!-- tabel-transparan -->", "<!-- TABEL-TRANSPARAN -->"],
)
def test_layout_table_caption_is_not_numbered(marker: str) -> None:
    document = _document(
        [
            _header(1, "Bab"),
            {"t": "RawBlock", "c": ["html", marker]},
            _table(_caption("Tata letak")),
            _table(_caption("Data")),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    assert _top_level_texts(result["blocks"]) == ["Tata letak", "Tabel 1.1 Data"]


def test_disabled_captions_leave_document_unchanged() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _meta_bool(False),
    )

    result = captions.apply(document, {})

    assert result == document


def test_disabled_map_without_labels_is_accepted() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _meta_map({"enabled": _meta_bool(False)}),
    )

    result = captions.apply(document, {})

    assert result == document


def test_missing_caption_labels_are_rejected() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Data"))])

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        captions.apply(document, {})

    assert "table.label" in error.value.message
    assert "figure.label" in error.value.message


def test_missing_figure_label_is_rejected() -> None:
    config = _meta_map({"table": _meta_map({"label": _meta_string("Tabel")})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        captions.apply(document, {})

    assert "figure.label" in error.value.message
    assert "table.label" not in error.value.message


def test_captions_true_without_labels_is_rejected() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], _meta_bool(True))

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        captions.apply(document, {})

    assert "table.label" in error.value.message
    assert "figure.label" in error.value.message


def test_front_and_back_headings_do_not_increment_chapter() -> None:
    document = _document(
        [
            *(_header(1, f"Front {number}") for number in range(1, 6)),
            _header(1, "Bab Satu"),
            _table(_caption("Pertama")),
            _header(1, "Bab Dua"),
            _table(_caption("Kedua")),
            _header(1, "Lampiran"),
        ],
        _labels(),
    )

    result = captions.apply(
        document,
        _role_context("front", "front", "front", "front", "front", "body", "body", "back"),
    )

    nodes = _top_level_captions(result["blocks"])
    assert [_outside_text(node) for node in nodes] == ["Tabel 1. ", "Tabel 2. "]


def test_h1_resets_caption_cache_and_h2_keeps_ordinal() -> None:
    document = _document(
        [
            _header(1, "Bab satu"),
            _table(_caption("A")),
            _header(2, "Subbab"),
            _table(_caption("B")),
            _header(1, "Bab dua"),
            _table(_caption("C")),
        ],
        _labels(),
    )

    result = captions.apply(document, {})

    assert _top_level_texts(result["blocks"]) == [
        "Tabel 1.1 A",
        "Tabel 1.2 B",
        "Tabel 2.1 C",
    ]


def test_appendix_h1_resets_ordinal_but_keeps_body_chapter() -> None:
    document = _document(
        [
            _header(1, "Bab"),
            _table(_caption("Body satu")),
            _table(_caption("Body dua")),
            _header(1, "Lampiran"),
            _table(_caption("Lampiran")),
        ],
        _labels(),
    )

    result = captions.apply(document, _role_context("body", "back"))

    assert _top_level_texts(result["blocks"]) == [
        "Tabel 1.1 Body satu",
        "Tabel 1.2 Body dua",
        "Tabel 1.1 Lampiran",
    ]


def test_caption_before_first_body_chapter_is_rejected() -> None:
    document = _document([_header(1, "Lembar Pengesahan"), _table(_caption("Data"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-NUMBER") as error:
        captions.apply(document, _role_context("front"))

    assert error.value.code == "CAPTION-NUMBER"


def test_caption_before_first_chapter_is_rejected() -> None:
    document = _document([_table(_caption("Data"))], _labels())

    with pytest.raises(FilterError, match="CAPTION-NUMBER") as error:
        captions.apply(document, {})

    assert error.value.code == "CAPTION-NUMBER"


def test_unknown_caption_label_key_is_rejected() -> None:
    config = _meta_map({"table": _meta_map({"name": _meta_string("Tabel")})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-UNKNOWN-KEY") as error:
        captions.apply(document, {})

    assert error.value.code == "CONFIG-UNKNOWN-KEY"


def test_unknown_caption_config_key_is_rejected() -> None:
    config = _meta_map(
        {
            "table": _meta_map({"label": _meta_string("Tabel")}),
            "figure": _meta_map({"label": _meta_string("Gambar")}),
            "prefix": _meta_string("x"),
        }
    )
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-UNKNOWN-KEY") as error:
        captions.apply(document, {})

    assert error.value.code == "CONFIG-UNKNOWN-KEY"


def test_non_boolean_enabled_is_rejected() -> None:
    config = _meta_map(
        {
            "enabled": _meta_string("true"),
            "table": _meta_map({"label": _meta_string("Tabel")}),
            "figure": _meta_map({"label": _meta_string("Gambar")}),
        }
    )
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-TYPE") as error:
        captions.apply(document, {})

    assert error.value.code == "CONFIG-TYPE"


def test_non_text_label_is_rejected() -> None:
    config = _meta_map({"table": _meta_map({"label": _meta_bool(True)})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-TYPE") as error:
        captions.apply(document, {})

    assert error.value.code == "CONFIG-TYPE"


def test_duplicate_caption_labels_are_rejected() -> None:
    config = _meta_map(
        {
            "table": _meta_map({"label": _meta_string("Tabel")}),
            "figure": _meta_map({"label": _meta_string("tabel")}),
        }
    )
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CAPTION-CONFIG") as error:
        captions.apply(document, {})

    assert "duplikat" in error.value.message


def test_multi_token_label_is_rejected() -> None:
    config = _meta_map({"table": _meta_map({"label": _meta_string("Tabel Data")})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-TYPE") as error:
        captions.apply(document, {})

    assert "satu token" in error.value.message


def test_non_text_separator_is_rejected() -> None:
    config = _meta_map(
        {
            "table": _meta_map({"label": _meta_string("Tabel")}),
            "figure": _meta_map({"label": _meta_string("Gambar")}),
            "separator": _meta_bool(True),
        }
    )
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)

    with pytest.raises(FilterError, match="CONFIG-TYPE") as error:
        captions.apply(document, {})

    assert error.value.code == "CONFIG-TYPE"
