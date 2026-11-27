"""Kontrak filter caption: label config, bab Arab, dan field SEQ.

Kasus di modul ini menjalankan implementasi nyata: label wajib dibaca dari
metadata ``captions``, nomor bab ditulis Arab dari ordinal Heading 1, dan
nomor urut menjadi field ``SEQ`` native yang direset Word pada setiap Heading 1.
Caption sumber yang sudah memuat label dan nomor ditolak dengan
``CAPTION-TEXT-PREFIX``. Invarian menjaga satu field per caption serta isi
``Code`` dan ``CodeBlock`` yang tidak boleh berubah.
"""

from typing import Any
from xml.etree import ElementTree

from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant
from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions, meta

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_W = f"{{{W_NS}}}"

_ATTR: list[Any] = ["", [], []]


def _text_node(text: str) -> dict[str, Any]:
    """Bangun inline ``Str``."""
    return {"t": "Str", "c": text}


def _space_node() -> dict[str, Any]:
    """Bangun inline ``Space``."""
    return {"t": "Space", "c": []}


def _paragraph(text: str) -> dict[str, Any]:
    """Bangun blok ``Para`` dengan satu inline teks."""
    return {"t": "Para", "c": [_text_node(text)]}


def _caption(text: str) -> dict[str, Any]:
    """Bangun node ``Caption`` berisi satu paragraf teks."""
    return {"t": "Caption", "c": [None, [_paragraph(text)]]}


def _header(level: int, text: str) -> dict[str, Any]:
    """Bangun blok ``Header`` dengan level dan teks tertentu."""
    return {"t": "Header", "c": [level, list(_ATTR), [_text_node(text)]]}


def _table(caption_node: object) -> dict[str, Any]:
    """Bangun blok ``Table`` minimal dengan caption tertentu."""
    head = {"t": "TableHead", "c": [list(_ATTR), []]}
    foot = {"t": "TableFoot", "c": [list(_ATTR), []]}
    return {"t": "Table", "c": [list(_ATTR), caption_node, [], head, [], foot]}


def _figure(caption_node: object, blocks: list[Any] | None = None) -> dict[str, Any]:
    """Bangun blok ``Figure`` minimal dengan caption dan isi tertentu."""
    return {"t": "Figure", "c": [list(_ATTR), caption_node, [] if blocks is None else blocks]}


def _document(blocks: list[Any], captions_meta: object = None) -> dict[str, Any]:
    """Bangun dokumen Pandoc dengan metadata caption opsional."""
    metadata: dict[str, Any] = {}
    if captions_meta is not None:
        metadata["captions"] = captions_meta
    return {"pandoc-api-version": [1, 23, 1], "meta": metadata, "blocks": blocks}


def _meta_string(value: str) -> dict[str, Any]:
    """Bangun node ``MetaString``."""
    return {"t": "MetaString", "c": value}


def _meta_bool(value: bool) -> dict[str, Any]:
    """Bangun node ``MetaBool``."""
    return {"t": "MetaBool", "c": value}


def _meta_map(values: dict[str, Any]) -> dict[str, Any]:
    """Bangun node ``MetaMap``."""
    return {"t": "MetaMap", "c": values}


def _caption_nodes(value: object) -> list[object]:
    """Kumpulkan semua node ``Caption`` milik tabel dan gambar."""
    found: list[object] = []
    if isinstance(value, list):
        for item in value:
            found.extend(_caption_nodes(item))
        return found
    if not isinstance(value, dict):
        return found
    if value.get("t") in {"Table", "Figure"}:
        content = value.get("c")
        if isinstance(content, list) and len(content) > 1:
            found.append(content[1])
    for child in value.values():
        found.extend(_caption_nodes(child))
    return found


def _outside_text(xml: str) -> str:
    """Teks ``w:t`` di luar hasil field pada fragmen prefix."""
    root = ElementTree.fromstring(f'<root xmlns:w="{W_NS}">{xml}</root>')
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


def _instructions(xml: str) -> list[str]:
    """Instruksi field pada fragmen prefix."""
    root = ElementTree.fromstring(f'<root xmlns:w="{W_NS}">{xml}</root>')
    return ["".join(element.itertext()).strip() for element in root.iter(_W + "instrText")]


def _caption_fields(document: dict[str, Any]) -> list[tuple[str, str, list[str]]]:
    """Ambil prefix, judul, dan instruksi field setiap caption."""
    found: list[tuple[str, str, list[str]]] = []
    for caption in _caption_nodes(document.get("blocks")):
        content = caption.get("c") if isinstance(caption, dict) else caption
        blocks = content[1] if isinstance(content, list) and len(content) > 1 else []
        target = next(
            (
                block
                for block in blocks
                if isinstance(block, dict) and block.get("t") in {"Para", "Plain"}
            ),
            None,
        )
        if target is None:
            found.append(("", "", []))
            continue
        inlines = target.get("c")
        if not isinstance(inlines, list) or not inlines:
            found.append(("", "", []))
            continue
        first = inlines[0]
        raw = first.get("c") if isinstance(first, dict) else None
        if not isinstance(raw, list) or raw[0] != "openxml" or not isinstance(raw[1], str):
            found.append(("", meta.as_text({"t": "MetaBlocks", "c": blocks}), []))
            continue
        title = meta.as_text({"t": "MetaBlocks", "c": [{"t": "Plain", "c": inlines[1:]}]})
        found.append((_outside_text(raw[1]), title, _instructions(raw[1])))
    return found


def _caption_texts(document: dict[str, Any]) -> list[str]:
    """Gabungkan prefix dan judul menjadi teks tampilan tanpa hasil field."""
    return [prefix + title for prefix, title, _ in _caption_fields(document)]


def _config_map() -> dict[str, Any]:
    """Bangun metadata caption dengan label dan separator khusus."""
    return _meta_map(
        {
            "table": _meta_map({"label": _meta_string("Tab")}),
            "figure": _meta_map({"label": _meta_string("Gbr")}),
            "separator": _meta_string(": "),
        }
    )


def _default_config_map() -> dict[str, Any]:
    """Bangun metadata caption dengan label yang sama dengan naskah contoh."""
    return _meta_map(
        {
            "table": _meta_map({"label": _meta_string("Tabel")}),
            "figure": _meta_map({"label": _meta_string("Gambar")}),
        }
    )


def _label_from_config() -> bool:
    """Label tabel dan gambar harus sama dengan nilai metadata."""
    document = _document(
        [
            _header(1, "Pendahuluan"),
            _table(_caption("Data")),
            _figure(_caption("Diagram")),
        ],
        _config_map(),
    )
    return _caption_texts(captions.apply(document, {})) == [
        "Tab 1.: Data",
        "Gbr 1.: Diagram",
    ]


def _chapter_ordinal() -> bool:
    """Nomor caption harus memakai ordinal bab, bukan urutan global."""
    document = _document(
        [
            _header(1, "Satu"),
            _table([None, [_paragraph("Pertama")]]),
            _header(1, "Dua"),
            _table([None, [_paragraph("Kedua")]]),
        ],
        _default_config_map(),
    )
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1. Pertama", "Tabel 2. Kedua"]


def _gets_single_prefix() -> bool:
    """Caption baru mendapat satu prefix label dan nomor."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    prefix, title, instructions = _caption_fields(captions.apply(document, {}))[0]
    return (
        prefix + title == "Tabel 1. Data"
        and prefix.count("Tabel") == 1
        and title == "Data"
        and instructions == [r"SEQ Tabel \s 1"]
    )


def _unique_per_kind() -> bool:
    """Dua tabel dalam satu bab harus mendapat nomor berbeda."""
    document = _document(
        [
            _header(1, "Bab"),
            _table(_caption("Pertama")),
            _table(_caption("Kedua")),
            _figure(_caption("Diagram")),
        ],
        _default_config_map(),
    )
    fields = _caption_fields(captions.apply(document, {}))
    return [prefix + title for prefix, title, _ in fields] == [
        "Tabel 1. Pertama",
        "Tabel 1. Kedua",
        "Gambar 1. Diagram",
    ] and [instructions for _, _, instructions in fields] == [
        [r"SEQ Tabel \s 1"],
        [r"SEQ Tabel \s 1"],
        [r"SEQ Gambar \s 1"],
    ]


def _code_untouched() -> bool:
    """Isi ``Code`` dan ``CodeBlock`` harus tetap sama setelah filter."""
    code_block = {"t": "CodeBlock", "c": [list(_ATTR), "Tabel 1.1"]}
    code_inline = {"t": "Code", "c": [list(_ATTR), "Gambar 1.1"]}
    paragraph = {"t": "Para", "c": [code_inline, _space_node()]}
    document = _document(
        [_header(1, "Bab"), code_block, paragraph, _table(_caption("Data"))],
        _default_config_map(),
    )
    result = captions.apply(document, {})
    return (
        result["blocks"][1] == code_block
        and result["blocks"][2] == paragraph
        and _caption_texts(result) == ["Tabel 1. Data"]
    )


def _caption_without_chapter() -> object:
    """Caption sebelum Header level 1 harus ditolak."""
    return captions.apply(
        _document([_table(_caption("Data"))], _default_config_map()),
        {},
    )


def _missing_label() -> object:
    """Map caption tanpa label gambar harus ditolak dengan daftar kunci hilang."""
    config = _meta_map({"table": _meta_map({"label": _meta_string("Tabel")})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)
    return captions.apply(document, {})


def _missing_all_labels() -> object:
    """Dokumen tanpa blok caption harus ditolak, bukan memakai label kode."""
    document = _document([_header(1, "Bab"), _table(_caption("Data"))])
    return captions.apply(document, {})


def _unknown_label() -> object:
    """Kunci label caption yang tidak dikenal harus ditolak."""
    config = _meta_map({"table": _meta_map({"name": _meta_string("Tabel")})})
    document = _document([_header(1, "Bab"), _table(_caption("Data"))], config)
    return captions.apply(document, {})


def _source_prefix_rejected() -> object:
    """Caption sumber dengan label dan nomor harus ditolak."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Tabel 1.1 Data"))],
        _default_config_map(),
    )
    return captions.apply(document, {})


def _second_apply_rejected() -> object:
    """Penerapan kedua harus ditolak, bukan menulis prefix untuk kedua kalinya."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    written = captions.apply(document, {})
    return captions.apply(written, {})


def _disabled_unchanged() -> bool:
    """``enabled: false`` mematikan caption tanpa mewajibkan label."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _meta_map({"enabled": _meta_bool(False)}),
    )
    return captions.apply(document, {}) == document


def _single_prefix() -> bool:
    """Satu caption hanya memuat satu label dan satu nomor."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    prefix, title, instructions = _caption_fields(captions.apply(document, {}))[0]
    return (
        prefix + title == "Tabel 1. Data"
        and prefix.count("Tabel") == 1
        and instructions == [r"SEQ Tabel \s 1"]
    )


def _native_seq_field() -> bool:
    """Setiap caption memuat tepat satu field SEQ dengan reset Heading 1."""
    document = _document(
        [
            _header(1, "Bab"),
            _table(_caption("Pertama")),
            _table(_caption("Kedua")),
        ],
        _default_config_map(),
    )
    fields = _caption_fields(captions.apply(document, {}))
    return all(instructions == [r"SEQ Tabel \s 1"] for _, _, instructions in fields)


def _no_code_touch() -> bool:
    """Teks di dalam ``Code`` dan ``CodeBlock`` tidak berubah."""
    code_block = {"t": "CodeBlock", "c": [list(_ATTR), "Tabel 1.1"]}
    code_inline = {"t": "Code", "c": [list(_ATTR), "Gambar 1.1"]}
    paragraph = {"t": "Para", "c": [code_inline]}
    document = _document(
        [_header(1, "Bab"), code_block, paragraph],
        _default_config_map(),
    )
    result = captions.apply(document, {})
    return bool(result["blocks"][1] == code_block and result["blocks"][2] == paragraph)


def _captions_default_to_enabled() -> bool:
    """Tanpa kunci ``enabled``, caption tetap aktif."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1. Data"]


def _missing_separator_uses_space() -> bool:
    """Tanpa kunci ``separator``, label dan nomor dipisah satu spasi."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1. Data"]


CONTRACT = Contract(
    lane="2.1-captions",
    scope=(
        "src/autooffice/docx/filter/captions.py",
        "tests/docx/test_filter_captions.py",
    ),
    implemented=True,
    invariants=(
        Invariant("single_prefix", _single_prefix),
        Invariant("native_seq_field", _native_seq_field),
        Invariant("no_code_touch", _no_code_touch),
    ),
    error_codes=(
        "CAPTION-CONFIG",
        "CAPTION-NUMBER",
        "CAPTION-NODE",
        "CAPTION-TEXT-PREFIX",
        "CONFIG-TYPE",
        "CONFIG-UNKNOWN-KEY",
    ),
    budget_ms=50,
    config=(
        ConfigKey(
            "captions.enabled",
            "document.md",
            "opsional; default true",
            "captions_default_to_enabled",
        ),
        ConfigKey(
            "captions.table.label",
            "document.md",
            "captions.enabled tidak false",
            "missing_caption_labels_are_rejected",
        ),
        ConfigKey(
            "captions.figure.label",
            "document.md",
            "captions.enabled tidak false",
            "missing_caption_labels_are_rejected",
        ),
        ConfigKey(
            "captions.separator",
            "document.md",
            "opsional; default satu spasi",
            "missing_separator_uses_space",
        ),
    ),
    literals=(),
    cases=(
        Case("caption_label_comes_from_config", _label_from_config, True),
        Case("captions_default_to_enabled", _captions_default_to_enabled, True),
        Case("missing_separator_uses_space", _missing_separator_uses_space, True),
        Case("caption_number_uses_chapter_ordinal", _chapter_ordinal, True),
        Case("caption_gets_single_prefix", _gets_single_prefix, True),
        Case("caption_number_unique_per_kind", _unique_per_kind, True),
        Case("code_block_caption_is_untouched", _code_untouched, True),
        Case("captions_disabled_leaves_document_unchanged", _disabled_unchanged, True),
        Case(
            "caption_without_chapter_number_is_rejected",
            _caption_without_chapter,
            FilterError,
            "CAPTION-NUMBER",
        ),
        Case(
            "missing_caption_label_is_rejected",
            _missing_label,
            FilterError,
            "CAPTION-CONFIG",
        ),
        Case(
            "missing_caption_labels_are_rejected",
            _missing_all_labels,
            FilterError,
            "CAPTION-CONFIG",
        ),
        Case(
            "unknown_caption_label_is_rejected", _unknown_label, FilterError, "CONFIG-UNKNOWN-KEY"
        ),
        Case(
            "caption_source_prefix_is_rejected",
            _source_prefix_rejected,
            FilterError,
            "CAPTION-TEXT-PREFIX",
        ),
        Case(
            "caption_second_apply_is_rejected",
            _second_apply_rejected,
            FilterError,
            "CAPTION-TEXT-PREFIX",
        ),
    ),
)
