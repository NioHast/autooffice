"""Pembacaan nilai metadata JSON Pandoc untuk transformasi filter.

Metadata Pandoc disimpan sebagai pohon ``MetaValue`` bertag ``t`` dengan isi
``c``. Modul ini menyatukan decoding nilai tersebut agar filter tidak
mengimplementasikan pembacaan sendiri-sendiri. Semua fungsi bersifat murni:
nilai yang hilang atau bertipe tak terduga dikembalikan sebagai default, bukan
sebagai exception.
"""

from collections.abc import Mapping

__all__ = ["as_bool", "as_int", "as_list", "as_map", "as_text", "get"]

_INLINE_WRAPPERS = frozenset(
    {
        "Emph",
        "SmallCaps",
        "Strikeout",
        "Strong",
        "Subscript",
        "Superscript",
        "Underline",
    }
)
_INLINE_SECOND = frozenset({"Cite", "Image", "Link", "Quoted", "Span"})
_PLAIN_BLOCKS = frozenset({"Para", "Plain"})
_LITERAL_BLOCKS = frozenset({"CodeBlock", "RawBlock"})


def get(meta: object, key: str, default: object = None) -> object:
    """Ambil nilai mentah ``key`` dari mapping metadata Pandoc."""
    if not isinstance(meta, Mapping):
        return default
    return meta.get(key, default)


def as_text(value: object, default: str = "") -> str:
    """Decode nilai metadata menjadi teks biasa."""
    tag = _tag(value)
    if tag == "MetaString":
        content = _content(value)
        return content if isinstance(content, str) else default
    if tag == "MetaInlines":
        content = _content(value)
        return _inlines_text(content) if isinstance(content, list) else default
    if tag == "MetaBlocks":
        content = _content(value)
        return _blocks_text(content) if isinstance(content, list) else default
    if isinstance(value, str):
        return value
    return default


def as_bool(value: object, default: bool = False) -> bool:
    """Decode nilai metadata menjadi bool."""
    if isinstance(value, bool):
        return value
    tag = _tag(value)
    if tag == "MetaBool":
        content = _content(value)
        return content if isinstance(content, bool) else default
    normalized = _scalar_text(value).strip().casefold()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    return default


def as_int(value: object, default: int = 0) -> int:
    """Decode nilai metadata menjadi int, atau default bila bukan angka."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    text = _scalar_text(value).strip()
    if not text:
        return default
    try:
        return int(text)
    except ValueError:
        return default


def as_map(value: object) -> dict[str, object]:
    """Decode ``MetaMap`` menjadi dict biasa; nilai lain menjadi dict kosong."""
    tag = _tag(value)
    if tag is not None and tag != "MetaMap":
        return {}
    content = _content(value) if tag == "MetaMap" else value
    if not isinstance(content, Mapping):
        return {}
    return {key: item for key, item in content.items() if isinstance(key, str)}


def as_list(value: object) -> list[object]:
    """Decode ``MetaList`` menjadi list biasa; nilai lain menjadi list kosong."""
    tag = _tag(value)
    if tag is not None and tag != "MetaList":
        return []
    content = _content(value) if tag == "MetaList" else value
    if not isinstance(content, list):
        return []
    return list(content)


def _tag(value: object) -> str | None:
    """Kembalikan tag node Pandoc, atau None bila bukan node bertag."""
    if isinstance(value, Mapping):
        tag = value.get("t")
        if isinstance(tag, str):
            return tag
    return None


def _content(value: object) -> object:
    """Kembalikan isi ``c`` sebuah node Pandoc."""
    if isinstance(value, Mapping):
        return value.get("c")
    return None


def _scalar_text(value: object) -> str:
    """Teks dari string biasa atau nilai metadata berskalar."""
    if isinstance(value, str):
        return value
    if _tag(value) in {"MetaString", "MetaInlines"}:
        return as_text(value)
    return ""


def _second_text(content: object) -> str:
    """Ambil elemen teks kedua dari isi node berpasangan."""
    if isinstance(content, list) and len(content) > 1 and isinstance(content[1], str):
        return content[1]
    return ""


def _third_inlines(content: object) -> str:
    """Ambil elemen inline ketiga dari isi node seperti ``Header``."""
    if isinstance(content, list) and len(content) > 2:
        return _inlines_text(content[2])
    return ""


def _inlines_text(value: object) -> str:
    """Gabungkan teks seluruh inline menjadi satu string."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_inlines_text(item) for item in value)
    tag = _tag(value)
    content = _content(value)
    if tag == "Str":
        return content if isinstance(content, str) else ""
    if tag in {"Space", "SoftBreak"}:
        return " "
    if tag == "LineBreak":
        return "\n"
    if tag in {"Code", "Math", "RawInline"}:
        return _second_text(content)
    if tag in _INLINE_WRAPPERS:
        return _inlines_text(content)
    if tag in _INLINE_SECOND:
        return _second_inlines(content)
    if tag == "Note":
        return _blocks_text(content)
    return ""


def _second_inlines(content: object) -> str:
    """Ambil daftar inline kedua dari isi node seperti ``Link``."""
    if isinstance(content, list) and len(content) > 1:
        return _inlines_text(content[1])
    return ""


def _lines_text(value: object) -> str:
    """Gabungkan baris ``LineBlock`` dengan newline tunggal."""
    if not isinstance(value, list):
        return ""
    return "\n".join(_inlines_text(line) for line in value)


def _blocks_text(value: object) -> str:
    """Gabungkan teks blok dengan satu baris kosong sebagai pemisah."""
    if not isinstance(value, list):
        return ""
    parts = (_block_text(item) for item in value)
    return "\n\n".join(part for part in parts if part)


def _block_text(value: object) -> str:
    """Ambil teks satu blok, termasuk blok bersarang."""
    if isinstance(value, list):
        return _blocks_text(value)
    tag = _tag(value)
    content = _content(value)
    if tag in _PLAIN_BLOCKS:
        return _inlines_text(content)
    if tag in _LITERAL_BLOCKS:
        return _second_text(content)
    if tag == "Header":
        return _third_inlines(content)
    if tag == "LineBlock":
        return _lines_text(content)
    if isinstance(value, Mapping):
        return _block_text(content)
    return ""
