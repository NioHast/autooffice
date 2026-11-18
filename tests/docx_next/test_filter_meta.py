"""Tes helper pembacaan metadata Pandoc."""

from autooffice.docx_next.filter import meta


def _string(text: object) -> dict[str, object]:
    """Bangun node ``MetaString`` untuk pengujian."""
    return {"t": "MetaString", "c": text}


def _inlines(*items: object) -> dict[str, object]:
    """Bangun node ``MetaInlines`` dari daftar inline."""
    return {"t": "MetaInlines", "c": list(items)}


def _blocks(*items: object) -> dict[str, object]:
    """Bangun node ``MetaBlocks`` dari daftar blok."""
    return {"t": "MetaBlocks", "c": list(items)}


def test_get_returns_node_and_default_for_missing_key() -> None:
    title = _string("Judul")
    metadata = {"title": title}

    assert meta.get(metadata, "title") is title
    assert meta.get(metadata, "subtitle") is None
    assert meta.get(metadata, "subtitle", "bawaan") == "bawaan"
    assert meta.get(None, "title", "bawaan") == "bawaan"
    assert meta.get("bukan mapping", "title") is None


def test_as_text_decodes_meta_string_and_plain_text() -> None:
    assert meta.as_text(_string("Halo")) == "Halo"
    assert meta.as_text("Halo") == "Halo"
    assert meta.as_text(_string(3), "bawaan") == "bawaan"


def test_as_text_joins_inline_nodes() -> None:
    value = _inlines(
        {"t": "Str", "c": "Halo"},
        {"t": "Space"},
        {"t": "Emph", "c": [{"t": "Str", "c": "dunia"}]},
        {"t": "Space"},
        {"t": "Code", "c": [["", [], []], "x = 1"]},
        {"t": "SoftBreak"},
        {"t": "Str", "c": "lagi"},
    )

    assert meta.as_text(value) == "Halo dunia x = 1 lagi"


def test_as_text_handles_formatted_and_linked_inlines() -> None:
    value = _inlines(
        {"t": "Strong", "c": [{"t": "Str", "c": "tebal"}]},
        {"t": "Space"},
        {"t": "Math", "c": ["InlineMath", "x^2"]},
        {"t": "Space"},
        {"t": "RawInline", "c": ["tex", "\\alpha"]},
        {"t": "Space"},
        {
            "t": "Link",
            "c": [["", [], []], [{"t": "Str", "c": "tautan"}], ["", ""]],
        },
        {"t": "Space"},
        {"t": "Quoted", "c": ["DoubleQuote", [{"t": "Str", "c": "kutip"}]]},
        {"t": "LineBreak"},
        {"t": "Str", "c": "baris"},
        {"t": "Note", "c": [{"t": "Para", "c": [{"t": "Str", "c": "catatan"}]}]},
    )

    assert meta.as_text(value) == "tebal x^2 \\alpha tautan kutip\nbariscatatan"


def test_as_text_renders_meta_blocks() -> None:
    value = _blocks(
        {"t": "Para", "c": [{"t": "Str", "c": "Satu"}, {"t": "Space"}, {"t": "Str", "c": "dua"}]},
        {"t": "Header", "c": [2, ["", [], []], [{"t": "Str", "c": "Judul"}]]},
        {"t": "CodeBlock", "c": [["", [], []], "kode"]},
        {"t": "BlockQuote", "c": [{"t": "Para", "c": [{"t": "Str", "c": "kutip"}]}]},
        {
            "t": "BulletList",
            "c": [
                [{"t": "Para", "c": [{"t": "Str", "c": "satu"}]}],
                [{"t": "Para", "c": [{"t": "Str", "c": "dua"}]}],
            ],
        },
        {"t": "LineBlock", "c": [[{"t": "Str", "c": "baris satu"}], [{"t": "Str", "c": "dua"}]]},
    )

    assert meta.as_text(value) == (
        "Satu dua\n\nJudul\n\nkode\n\nkutip\n\nsatu\n\ndua\n\nbaris satu\ndua"
    )


def test_as_text_returns_default_for_unexpected_values() -> None:
    assert meta.as_text(12, "bawaan") == "bawaan"
    assert meta.as_text({"t": "MetaBool", "c": True}, "bawaan") == "bawaan"
    assert meta.as_text({"t": "MetaInlines", "c": "bukan list"}, "bawaan") == "bawaan"
    assert meta.as_text({"t": "MetaBlocks", "c": "bukan list"}, "bawaan") == "bawaan"
    assert meta.as_text(_inlines()) == ""


def test_malformed_inline_and_block_nodes_are_ignored() -> None:
    assert meta.as_text(_inlines(3, {"t": "TidakDikenal"})) == ""
    assert meta.as_text(_inlines("teks")) == "teks"
    assert meta.as_text(_inlines({"t": "Code", "c": []})) == ""
    assert meta.as_text(_inlines({"t": "Link", "c": []})) == ""
    assert meta.as_text(_inlines({"t": "Note", "c": "bukan blok"})) == ""
    assert meta.as_text(_blocks({"t": "Header", "c": []})) == ""
    assert meta.as_text(_blocks({"t": "LineBlock", "c": "bukan list"})) == ""
    assert meta.as_text(_blocks(3)) == ""


def test_as_bool_decodes_meta_bool_and_text_booleans() -> None:
    assert meta.as_bool({"t": "MetaBool", "c": True}) is True
    assert meta.as_bool({"t": "MetaBool", "c": False}) is False
    assert meta.as_bool(True) is True
    assert meta.as_bool("true") is True
    assert meta.as_bool(" FALSE ") is False
    assert meta.as_bool(_string("true")) is True
    assert meta.as_bool(_inlines({"t": "Str", "c": "false"})) is False


def test_as_bool_returns_default_for_unexpected_values() -> None:
    assert meta.as_bool(None) is False
    assert meta.as_bool("yes") is False
    assert meta.as_bool(1) is False
    assert meta.as_bool({"t": "MetaBool", "c": "true"}) is False
    assert meta.as_bool("bukan bool", True) is True


def test_as_int_decodes_numbers_from_metadata_nodes() -> None:
    assert meta.as_int(3) == 3
    assert meta.as_int("42") == 42
    assert meta.as_int(_string("-7")) == -7
    assert meta.as_int(_inlines({"t": "Str", "c": "12"})) == 12


def test_as_int_returns_default_for_unexpected_values() -> None:
    assert meta.as_int(None) == 0
    assert meta.as_int(True) == 0
    assert meta.as_int("3.5") == 0
    assert meta.as_int(object(), 9) == 9


def test_as_list_decodes_meta_list_and_plain_list() -> None:
    first = _string("satu")
    second = _string("dua")
    value = {"t": "MetaList", "c": [first, second]}

    assert meta.as_list(value) == [first, second]
    assert meta.as_list(["bebas"]) == ["bebas"]
    assert meta.as_list(None) == []
    assert meta.as_list(_string("bukan list")) == []


def test_as_map_decodes_meta_map_and_plain_mapping() -> None:
    content = {"judul": _string("Contoh"), "aktif": {"t": "MetaBool", "c": True}}
    value = {"t": "MetaMap", "c": content}

    assert meta.as_map(value) == content
    assert meta.as_map({"bebas": 1}) == {"bebas": 1}
    assert meta.as_map(None) == {}
    assert meta.as_map(_string("bukan map")) == {}
    assert meta.as_map({1: "kunci bukan teks"}) == {}


def test_helpers_return_defaults_for_missing_values() -> None:
    assert meta.get({}, "kunci") is None
    assert meta.as_text(None) == ""
    assert meta.as_bool(None) is False
    assert meta.as_int(None) == 0
    assert meta.as_map(None) == {}
    assert meta.as_list(None) == []


def test_helpers_do_not_raise_for_wrong_types() -> None:
    assert meta.as_text(object(), "bawaan") == "bawaan"
    assert meta.as_bool(object(), True) is True
    assert meta.as_int(object(), 7) == 7
    assert meta.as_map(object()) == {}
    assert meta.as_list(object()) == []
