r"""Penomoran persamaan tampilan per bab dengan field Word native.

Filter mengambil nomor bab dari ``Header`` level 1 berperan ``body`` pada
metadata ``autooffice-roles``, lalu mengganti nomor literal ``(bab.n)`` dengan
``(<bab Arab literal>. SEQ <identifier> \\s 1)``. Nomor bab ditulis Arab saat
build karena tidak ada switch ``STYLEREF`` yang memaksa angka Arab saat heading
memakai Romawi. Nomor urut adalah field ``SEQ`` yang direset Word pada setiap
Heading 1; filter juga mereset ordinal pada setiap Heading 1, termasuk back
matter, sedangkan nomor bab hanya naik pada Heading 1 body. Nomor ditulis
setelah tab kanan; posisi tab berasal dari style ``Equation`` di
``reference.docx``, bukan dari format langsung. Identifier berasal dari
``captions.equation.label`` di ``document.md`` dan wajib satu token. Hanya
``DisplayMath`` yang diberi nomor; ``InlineMath`` di prosa tidak disentuh.

Pandoc menulis ``DisplayMath`` sebagai ``m:oMathPara`` dan memindahkan sisa
inline paragraf ke paragraf baru. Agar nomor tetap berada pada baris persamaan,
filter menulis ulang matematika yang sama sebagai ``InlineMath``: teks LaTeX
tidak berubah, dan paragraf bergaya ``Equation`` memuat persamaan beserta
field nomornya sendiri.

Filter bekerja pada blok tingkat atas: ``Header``, ``Para``/``Plain``, dan
``Div`` bergaya ``Equation``. Blok penampung lain dibiarkan tanpa perubahan.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import captions, roles, word_fields

__all__ = ["EQUATION_STYLE", "apply"]

EQUATION_STYLE = "Equation"
TAB_MARKUP = "<w:r><w:tab/></w:r>"
NUMBER_PATTERN = re.compile(r"\(\d+\.\d+\)")
MATH_TYPES = frozenset({"DisplayMath", "InlineMath"})
PARAGRAPH_TAGS = frozenset({"Para", "Plain"})
NUMBERED = "numbered"
NUMBER_WITHOUT_TAB = "number-without-tab"


@dataclass
class _Numbering:
    """Bab aktif, H1 body, dan urutan persamaan per bab."""

    identifier: str
    chapter: int = 0
    index: int = 0
    body_headers: set[int] = field(default_factory=set)


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Ganti nomor persamaan tampilan dengan field Word native."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list) or not _has_equation_node(blocks):
        return document
    labels = captions.caption_labels(document, context)
    identifier = labels.get("equation")
    if identifier is None:
        raise FilterError(
            "CAPTION-CONFIG",
            "label caption persamaan wajib diisi: captions.equation.label",
        )
    plan = roles.role_plan(context)
    body_headers = {
        id(block)
        for _index, block, role in roles.iter_header_roles(blocks, plan)
        if role == roles.BODY_ROLE
    }
    numbering = _Numbering(identifier=identifier, body_headers=body_headers)
    updated = [
        _transform_block(block, position, numbering)
        for position, block in enumerate(blocks, start=1)
    ]
    return {**document, "blocks": updated}


def _has_equation_node(blocks: list[object]) -> bool:
    """True bila ada blok top-level yang akan diberi nomor.

    Deteksi harus sama dengan transformasi: ``Para``/``Plain`` dengan tepat
    satu ``DisplayMath`` atau ``Div`` bergaya ``Equation``. Display math di
    dalam blockquote, tabel, figure, atau catatan tidak dihitung.
    """
    for block in blocks:
        if not isinstance(block, Mapping):
            continue
        tag = block.get("t")
        if tag in PARAGRAPH_TAGS:
            if _display_math(_inlines(block)) is not None:
                return True
            continue
        content = _content(block)
        if (
            tag == "Div"
            and isinstance(content, list)
            and len(content) == 2
            and _style_name(content[0]) == EQUATION_STYLE
        ):
            return True
    return False


def _transform_block(block: object, position: int, numbering: _Numbering) -> object:
    """Terapkan penomoran pada satu blok tanpa mengubah blok lain."""
    tag = _tag(block)
    if tag == "Header":
        _update_chapter(block, numbering)
        return block
    if tag in PARAGRAPH_TAGS:
        return _transform_paragraph(block, position, numbering)
    if tag == "Div":
        return _transform_div(block, position, numbering)
    return block


def _update_chapter(block: object, numbering: _Numbering) -> None:
    """Reset ordinal pada setiap H1; naikkan nomor bab hanya pada H1 body."""
    if _header_level(block) != 1:
        return
    numbering.index = 0
    if id(block) in numbering.body_headers:
        numbering.chapter += 1


def _transform_paragraph(block: object, position: int, numbering: _Numbering) -> object:
    """Bungkus paragraf persamaan baru dengan style dan field nomor kanan."""
    inlines = _inlines(block)
    math = _display_math(inlines)
    if math is None:
        return block
    _require_chapter(numbering.chapter, position)
    numbering.index += 1
    return _equation_div(
        _numbered_inlines(
            inlines,
            math,
            numbering.chapter,
            numbering.index,
            numbering.identifier,
        ),
        _tag(block),
    )


def _transform_div(block: object, position: int, numbering: _Numbering) -> object:
    """Proses ``Div`` yang sudah memakai style ``Equation``."""
    content = _content(block)
    if not isinstance(content, list) or len(content) != 2:
        return block
    attributes, children = content
    if _style_name(attributes) != EQUATION_STYLE:
        return block
    return _transform_equation_div(block, children, position, numbering)


def _transform_equation_div(
    block: object,
    children: object,
    position: int,
    numbering: _Numbering,
) -> object:
    """Lengkapi nomor pada ``Div`` bergaya ``Equation`` atau biarkan tetap."""
    if not isinstance(children, list) or len(children) != 1:
        raise FilterError(
            "EQUATION-NODE",
            f"Div Equation pada blok {position} wajib memuat satu paragraf",
        )
    paragraph = children[0]
    tag = _tag(paragraph)
    if tag not in PARAGRAPH_TAGS:
        raise FilterError(
            "EQUATION-NODE",
            f"Div Equation pada blok {position} memuat blok {tag!r}",
        )

    inlines = _inlines(paragraph)
    state = _number_state(inlines)
    if state == NUMBER_WITHOUT_TAB:
        raise FilterError(
            "EQUATION-TAB",
            f"nomor persamaan pada blok {position} tidak didahului tab kanan",
        )
    numbering.index += 1
    if state == NUMBERED:
        return block

    math = _display_math(inlines)
    if math is None:
        raise FilterError(
            "EQUATION-NODE",
            f"Div Equation pada blok {position} tidak memuat persamaan tampilan",
        )
    _require_chapter(numbering.chapter, position)
    return _equation_div(
        _numbered_inlines(
            inlines,
            math,
            numbering.chapter,
            numbering.index,
            numbering.identifier,
        ),
        tag,
    )


def _require_chapter(chapter: int, position: int) -> None:
    """Tolak persamaan yang muncul sebelum bab pertama."""
    if chapter == 0:
        raise FilterError(
            "EQUATION-CHAPTER",
            f"persamaan pada blok {position} tidak berada di bawah Header level 1",
        )


def _equation_div(inlines: list[Any], tag: str | None) -> dict[str, Any]:
    """Bungkus paragraf dalam ``Div`` dengan atribut ``custom-style``."""
    block_tag = tag if tag in PARAGRAPH_TAGS else "Para"
    attributes = ["", [], [["custom-style", EQUATION_STYLE]]]
    return {"t": "Div", "c": [attributes, [{"t": block_tag, "c": inlines}]]}


def _numbered_inlines(
    inlines: list[Any],
    math: object,
    chapter: int,
    ordinal: int,
    identifier: str,
) -> list[Any]:
    """Salin inline paragraf dan tambahkan tab serta field nomor di kanan."""
    converted = _inline_copy(math)
    return [converted if item is math else item for item in inlines] + [
        _tab_inline(),
        _number_field_inline(chapter, ordinal, identifier),
    ]


def _number_field_inline(chapter: int, ordinal: int, identifier: str) -> dict[str, Any]:
    """Bangun nomor persamaan dengan bab Arab literal dan field urutan."""
    xml = "".join(
        (
            word_fields.text_run(f"({chapter}."),
            word_fields.field_runs(f"SEQ {identifier} \\s 1", cached=str(ordinal)),
            word_fields.text_run(")"),
        )
    )
    return word_fields.raw_inline(xml)


def _tab_inline() -> dict[str, Any]:
    """Inline OpenXML tab sebagai run agar sah sebagai anak ``w:p``."""
    return {"t": "RawInline", "c": ["openxml", TAB_MARKUP]}


def _display_math(inlines: list[Any]) -> object | None:
    """Kembalikan satu-satunya ``Math`` tampilan di antara ``Space``."""
    core = _strip_spaces(inlines)
    if len(core) != 1 or _tag(core[0]) != "Math":
        return None
    display, _ = _math_parts(core[0])
    return core[0] if display == "DisplayMath" else None


def _math_parts(node: object) -> tuple[str, str]:
    """Kembalikan tipe tampilan dan teks LaTeX sebuah node ``Math``."""
    content = _content(node)
    if not isinstance(content, list) or len(content) != 2:
        raise FilterError("EQUATION-NODE", "node Math wajib memuat tipe tampilan dan teks")
    kind, text = content
    display = _tag(kind)
    if display is None or display not in MATH_TYPES or not isinstance(text, str):
        raise FilterError("EQUATION-NODE", f"tipe Math tidak dikenal: {display!r}")
    return display, text


def _inline_copy(node: object) -> dict[str, Any]:
    """Salin matematika tampilan sebagai inline untuk satu baris dengan nomor."""
    _, text = _math_parts(node)
    return {"t": "Math", "c": [{"t": "InlineMath"}, text]}


def _number_state(inlines: list[Any]) -> str | None:
    """Tentukan apakah paragraf sudah bernomor, belum, atau tanpa tab."""
    if not inlines:
        return None
    last = inlines[-1]
    if _tag(last) == "RawInline" and _is_number_field(last):
        return NUMBERED
    if _tag(last) != "Str":
        return None
    value = _content(last)
    if not isinstance(value, str) or NUMBER_PATTERN.fullmatch(value) is None:
        return None
    if len(inlines) > 1 and _is_tab(inlines[-2]):
        return NUMBERED
    return NUMBER_WITHOUT_TAB


def _is_number_field(node: object) -> bool:
    """True bila inline adalah field ``SEQ`` nomor persamaan."""
    content = _content(node)
    return (
        isinstance(content, list)
        and len(content) == 2
        and isinstance(content[1], str)
        and "SEQ " in content[1]
        and "fldChar" in content[1]
    )


def _is_tab(node: object) -> bool:
    """True bila inline adalah ``RawInline`` berisi tab OpenXML."""
    if _tag(node) != "RawInline":
        return False
    content = _content(node)
    return (
        isinstance(content, list)
        and len(content) == 2
        and content[0] == "openxml"
        and isinstance(content[1], str)
        and "<w:tab/>" in content[1]
    )


def _strip_spaces(inlines: list[Any]) -> list[Any]:
    """Buang ``Space`` di awal dan akhir daftar inline."""
    start = 0
    end = len(inlines)
    while start < end and _tag(inlines[start]) == "Space":
        start += 1
    while end > start and _tag(inlines[end - 1]) == "Space":
        end -= 1
    return inlines[start:end]


def _inlines(block: object) -> list[Any]:
    """Ambil daftar inline paragraf; bentuk lain dianggap tanpa inline."""
    content = _content(block)
    return content if isinstance(content, list) else []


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


def _header_level(block: object) -> int:
    """Kembalikan level ``Header`` atau 0 bila bentuknya tidak dikenal."""
    content = _content(block)
    if isinstance(content, list) and content:
        level = content[0]
        if isinstance(level, int) and not isinstance(level, bool):
            return level
    return 0


def _tag(node: object) -> str | None:
    """Kembalikan tag node Pandoc atau None."""
    if isinstance(node, Mapping):
        tag = node.get("t")
        if isinstance(tag, str):
            return tag
    return None


def _content(node: object) -> object:
    """Kembalikan isi ``c`` sebuah node Pandoc."""
    if isinstance(node, Mapping):
        return node.get("c")
    return None
