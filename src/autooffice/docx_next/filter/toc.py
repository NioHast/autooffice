"""Transformasi daftar isi dari marker HTML menjadi field TOC native.

Marker ``<!-- daftar-isi -->`` pada ``RawBlock`` HTML diganti paragraf judul
bergaya ``TOCHeading`` dan satu ``RawBlock`` OpenXML berisi field ``TOC`` tanpa
cache hasil. Judul wajib berasal dari ``titles.toc`` di ``document.md``; tidak
ada judul cadangan di kode. Bila marker tidak ada, daftar isi disisipkan
sebelum ``Header`` pertama. Transformasi bersifat murni dan idempoten: dokumen
yang sudah memuat field TOC tidak memperoleh judul atau field kedua.
"""

import re
from collections.abc import Mapping
from typing import Any
from xml.etree import ElementTree

from ..errors import FilterError
from . import meta

__all__ = ["TOC_METADATA_KEY", "apply"]

MARKER_PATTERN = re.compile(r"^<!--[ \t]*daftar-isi[ \t]*-->$", re.IGNORECASE)
# Kunci metadata khusus pipeline; tidak memakai ``toc`` agar Pandoc tidak
# menulis daftar isi bawaannya sendiri.
TOC_METADATA_KEY = "autooffice-toc"
TITLES_KEY = "titles"
TITLE_KEY = "toc"
FIELD_INSTRUCTION = r'TOC \o "1-3" \h \z \u'
TOC_SWITCHES = frozenset({r"\c", r"\f"})
W_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NAMESPACE}}}"
_XML_PREFIX = f'<root xmlns:w="{W_NAMESPACE}">'
_XML_SUFFIX = "</root>"
_FIELD_OPENXML = (
    "<w:p>"
    '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
    f'<w:r><w:instrText xml:space="preserve">{FIELD_INSTRUCTION}</w:instrText></w:r>'
    '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
    '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    "</w:p>"
)


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Ganti marker daftar isi atau sisipkan field TOC sebelum Header pertama."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list):
        return document
    metadata = context.get("metadata")
    markers = _marker_indexes(blocks)
    if not meta.as_bool(meta.get(metadata, TOC_METADATA_KEY), True):
        return _remove_blocks(document, blocks, markers)
    if _has_toc_field(blocks):
        return _remove_blocks(document, blocks, markers)
    if not markers and not any(_is_header(block) for block in blocks):
        return document
    replacement = (_title_block(_read_title(metadata)), _field_block())
    if markers:
        return _replace_markers(document, blocks, markers, replacement)
    return _insert_before_header(document, blocks, replacement)


def _read_title(metadata: object) -> str:
    """Baca ``titles.toc`` dari metadata; judul wajib ada dan tidak kosong."""
    titles = meta.as_map(meta.get(metadata, TITLES_KEY))
    value = titles.get(TITLE_KEY)
    if value is None:
        raise FilterError("TOC-TITLE", "judul daftar isi wajib diisi di 'titles.toc'")
    title = meta.as_text(value).strip()
    if not title:
        raise FilterError("TOC-TITLE", "'titles.toc' harus teks tidak kosong")
    return title


def _title_block(title: str) -> dict[str, Any]:
    """Bangun paragraf judul dengan Span bergaya ``TOCHeading``."""
    return {
        "t": "Para",
        "c": [
            {
                "t": "Span",
                "c": [
                    ["", [], [["custom-style", "TOCHeading"]]],
                    _text_inlines(title),
                ],
            }
        ],
    }


def _text_inlines(text: str) -> list[dict[str, str]]:
    """Pecah teks menjadi inline ``Str`` dan ``Space`` yang kanonis."""
    inlines: list[dict[str, str]] = []
    for position, word in enumerate(text.split()):
        if position:
            inlines.append({"t": "Space"})
        inlines.append({"t": "Str", "c": word})
    return inlines


def _field_block() -> dict[str, Any]:
    """Bangun ``RawBlock`` OpenXML berisi field TOC tanpa cache hasil."""
    return {"t": "RawBlock", "c": ["openxml", _FIELD_OPENXML]}


def _marker_indexes(blocks: list[Any]) -> list[int]:
    """Kumpulkan indeks blok yang berupa marker daftar isi aktif."""
    return [index for index, block in enumerate(blocks) if _is_marker(block)]


def _is_marker(block: object) -> bool:
    """True bila blok adalah ``RawBlock`` HTML berisi marker daftar isi."""
    content = _rawblock_content(block, "html")
    return content is not None and MARKER_PATTERN.fullmatch(content.strip()) is not None


def _is_header(block: object) -> bool:
    """True bila blok adalah ``Header``."""
    return isinstance(block, dict) and block.get("t") == "Header"


def _rawblock_content(block: object, block_format: str) -> str | None:
    """Ambil teks ``RawBlock`` dengan format tertentu, atau None."""
    if not isinstance(block, dict) or block.get("t") != "RawBlock":
        return None
    content = block.get("c")
    if not isinstance(content, list) or len(content) != 2:
        return None
    actual_format, text = content
    if actual_format != block_format or not isinstance(text, str):
        return None
    return text


def _remove_blocks(
    document: dict[str, Any],
    blocks: list[Any],
    indexes: list[int],
) -> dict[str, Any]:
    """Kembalikan dokumen tanpa blok pada indeks yang dipilih."""
    if not indexes:
        return document
    removed = set(indexes)
    kept = [block for index, block in enumerate(blocks) if index not in removed]
    return {**document, "blocks": kept}


def _replace_markers(
    document: dict[str, Any],
    blocks: list[Any],
    markers: list[int],
    replacement: tuple[dict[str, Any], dict[str, Any]],
) -> dict[str, Any]:
    """Ganti marker pertama dengan judul dan field; buang marker lain."""
    first = markers[0]
    extras = set(markers[1:])
    result: list[Any] = []
    for index, block in enumerate(blocks):
        if index == first:
            result.extend(replacement)
        elif index not in extras:
            result.append(block)
    return {**document, "blocks": result}


def _insert_before_header(
    document: dict[str, Any],
    blocks: list[Any],
    replacement: tuple[dict[str, Any], dict[str, Any]],
) -> dict[str, Any]:
    """Sisipkan judul dan field sebelum ``Header`` pertama."""
    position = next(
        (index for index, block in enumerate(blocks) if _is_header(block)),
        None,
    )
    if position is None:
        return document
    result = [*blocks[:position], *replacement, *blocks[position:]]
    return {**document, "blocks": result}


def _has_toc_field(blocks: list[Any]) -> bool:
    """True bila dokumen sudah memuat tepat satu field TOC utama."""
    count = 0
    for block in blocks:
        text = _rawblock_content(block, "openxml")
        if text is not None:
            count += _toc_fields_in_rawblock(text)
    if count > 1:
        raise FilterError("TOC-FIELD", "dokumen memuat lebih dari satu field TOC")
    return count == 1


def _toc_fields_in_rawblock(text: str) -> int:
    """Hitung field TOC utama pada satu ``RawBlock`` OpenXML."""
    if "instrText" not in text:
        return 0
    try:
        root = ElementTree.fromstring(f"{_XML_PREFIX}{text}{_XML_SUFFIX}")
    except ElementTree.ParseError as error:
        if "TOC" in text:
            raise FilterError("TOC-FIELD", f"field TOC tidak dapat diparse: {error}") from error
        return 0
    count = sum(1 for element in root.iter(W + "instrText") if _is_toc_instruction(element.text))
    if count:
        _require_complete_field(root)
    return count


def _is_toc_instruction(text: str | None) -> bool:
    """True bila teks ``instrText`` adalah field TOC utama, bukan daftar caption."""
    if not isinstance(text, str):
        return False
    tokens = text.split()
    if not tokens or tokens[0].casefold() != "toc":
        return False
    return not any(token.casefold() in TOC_SWITCHES for token in tokens)


def _require_complete_field(root: ElementTree.Element) -> None:
    """Pastikan field TOC memuat rangkaian ``fldChar`` yang lengkap."""
    types = [element.get(W + "fldCharType") for element in root.iter(W + "fldChar")]
    if types != ["begin", "separate", "end"]:
        raise FilterError(
            "TOC-FIELD",
            "field TOC wajib memuat fldChar begin, separate, dan end",
        )
