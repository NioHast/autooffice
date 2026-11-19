"""Kontrak filter caption: label config, nomor bab, dan tulis sekali.

Kasus di modul ini menjalankan implementasi nyata: label wajib dibaca dari
metadata ``captions``, nomor memakai bentuk ``bab.urut`` yang direset per bab,
dan caption sumber yang sudah memuat label dan nomor ditolak dengan
``CAPTION-TEXT-PREFIX``. Invarian menjaga satu prefix per caption, keunikan
nomor, serta isi ``Code`` dan ``CodeBlock`` yang tidak boleh berubah.
"""

from typing import Any

from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant
from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions, meta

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


def _caption_texts(document: dict[str, Any]) -> list[str]:
    """Ambil teks seluruh caption sesuai urutan traversal."""
    texts: list[str] = []
    for caption in _caption_nodes(document.get("blocks")):
        content = caption.get("c") if isinstance(caption, dict) else caption
        blocks = content[1] if isinstance(content, list) and len(content) > 1 else []
        texts.append(meta.as_text({"t": "MetaBlocks", "c": blocks}))
    return texts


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
        "Tab: 1.1 Data",
        "Gbr: 1.1 Diagram",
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
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1.1 Pertama", "Tabel 2.1 Kedua"]


def _gets_single_prefix() -> bool:
    """Caption baru mendapat satu prefix label dan nomor."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    text = _caption_texts(captions.apply(document, {}))[0]
    return text == "Tabel 1.1 Data" and text.count("Tabel") == 1 and text.count("1.1") == 1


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
    return _caption_texts(captions.apply(document, {})) == [
        "Tabel 1.1 Pertama",
        "Tabel 1.2 Kedua",
        "Gambar 1.1 Diagram",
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
        and _caption_texts(result) == ["Tabel 1.1 Data"]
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
    text = _caption_texts(captions.apply(document, {}))[0]
    return text.count("Tabel") == 1 and text.count("1.1") == 1


def _unique_number() -> bool:
    """Nomor caption tabel dalam satu bab tidak boleh berulang."""
    document = _document(
        [
            _header(1, "Bab"),
            _table(_caption("Pertama")),
            _table(_caption("Kedua")),
        ],
        _default_config_map(),
    )
    texts = _caption_texts(captions.apply(document, {}))
    numbers = [text.split(" ", 2)[1] for text in texts]
    return len(numbers) == len(set(numbers))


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
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1.1 Data"]


def _missing_separator_uses_space() -> bool:
    """Tanpa kunci ``separator``, label dan nomor dipisah satu spasi."""
    document = _document(
        [_header(1, "Bab"), _table(_caption("Data"))],
        _default_config_map(),
    )
    return _caption_texts(captions.apply(document, {})) == ["Tabel 1.1 Data"]


CONTRACT = Contract(
    lane="2.1-captions",
    scope=(
        "src/autooffice/docx/filter/captions.py",
        "tests/docx/test_filter_captions.py",
    ),
    implemented=True,
    invariants=(
        Invariant("single_prefix", _single_prefix),
        Invariant("unique_number", _unique_number),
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
