"""Kontrak filter persamaan: nomor ``(bab.n)`` pada tab kanan per bab.

Setiap kasus menjalankan filter nyata pada AST Pandoc minimal, lalu memeriksa
nomor, reset bab, tab, teks matematika, atau error yang dihasilkan.
"""

from typing import Any

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError
from autooffice.docx_next.filter import equations

TAB_MARKUP = "<w:r><w:tab/></w:r>"


def _header(level: int = 1) -> dict[str, Any]:
    """Bangun blok ``Header`` Pandoc untuk konteks bab."""
    return {"t": "Header", "c": [level, ["bab", [], []], [{"t": "Str", "c": "Bab"}]]}


def _display(latex: str = "x^2") -> dict[str, Any]:
    """Bangun inline matematika tampilan dengan teks LaTeX tertentu."""
    return {"t": "Math", "c": [{"t": "DisplayMath"}, latex]}


def _equation(latex: str = "x^2") -> dict[str, Any]:
    """Bangun paragraf yang hanya memuat satu matematika tampilan."""
    return {"t": "Para", "c": [_display(latex)]}


def _apply(*blocks: object) -> dict[str, Any]:
    """Jalankan filter persamaan pada blok yang diberikan."""
    return equations.apply(
        {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)},
        {},
    )


def _equation_divs(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Ambil blok ``Div`` hasil penomoran persamaan."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list):
        return []
    return [block for block in blocks if isinstance(block, dict) and block.get("t") == "Div"]


def _div_inlines(block: dict[str, Any]) -> list[Any]:
    """Ambil inline paragraf di dalam ``Div`` persamaan."""
    content = block.get("c")
    if not isinstance(content, list) or len(content) != 2:
        return []
    children = content[1]
    if not isinstance(children, list) or not children:
        return []
    paragraph = children[0]
    if not isinstance(paragraph, dict):
        return []
    inlines = paragraph.get("c")
    return inlines if isinstance(inlines, list) else []


def _numbers(document: dict[str, Any]) -> tuple[Any, ...]:
    """Kumpulkan teks nomor pada ujung setiap paragraf persamaan."""
    numbers: list[Any] = []
    for block in _equation_divs(document):
        inlines = _div_inlines(block)
        if inlines:
            last = inlines[-1]
            numbers.append(last.get("c") if isinstance(last, dict) else None)
    return tuple(numbers)


def _chapter_ordinal() -> tuple[Any, ...]:
    """Nomor pertama memakai ordinal bab tempat persamaan berada."""
    return _numbers(_apply(_header(), _equation()))


def _resets_per_chapter() -> tuple[Any, ...]:
    """Nomor kembali ke satu pada bab berikutnya."""
    return _numbers(_apply(_header(), _equation("a"), _header(), _equation("b")))


def _uses_right_tab() -> bool:
    """Nomor didahului tab kanan dan paragraf memakai style ``Equation``."""
    block = _equation_divs(_apply(_header(), _equation()))[0]
    inlines = _div_inlines(block)
    attributes = block["c"][0][2]
    return bool(
        attributes == [["custom-style", "Equation"]]
        and inlines[-2] == {"t": "RawInline", "c": ["openxml", TAB_MARKUP]}
    )


def _written_once() -> tuple[Any, ...]:
    """Filter kedua tidak menambahkan nomor lagi."""
    once = _apply(_header(), _equation())
    return _numbers(equations.apply(once, {}))


def _text_untouched() -> str:
    """Teks LaTeX persamaan tetap sama setelah penomoran."""
    document = _apply(_header(), _equation("E = mc^2"))
    inlines = _div_inlines(_equation_divs(document)[0])
    math = inlines[0]
    if not isinstance(math, dict):
        return ""
    content = math.get("c")
    return content[1] if isinstance(content, list) and len(content) == 2 else ""


def _without_chapter() -> object:
    """Persamaan sebelum bab pertama ditolak."""
    return _apply(_equation())


def _malformed() -> object:
    """Node matematika tanpa tipe dan teks ditolak."""
    malformed = {"t": "Para", "c": [{"t": "Math", "c": [{"t": "DisplayMath"}]}]}
    return _apply(_header(), malformed)


def _reset_invariant() -> bool:
    """Invarian ``reset_per_chapter`` pada dua bab berurutan."""
    return _resets_per_chapter() == ("(1.1)", "(2.1)")


def _text_invariant() -> bool:
    """Invarian ``no_text_change`` pada teks LaTeX persamaan."""
    return _text_untouched() == "E = mc^2"


CONTRACT = Contract(
    lane="2.4-equations",
    scope=(
        "src/autooffice/docx_next/filter/equations.py",
        "tests/docx_next/test_filter_equations.py",
    ),
    implemented=True,
    invariants=(
        Invariant("reset_per_chapter", _reset_invariant),
        Invariant("no_text_change", _text_invariant),
    ),
    error_codes=("EQUATION-CHAPTER", "EQUATION-TAB", "EQUATION-NODE"),
    budget_ms=50,
    config=(),
    literals=(),
    cases=(
        Case("equation_number_uses_chapter_ordinal", _chapter_ordinal, ("(1.1)",)),
        Case("equation_number_resets_per_chapter", _resets_per_chapter, ("(1.1)", "(2.1)")),
        Case("equation_number_uses_right_tab", _uses_right_tab, True),
        Case("equation_number_written_once", _written_once, ("(1.1)",)),
        Case("equation_text_is_untouched", _text_untouched, "E = mc^2"),
        Case(
            "equation_without_chapter_context_is_rejected",
            _without_chapter,
            FilterError,
            "EQUATION-CHAPTER",
        ),
        Case("malformed_equation_block_is_rejected", _malformed, FilterError, "EQUATION-NODE"),
    ),
)
