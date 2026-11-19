"""Transformasi istilah asing menjadi span ``ForeignTerm``.

Daftar istilah dibaca dari metadata ``foreign_terms`` yang disiapkan pipeline;
modul ini tidak membuka berkas dan tidak membaca front matter. Pencocokan
bersifat case-insensitive, hanya pada kata utuh, mendukung istilah multi-kata,
dan memilih istilah terpanjang lebih dulu. Hanya section berperan ``body`` dan
``back`` yang diproses; cover, front matter, dan TOC dilewati. Di dalam body dan
back matter, paragraf ``Para``/``Plain``, sel tabel, dan isi ``Note`` diproses.
Div daftar pustaka hasil citeproc (``id="refs"``, class ``csl-bib-body``)
dilewati agar format sitasi tidak tertimpa. ``Header``, caption tabel/gambar,
``Code``, ``CodeBlock``, ``Math``, ``Link``, dan span ``ForeignTerm`` yang sudah
ada dilewati sehingga transformasi bersifat idempoten.
"""

import re
from collections.abc import Mapping, Sequence
from typing import Any

from ..errors import FilterError
from . import meta, roles

__all__ = ["FOREIGN_TERM_STYLE", "TERMS_METADATA_KEY", "apply", "parse_terms"]

FOREIGN_TERM_STYLE = "ForeignTerm"
TERMS_METADATA_KEY = "foreign_terms"

_TEXT_ATOMS = frozenset({"Space", "SoftBreak"})
_WRAPPER_INLINES = frozenset(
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
_SKIP_INLINES = frozenset({"Cite", "Code", "Image", "Link", "Math", "RawInline"})
_SKIP_BLOCKS = frozenset({"CodeBlock", "Header", "RawBlock"})
_TEXT_BLOCKS = frozenset({"Para", "Plain"})
_BLOCK_CONTAINERS = frozenset({"BlockQuote", "Div", "Note"})
_STYLED_ROLES = frozenset({roles.BODY_ROLE, roles.BACK_ROLE})


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Bungkus istilah glosarium pada prosa body dan back matter dengan ``ForeignTerm``."""
    terms = _terms_from_metadata(context.get("metadata"))
    if not terms:
        return document
    pattern = _build_pattern(terms)
    blocks = document.get("blocks")
    if isinstance(blocks, list):
        _visit_role_blocks(blocks, pattern, roles.role_plan(context))
    return document


def _visit_role_blocks(
    blocks: list[Any],
    pattern: re.Pattern[str],
    plan: tuple[str, ...],
) -> None:
    """Telusuri blok top-level dan proses section berperan ``body`` atau ``back``."""
    if not plan:
        _visit_blocks(blocks, pattern)
        return
    section = 0
    for block in blocks:
        if roles.is_section_break(block):
            section += 1
            continue
        if roles.is_level_one(block):
            section += 1
            continue
        role = plan[section] if section < len(plan) else roles.BODY_ROLE
        if role in _STYLED_ROLES:
            _visit_blocks(block, pattern)


def parse_terms(text: str) -> tuple[str, ...]:
    """Parse isi ``terms.txt`` menjadi istilah unik atau lempar ``FilterError``.

    Satu istilah per baris. Baris kosong dan baris berawalan ``#`` diabaikan,
    spasi di ujung dipangkas, dan istilah dengan kunci casefold yang sama
    ditolak dengan ``TERMS-DUPLICATE``.
    """
    terms: list[str] = []
    seen: dict[str, int] = {}
    for number, line in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        term = line.strip()
        if not term or term.startswith("#"):
            continue
        key = term.casefold()
        previous = seen.get(key)
        if previous is not None:
            raise FilterError(
                "TERMS-DUPLICATE",
                f"istilah duplikat '{term}' pada baris {number}; sudah ada pada baris {previous}",
            )
        seen[key] = number
        terms.append(term)
    return tuple(terms)


def _terms_from_metadata(metadata: object) -> tuple[str, ...]:
    """Decode daftar istilah dari metadata Pandoc dan validasi entrinya."""
    if not isinstance(metadata, Mapping):
        return ()
    terms: list[str] = []
    seen: set[str] = set()
    for entry in meta.as_list(meta.get(metadata, TERMS_METADATA_KEY)):
        term = meta.as_text(entry).strip()
        if not term:
            raise FilterError("TERMS-GLOSSARY", "entri glosarium kosong")
        key = term.casefold()
        if key in seen:
            raise FilterError("TERMS-DUPLICATE", f"istilah duplikat: {term}")
        seen.add(key)
        terms.append(term)
    return tuple(terms)


def _build_pattern(terms: Sequence[str]) -> re.Pattern[str]:
    """Susun regex whole-word dengan alternatif terpanjang lebih dulu."""
    ordered = sorted(terms, key=lambda term: (-len(term), term.casefold()))
    alternatives = "|".join(_term_pattern(term) for term in ordered)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", re.IGNORECASE)


def _term_pattern(term: str) -> str:
    """Ubah satu istilah menjadi pola dengan jarak fleksibel antar kata."""
    parts = [re.escape(part) for part in term.split()]
    return r"\s+".join(parts)


def _visit_blocks(value: object, pattern: re.Pattern[str]) -> None:
    """Telusuri blok body tanpa memasuki heading, caption, atau blok literal."""
    if isinstance(value, list):
        for item in value:
            _visit_blocks(item, pattern)
        return
    if not isinstance(value, dict):
        return
    tag = _tag(value)
    if tag in _SKIP_BLOCKS:
        return
    if tag in _TEXT_BLOCKS:
        _transform_block(value, pattern)
        return
    if tag == "Table":
        _visit_table(value, pattern)
        return
    if tag == "Figure":
        _visit_figure(value, pattern)
        return
    if tag == "Div" and _is_bibliography_div(value):
        return
    if tag in _BLOCK_CONTAINERS:
        _visit_blocks(value.get("c"), pattern)
        return
    _visit_blocks(value.get("c"), pattern)


def _is_bibliography_div(value: dict[str, Any]) -> bool:
    """True untuk Div daftar pustaka hasil citeproc, bukan prosa back matter."""
    content = value.get("c")
    if not isinstance(content, list) or not content:
        return False
    attr = content[0]
    if not isinstance(attr, list) or len(attr) < 2:
        return False
    identifier = attr[0]
    classes = attr[1]
    return identifier == "refs" and isinstance(classes, list) and "csl-bib-body" in classes


def _visit_table(value: dict[str, Any], pattern: re.Pattern[str]) -> None:
    """Proses sel tabel saja; caption tabel pada elemen kedua dilewati."""
    content = value.get("c")
    if not isinstance(content, list) or len(content) < 6:
        return
    for index in (3, 4, 5):
        _visit_blocks(content[index], pattern)


def _visit_figure(value: dict[str, Any], pattern: re.Pattern[str]) -> None:
    """Proses isi figure saja; caption gambar pada elemen kedua dilewati."""
    content = value.get("c")
    if not isinstance(content, list) or len(content) < 3:
        return
    _visit_blocks(content[2], pattern)


def _transform_block(block: dict[str, Any], pattern: re.Pattern[str]) -> None:
    """Ganti inline satu paragraf dengan hasil styling istilah."""
    inlines = block.get("c")
    if isinstance(inlines, list):
        block["c"] = _styled_inlines(inlines, pattern)


def _styled_inlines(inlines: list[Any], pattern: re.Pattern[str]) -> list[Any]:
    """Styling istilah pada satu daftar inline sambil mempertahankan node lain."""
    result: list[Any] = []
    run: list[Any] = []
    for node in inlines:
        if _is_text_atom(node):
            run.append(node)
            continue
        if run:
            result.extend(_replace_run(run, pattern))
            run = []
        result.append(_styled_node(node, pattern))
    if run:
        result.extend(_replace_run(run, pattern))
    return result


def _styled_node(node: object, pattern: re.Pattern[str]) -> object:
    """Telusuri inline bersarang tanpa menyentuh node literal atau tujuan tautan."""
    tag = _tag(node)
    if tag in _SKIP_INLINES:
        return node
    if tag == "Note":
        if isinstance(node, dict):
            _visit_blocks(node.get("c"), pattern)
        return node
    if tag == "Span":
        if isinstance(node, dict) and not _is_foreign_term(node):
            _rewrite_second(node, pattern)
        return node
    if tag == "Quoted":
        if isinstance(node, dict):
            _rewrite_second(node, pattern)
        return node
    if tag in _WRAPPER_INLINES and isinstance(node, dict):
        _rewrite_first(node, pattern)
    return node


def _rewrite_first(node: dict[str, Any], pattern: re.Pattern[str]) -> None:
    """Styling daftar inline yang tersimpan langsung pada ``c``."""
    inlines = node.get("c")
    if isinstance(inlines, list):
        node["c"] = _styled_inlines(inlines, pattern)


def _rewrite_second(node: dict[str, Any], pattern: re.Pattern[str]) -> None:
    """Styling daftar inline pada elemen kedua ``Span`` atau ``Quoted``."""
    content = node.get("c")
    if isinstance(content, list) and len(content) > 1 and isinstance(content[1], list):
        content[1] = _styled_inlines(content[1], pattern)


def _is_foreign_term(node: dict[str, Any]) -> bool:
    """True bila ``Span`` sudah memakai ``custom-style`` ``ForeignTerm``."""
    content = node.get("c")
    if not isinstance(content, list) or not content:
        return False
    attr = content[0]
    if not isinstance(attr, list) or len(attr) < 3:
        return False
    keyvals = attr[2]
    if not isinstance(keyvals, list):
        return False
    return any(
        isinstance(item, list)
        and len(item) >= 2
        and item[0] == "custom-style"
        and item[1] == FOREIGN_TERM_STYLE
        for item in keyvals
    )


def _is_text_atom(node: object) -> bool:
    """True bila node menyumbang teks yang dapat dicocokkan sebagai satu run."""
    tag = _tag(node)
    if tag == "Str":
        return isinstance(node, dict) and isinstance(node.get("c"), str)
    return tag in _TEXT_ATOMS


def _atom_text(node: object) -> str:
    """Teks yang diwakili satu atom inline."""
    if _tag(node) == "Str" and isinstance(node, dict):
        content = node.get("c")
        if isinstance(content, str):
            return content
    return " "


def _replace_run(nodes: list[Any], pattern: re.Pattern[str]) -> list[Any]:
    """Ganti satu run teks menjadi inline biasa dan span istilah."""
    text = "".join(_atom_text(node) for node in nodes)
    matches = list(pattern.finditer(text))
    if not matches:
        return nodes
    result: list[Any] = []
    position = 0
    for match in matches:
        result.extend(_slice_atoms(nodes, position, match.start()))
        result.append(_foreign_span(_slice_atoms(nodes, match.start(), match.end())))
        position = match.end()
    result.extend(_slice_atoms(nodes, position, len(text)))
    return result


def _slice_atoms(nodes: list[Any], start: int, stop: int) -> list[Any]:
    """Ambil potongan atom pada rentang karakter tertentu."""
    pieces: list[Any] = []
    position = 0
    for node in nodes:
        text = _atom_text(node)
        end = position + len(text)
        begin = max(position, start)
        finish = min(end, stop)
        if begin < finish:
            pieces.append(_atom_piece(node, text, begin - position, finish - position))
        position = end
    return pieces


def _atom_piece(node: object, text: str, start: int, stop: int) -> dict[str, Any]:
    """Bangun ulang satu potongan atom tanpa mengubah jenis node non-teks."""
    tag = _tag(node)
    if tag in _TEXT_ATOMS:
        return {"t": tag}
    return {"t": "Str", "c": text[start:stop]}


def _foreign_span(inlines: list[Any]) -> dict[str, Any]:
    """Bangun ``Span`` dengan atribut ``custom-style`` ``ForeignTerm``."""
    return {
        "t": "Span",
        "c": [["", [], [["custom-style", FOREIGN_TERM_STYLE]]], inlines],
    }


def _tag(value: object) -> str | None:
    """Kembalikan tag node Pandoc, atau ``None`` bila bukan node bertag."""
    if isinstance(value, Mapping):
        tag = value.get("t")
        if isinstance(tag, str):
            return tag
    return None
