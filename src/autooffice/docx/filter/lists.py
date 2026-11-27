r"""Transformasi daftar tabel, gambar, persamaan, dan lampiran.

Filter mengganti marker daftar dengan judul dan field ``TOC \f``, lalu menulis
field ``TC`` tersembunyi pada caption tabel isi/gambar, paragraf persamaan, dan
heading lampiran. Caption tabel layout tidak diberi ``TC`` sehingga tidak
muncul di daftar tabel; teks pendampingnya dibiarkan. Judul daftar wajib
berasal dari ``titles`` di ``document.md``;
tidak ada judul cadangan di kode. Nomor caption ditulis literal oleh filter
caption, bukan field ``SEQ``, sehingga daftar memakai ``TC`` dan ``TOC \f``;
``TOC \c`` tidak dapat menemukan caption tanpa field ``SEQ``.

Satu caption atau persamaan menghasilkan tepat satu field ``TC``. Paragraf
persamaan ditelusuri sampai ke dalam ``Div`` dan wadah blok lain. Node yang
sudah memuat field ``TC`` tidak menerima field kedua, sehingga filter aman
dijalankan ulang.
"""

import re
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import meta
from autooffice.docx.filter.equations import EQUATION_STYLE
from autooffice.docx.filter.markers import is_layout_marker
from autooffice.docx.reference_styles import LIST_HEADING_STYLE

__all__ = ["CATEGORIES", "ListSpec", "apply", "category_spec"]

_MARKER_PATTERN = re.compile(r"<!--\s*(?P<name>[A-Za-z0-9_-]+)\s*-->")
_APPENDIX_PATTERN = re.compile(r"^Lampiran\s+\d+\b", re.IGNORECASE)
_STYLE = LIST_HEADING_STYLE
_ENTRY_STYLE = "TableofFigures"
_TITLES_KEY = "titles"
_TEXT_BLOCKS = frozenset({"Plain", "Para"})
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


@dataclass(frozen=True)
class ListSpec:
    r"""Satu kategori daftar dengan marker dan identifier TC.

    ``identifier`` adalah nama kategori internal field ``TC``/``TOC \f``.
    Nilainya sengaja bahasa Inggris karena tidak pernah tampil di dokumen dan
    bukan teks tampilan yang boleh di-hardcode.
    """

    key: str
    marker: str
    identifier: str
    block_tags: tuple[str, ...]


CATEGORIES: tuple[ListSpec, ...] = (
    ListSpec("tables", "daftar-tabel", "Table", ("Table",)),
    ListSpec("figures", "daftar-gambar", "Figure", ("Figure",)),
    ListSpec("equations", "daftar-persamaan", "Equation", ("Para", "Plain")),
    ListSpec("appendices", "daftar-lampiran", "Appendix", ("Header",)),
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
    """Tambahkan daftar dan field ``TC`` hanya untuk marker yang hadir."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return document
    markers = _marker_positions(blocks)
    if not markers:
        return document
    requested = tuple(spec for spec in CATEGORIES if spec.key in markers)
    titles = _read_titles(context, requested)
    result: dict[str, Any] = deepcopy(document)
    working = result.get("blocks")
    if not isinstance(working, list):
        return document
    for spec in requested:
        _add_category_fields(working, spec)
    rendered = _render_lists(working, markers, requested, titles)
    result["blocks"] = rendered
    return result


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
    """Tambahkan field ``TC`` untuk satu kategori daftar."""
    if spec.key in {"tables", "figures"}:
        _add_caption_fields(blocks, spec)
    elif spec.key == "equations":
        _add_equation_fields(blocks, spec)
    else:
        _add_appendix_fields(blocks, spec)


def _add_caption_fields(blocks: list[Any], spec: ListSpec) -> None:
    """Tambahkan field ``TC`` pada caption tabel isi atau gambar."""
    for index, block in enumerate(blocks):
        if _tag(block) not in spec.block_tags:
            continue
        previous = blocks[index - 1] if index else None
        if _tag(block) == "Table" and is_layout_marker(previous):
            continue
        caption = _caption_blocks(block)
        if caption is None:
            continue
        text = _blocks_text(caption)
        if text:
            _append_tc(caption, text, spec)


def _caption_blocks(block: object) -> list[Any] | None:
    """Kembalikan daftar blok caption dari node Table atau Figure."""
    content = _content(block)
    if not isinstance(content, list) or len(content) < 2:
        return None
    caption = content[1]
    if not isinstance(caption, list) or len(caption) < 2:
        return None
    caption_blocks = caption[1]
    return caption_blocks if isinstance(caption_blocks, list) else None


def _append_tc(blocks: list[Any], text: str, spec: ListSpec) -> bool:
    """Tambahkan satu field ``TC`` ke paragraf caption terakhir."""
    if _contains_tc(blocks):
        return False
    inlines = _last_inlines(blocks)
    if inlines is None:
        return False
    inlines.append(_tc_inline(text, spec))
    return True


def _last_inlines(blocks: list[Any]) -> list[Any] | None:
    """Kembalikan daftar inline pada blok teks terakhir."""
    for block in reversed(blocks):
        if _tag(block) in _TEXT_BLOCKS:
            content = _content(block)
            if isinstance(content, list):
                return content
    return None


def _add_equation_fields(blocks: list[Any], spec: ListSpec) -> None:
    """Tambahkan satu field ``TC`` pada setiap paragraf persamaan display."""
    _visit_equation_blocks(blocks, spec, in_equation_div=False)


def _visit_equation_blocks(value: object, spec: ListSpec, *, in_equation_div: bool) -> None:
    """Telusuri wadah blok dan beri ``TC`` pada setiap paragraf persamaan."""
    if isinstance(value, list):
        for item in value:
            _visit_equation_blocks(item, spec, in_equation_div=in_equation_div)
        return
    if not isinstance(value, dict):
        return
    tag = _tag(value)
    if tag in _TEXT_BLOCKS:
        _add_equation_tc(value, spec, in_equation_div=in_equation_div)
        return
    if tag not in {"BlockQuote", "Div"}:
        return
    content = _content(value)
    children = _div_children(content) if tag == "Div" else content
    nested = tag == "Div" and _is_equation_div(content)
    _visit_equation_blocks(children, spec, in_equation_div=nested)


def _add_equation_tc(block: object, spec: ListSpec, *, in_equation_div: bool) -> None:
    """Tambahkan ``TC`` bila paragraf memuat persamaan display atau persamaan bernomor."""
    inlines = _content(block)
    if not isinstance(inlines, list):
        return
    if not _has_display_math(inlines) and not (in_equation_div and _has_inline_math(inlines)):
        return
    if _contains_tc(block):
        return
    number = _normalize(_inlines_text(inlines))
    inlines.append(_tc_inline(number, spec))


def _div_children(content: object) -> object:
    """Ambil daftar blok anak ``Div``, atau isi apa adanya bila bentuknya asing."""
    if isinstance(content, list) and len(content) == 2:
        return content[1]
    return content


def _is_equation_div(content: object) -> bool:
    """True bila atribut ``Div`` memakai ``custom-style`` ``Equation``."""
    if not isinstance(content, list) or len(content) != 2:
        return False
    return _style_name(content[0]) == EQUATION_STYLE


def _style_name(attributes: object) -> str | None:
    """Cari nilai ``custom-style`` pada atribut node Pandoc."""
    if not isinstance(attributes, list) or len(attributes) != 3:
        return None
    pairs = attributes[2]
    if not isinstance(pairs, list):
        return None
    for pair in pairs:
        if (
            isinstance(pair, list)
            and len(pair) == 2
            and pair[0] == "custom-style"
            and isinstance(pair[1], str)
        ):
            return pair[1]
    return None


def _has_display_math(inlines: list[Any]) -> bool:
    """True bila paragraf memuat matematika display."""
    return _has_math(inlines, "DisplayMath")


def _has_inline_math(inlines: list[Any]) -> bool:
    """True bila paragraf memuat matematika inline."""
    return _has_math(inlines, "InlineMath")


def _has_math(inlines: list[Any], math_type: str) -> bool:
    """True bila salah satu inline ``Math`` memakai tipe yang dicari."""
    for node in inlines:
        if _tag(node) != "Math":
            continue
        content = _content(node)
        if not isinstance(content, list) or not content:
            continue
        kind = content[0]
        if _tag(kind) == math_type:
            return True
    return False


def _add_appendix_fields(blocks: list[Any], spec: ListSpec) -> None:
    """Tambahkan field ``TC`` pada heading lampiran bernomor."""
    for block in blocks:
        if _tag(block) not in spec.block_tags:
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
) -> list[Any]:
    """Ganti marker dengan daftar pada anchor yang menjaga urutan kanonik."""
    anchors = _canonical_anchors(markers, requested)
    groups: dict[int, list[Any]] = {}
    for spec in requested:
        groups.setdefault(anchors[spec.key], []).append(_list_block(spec, titles[spec.key]))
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


def _list_block(spec: ListSpec, title: str) -> dict[str, Any]:
    r"""Bangun blok OOXML berisi judul daftar dan field ``TOC \f``."""
    escaped_title = _xml_text(title)
    instruction = _xml_text(f'TOC \\f "{spec.identifier}" \\h')
    xml = (
        f'<w:p><w:pPr><w:pStyle w:val="{_STYLE}"/><w:pageBreakBefore/></w:pPr>'
        f"<w:r><w:t>{escaped_title}</w:t></w:r></w:p>"
        f'<w:p><w:pPr><w:pStyle w:val="{_ENTRY_STYLE}"/></w:pPr>'
        f"{_field_xml(instruction, hidden=False)}</w:p>"
    )
    return {"t": "RawBlock", "c": ["openxml", xml]}


def _field_xml(instruction: str, *, hidden: bool) -> str:
    """Bangun rangkaian run field kompleks beserta hasil cache kosong."""
    result_run = "<w:rPr><w:vanish/></w:rPr>" if hidden else ""
    return (
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve"> {instruction} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"<w:r>{result_run}<w:t/></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


def _tc_inline(text: str, spec: ListSpec) -> dict[str, Any]:
    """Bangun inline OOXML field ``TC`` tersembunyi untuk satu entri daftar."""
    instruction = f'TC "{_field_quote(text)}" \\f "{spec.identifier}" \\l 1'
    return {
        "t": "RawInline",
        "c": ["openxml", _field_xml(_xml_text(instruction), hidden=True)],
    }


def _xml_text(value: str) -> str:
    """Escape teks agar aman di dalam elemen XML mentah."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _field_quote(value: str) -> str:
    """Escape isi argumen field Word dengan kutip ganda."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _blocks_text(blocks: list[Any]) -> str:
    """Gabungkan teks blok caption menjadi satu baris ternormalisasi."""
    parts: list[str] = []
    for block in blocks:
        if _tag(block) not in _TEXT_BLOCKS:
            continue
        part = _inlines_text(_content(block))
        if part:
            parts.append(part)
    return _normalize(" ".join(parts))


def _inlines_text(value: object) -> str:
    """Gabungkan teks inline tanpa XML mentah dan tanpa sumber matematika."""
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
    if tag in _INLINE_WRAPPERS:
        return _inlines_text(content)
    if tag in _INLINE_SECOND:
        return _second_inlines(content)
    if tag == "Note":
        return _blocks_text(content) if isinstance(content, list) else ""
    return ""


def _second_text(content: object) -> str:
    """Ambil elemen teks kedua dari isi node berpasangan."""
    if isinstance(content, list) and len(content) > 1 and isinstance(content[1], str):
        return content[1]
    return ""


def _second_inlines(content: object) -> str:
    """Ambil daftar inline kedua dari isi node seperti ``Link``."""
    if isinstance(content, list) and len(content) > 1:
        return _inlines_text(content[1])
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
