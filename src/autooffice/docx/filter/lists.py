r"""Transformasi daftar tabel, gambar, persamaan, dan lampiran.

Filter mengganti marker daftar dengan judul dan field ``TOC \c`` untuk tabel,
gambar, serta persamaan. Identifier ``\c`` berasal dari label caption di
``document.md``, sama dengan identifier field ``SEQ`` yang ditulis filter
caption dan persamaan. Caption tabel layout tidak menerima field ``SEQ`` dari
filter caption, sehingga tidak muncul di daftar tabel; teks pendampingnya
dibiarkan. Daftar lampiran tetap memakai field ``TC`` tersembunyi pada heading
lampiran dan ``TOC \f`` karena heading bukan caption.

Judul daftar wajib berasal dari ``titles`` di ``document.md``; tidak ada judul
cadangan di kode. Heading lampiran yang sudah memuat field ``TC`` tidak
menerima field kedua, sehingga filter aman dijalankan ulang.
"""

import re
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions, meta, word_fields
from autooffice.docx.reference_styles import LIST_HEADING_STYLE

__all__ = ["CATEGORIES", "ListSpec", "apply", "category_spec"]

_MARKER_PATTERN = re.compile(r"<!--\s*(?P<name>[A-Za-z0-9_-]+)\s*-->")
_APPENDIX_PATTERN = re.compile(r"^Lampiran\s+\d+\b", re.IGNORECASE)
_STYLE = LIST_HEADING_STYLE
_ENTRY_STYLE = "TableofFigures"
_TITLES_KEY = "titles"


@dataclass(frozen=True)
class ListSpec:
    r"""Satu kategori daftar dengan marker dan switch TOC.

    ``caption_kind`` menghubungkan daftar dengan label caption yang menjadi
    identifier ``SEQ``/``TOC \c``. ``identifier`` hanya dipakai kategori bukan
    caption, yaitu lampiran, dan tidak pernah tampil di dokumen.
    """

    key: str
    marker: str
    caption_kind: str | None
    identifier: str | None
    toc_switch: str


CATEGORIES: tuple[ListSpec, ...] = (
    ListSpec("tables", "daftar-tabel", "table", None, "c"),
    ListSpec("figures", "daftar-gambar", "figure", None, "c"),
    ListSpec("equations", "daftar-persamaan", "equation", None, "c"),
    ListSpec("appendices", "daftar-lampiran", None, "Appendix", "f"),
)

_SPEC_BY_MARKER = {spec.marker: spec for spec in CATEGORIES}


def category_spec(name: str) -> ListSpec:
    """Kembalikan kategori daftar berdasarkan nama atau tolak nama asing."""
    normalized = name.strip().casefold()
    for spec in CATEGORIES:
        if spec.key == normalized:
            return spec
    raise FilterError("LIST-CATEGORY", f"kategori daftar tidak dikenal: {name}")


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Tambahkan daftar dan field hanya untuk marker yang hadir."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return document
    markers = _marker_positions(blocks)
    if not markers:
        return document
    requested = tuple(spec for spec in CATEGORIES if spec.key in markers)
    titles = _read_titles(context, requested)
    identifiers = _read_identifiers(document, context, requested)
    result: dict[str, Any] = deepcopy(document)
    working = result.get("blocks")
    if not isinstance(working, list):
        return document
    for spec in requested:
        _add_category_fields(working, spec)
    rendered = _render_lists(working, markers, requested, titles, identifiers)
    result["blocks"] = rendered
    return result


def _read_identifiers(
    document: Mapping[str, Any],
    context: Mapping[str, object],
    requested: tuple[ListSpec, ...],
) -> Mapping[str, str]:
    """Baca identifier ``TOC`` dari label caption atau identifier lampiran."""
    labels: Mapping[str, str] | None = None
    identifiers: dict[str, str] = {}
    for spec in requested:
        if spec.caption_kind is None:
            if spec.identifier is None:
                raise FilterError("LIST-CATEGORY", f"identifier daftar '{spec.key}' kosong")
            identifiers[spec.key] = spec.identifier
            continue
        if labels is None:
            labels = captions.caption_labels(document, context)
        identifier = labels.get(spec.caption_kind)
        if identifier is None:
            raise FilterError(
                "CAPTION-CONFIG",
                f"label caption '{spec.caption_kind}' wajib diisi untuk daftar '{spec.key}'",
            )
        identifiers[spec.key] = identifier
    return identifiers


def _read_titles(
    context: Mapping[str, object],
    requested: tuple[ListSpec, ...],
) -> Mapping[str, str]:
    """Baca ``titles`` dan pastikan setiap daftar yang diminta punya judul."""
    metadata = context.get("metadata")
    raw = meta.as_map(meta.get(metadata, _TITLES_KEY))
    titles: dict[str, str] = {}
    for spec in requested:
        title = meta.as_text(raw.get(spec.key)).strip()
        if not title:
            raise FilterError(
                "LIST-TITLE",
                f"judul daftar '{spec.key}' wajib diisi di 'titles.{spec.key}'",
            )
        titles[spec.key] = title
    return titles


def _marker_positions(blocks: list[Any]) -> dict[str, list[int]]:
    """Peta kategori daftar ke seluruh posisi marker di body."""
    positions: dict[str, list[int]] = {}
    for index, block in enumerate(blocks):
        spec = _marker_spec(block)
        if spec is not None:
            positions.setdefault(spec.key, []).append(index)
    return positions


def _marker_spec(block: object) -> ListSpec | None:
    """Kembalikan kategori marker HTML, atau None untuk blok lain."""
    if _tag(block) != "RawBlock":
        return None
    content = _content(block)
    if not isinstance(content, list) or len(content) < 2:
        return None
    format_name = content[0]
    text = content[1]
    if format_name != "html" or not isinstance(text, str):
        return None
    match = _MARKER_PATTERN.fullmatch(text.strip())
    if match is None:
        return None
    return _SPEC_BY_MARKER.get(match.group("name").casefold())


def _add_category_fields(blocks: list[Any], spec: ListSpec) -> None:
    """Tambahkan field ``TC`` hanya untuk kategori lampiran."""
    if spec.key == "appendices":
        _add_appendix_fields(blocks, spec)


def _add_appendix_fields(blocks: list[Any], spec: ListSpec) -> None:
    """Tambahkan field ``TC`` pada heading lampiran bernomor."""
    for block in blocks:
        if _tag(block) != "Header":
            continue
        inlines = _header_inlines(block)
        if inlines is None:
            continue
        text = _normalize(_inlines_text(inlines))
        if _APPENDIX_PATTERN.match(text) is None:
            continue
        if _contains_tc(block):
            continue
        inlines.append(_tc_inline(text, spec))


def _header_inlines(block: object) -> list[Any] | None:
    """Kembalikan daftar inline dari node ``Header``."""
    content = _content(block)
    if not isinstance(content, list) or len(content) < 3:
        return None
    inlines = content[2]
    return inlines if isinstance(inlines, list) else None


def _render_lists(
    blocks: list[Any],
    markers: Mapping[str, list[int]],
    requested: tuple[ListSpec, ...],
    titles: Mapping[str, str],
    identifiers: Mapping[str, str],
) -> list[Any]:
    """Ganti marker dengan daftar pada anchor yang menjaga urutan kanonik."""
    anchors = _canonical_anchors(markers, requested)
    groups: dict[int, list[Any]] = {}
    for spec in requested:
        groups.setdefault(anchors[spec.key], []).append(
            _list_block(spec, titles[spec.key], identifiers[spec.key])
        )
    marker_indexes = {index for positions in markers.values() for index in positions}
    rendered: list[Any] = []
    for index, block in enumerate(blocks):
        rendered.extend(groups.get(index, []))
        if index not in marker_indexes:
            rendered.append(block)
    return rendered


def _canonical_anchors(
    markers: Mapping[str, list[int]],
    requested: tuple[ListSpec, ...],
) -> dict[str, int]:
    """Petakan setiap daftar ke anchor yang tidak mundur dari daftar sebelumnya."""
    anchors: dict[str, int] = {}
    previous = -1
    for spec in requested:
        anchor = max(markers[spec.key][0], previous)
        anchors[spec.key] = anchor
        previous = anchor
    return anchors


def _list_block(spec: ListSpec, title: str, identifier: str) -> dict[str, Any]:
    r"""Bangun blok OOXML berisi judul daftar dan field ``TOC``."""
    escaped_title = _xml_text(title)
    instruction = f'TOC \\{spec.toc_switch} "{word_fields.field_quote(identifier)}" \\h'
    xml = (
        f'<w:p><w:pPr><w:pStyle w:val="{_STYLE}"/><w:pageBreakBefore/></w:pPr>'
        f"<w:r><w:t>{escaped_title}</w:t></w:r></w:p>"
        f'<w:p><w:pPr><w:pStyle w:val="{_ENTRY_STYLE}"/></w:pPr>'
        f"{word_fields.field_runs(instruction)}</w:p>"
    )
    return {"t": "RawBlock", "c": ["openxml", xml]}


def _tc_inline(text: str, spec: ListSpec) -> dict[str, Any]:
    """Bangun inline OOXML field ``TC`` tersembunyi untuk satu entri daftar."""
    identifier = spec.identifier or ""
    instruction = f'TC "{word_fields.field_quote(text)}" \\f "{identifier}" \\l 1'
    return word_fields.raw_inline(word_fields.field_runs(instruction, hidden=True))


def _xml_text(value: str) -> str:
    """Escape teks agar aman di dalam elemen XML mentah."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inlines_text(value: object) -> str:
    """Gabungkan teks inline tanpa sumber matematika."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_inlines_text(item) for item in value)
    tag = _tag(value)
    if tag is None:
        return ""
    content = _content(value)
    if tag == "Str":
        return content if isinstance(content, str) else ""
    if tag in {"Space", "SoftBreak", "LineBreak"}:
        return " "
    if tag == "Code":
        return _second_text(content)
    if tag in {"Cite", "Image", "Link", "Quoted", "Span"}:
        if isinstance(content, list) and len(content) > 1:
            return _inlines_text(content[1])
        return ""
    return _inlines_text(content)


def _second_text(content: object) -> str:
    """Ambil elemen teks kedua dari isi node berpasangan."""
    if isinstance(content, list) and len(content) > 1 and isinstance(content[1], str):
        return content[1]
    return ""


def _contains_tc(value: object) -> bool:
    """True bila node sudah memuat field ``TC`` pada inline mentah."""
    if isinstance(value, dict):
        if value.get("t") == "RawInline" and _raw_inline_has_tc(value):
            return True
        return any(_contains_tc(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_tc(item) for item in value)
    return False


def _raw_inline_has_tc(node: Mapping[str, Any]) -> bool:
    """True bila isi ``RawInline`` memuat instruksi field ``TC``."""
    content = node.get("c")
    return (
        isinstance(content, list)
        and len(content) > 1
        and isinstance(content[1], str)
        and 'TC "' in content[1]
    )


def _normalize(text: str) -> str:
    """Rapatkan seluruh whitespace menjadi satu spasi."""
    return " ".join(text.split())


def _tag(value: object) -> str | None:
    """Kembalikan tag node Pandoc, atau None bila bukan node bertag."""
    if isinstance(value, dict):
        tag = value.get("t")
        return tag if isinstance(tag, str) else None
    return None


def _content(value: object) -> object:
    """Kembalikan isi ``c`` sebuah node Pandoc."""
    if isinstance(value, dict):
        return value.get("c")
    return None
