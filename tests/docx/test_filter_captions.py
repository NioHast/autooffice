"""Tes filter caption tabel dan gambar."""

from typing import Any

import pytest

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions, meta

_ATTR: list[Any] = ["", [], []]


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


def _caption_text(caption_node: object) -> str:
    """Ambil teks satu node ``Caption`` bertag maupun pasangan Pandoc."""
    content = caption_node.get("c") if isinstance(caption_node, dict) else caption_node
    blocks = content[1] if isinstance(content, list) and len(content) > 1 else []
    return meta.as_text({"t": "MetaBlocks", "c": blocks})


def _top_level_texts(blocks: list[Any]) -> list[str]:
    """Ambil teks caption tabel dan gambar pada level blok teratas."""
    texts: list[str] = []
    for block in blocks:
        if block.get("t") in {"Table", "Figure"}:
            texts.append(_caption_text(block["c"][1]))
    return texts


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


def test_chapter_number_resets_per_chapter_and_uses_ordinal() -> None:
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

    assert _top_level_texts(result["blocks"]) == [
        "Tabel 1.1 Pertama",
        "Tabel 1.2 Kedua",
        "Tabel 2.1 Ketiga",
    ]


def test_figure_counter_is_independent_from_table_counter() -> None:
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

    assert _top_level_texts(result["blocks"]) == [
        "Gambar 1.1 Diagram",
        "Tabel 1.1 Data",
        "Gambar 1.2 Skema",
    ]


def test_figure_inside_table_cell_is_untouched() -> None:
    inner = _figure(_caption("Logo"))
    document = _document([_header(1, "Bab"), _table(_caption("Data"), [inner])], _labels())

    result = captions.apply(document, {})

    figures = _find_nodes(result, "Figure")
    assert len(figures) == 1
    assert _caption_text(figures[0]["c"][1]) == "Logo"
    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Data"]


def test_nested_table_inside_cell_is_untouched() -> None:
    inner = _table(_caption("Dalam"))
    document = _document([_header(1, "Bab"), _table(_caption("Luar"), [inner])], _labels())

    result = captions.apply(document, {})

    tables = _find_nodes(result, "Table")
    assert [_caption_text(table["c"][1]) for table in tables] == ["Tabel 1.1 Luar", "Dalam"]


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

    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Data", "Gambar 1.1 Diagram"]


def test_labels_and_separator_come_from_metadata() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data")), _figure(_caption("Diagram"))],
        _labels("Tab", "Gbr", ": "),
    )

    result = captions.apply(document, {})

    assert _top_level_texts(result["blocks"]) == ["Tab: 1.1 Data", "Gbr: 1.1 Diagram"]


def test_separator_defaults_to_single_space() -> None:
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data")), _figure(_caption("Diagram"))],
        _labels(),
    )

    result = captions.apply(document, {})

    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Data", "Gambar 1.1 Diagram"]


def test_context_metadata_can_supply_caption_labels() -> None:
    context = {"metadata": {"captions": _labels("Tab", "Gbr")}}
    document = _document([_header(1, "Bab"), _table(_caption("Data"))])

    result = captions.apply(document, context)

    assert _top_level_texts(result["blocks"]) == ["Tab 1.1 Data"]


def test_filter_writes_prefix_once() -> None:
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], _labels())

    result = captions.apply(document, {})

    text = _top_level_texts(result["blocks"])[0]
    assert text == "Tabel 1.1 Data"
    assert text.count("Tabel") == 1
    assert text.count("1.1") == 1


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

    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Tabel kebenaran data"]


def test_figure_3d_title_is_allowed() -> None:
    document = _document([_header(1, "Bab"), _figure(_caption("Gambar 3D"))], _labels())

    result = captions.apply(document, {})

    assert _top_level_texts(result["blocks"]) == ["Gambar 1.1 Gambar 3D"]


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

    assert _top_level_texts(result["blocks"]) == ["", ""]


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
    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Data"]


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
    assert _top_level_texts(result["blocks"]) == ["Data"]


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

    assert _top_level_texts(result["blocks"]) == ["Tabel 1.1 Pertama", "Tabel 2.1 Kedua"]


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
