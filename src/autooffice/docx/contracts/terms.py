"""Kontrak filter istilah asing: span ``ForeignTerm`` dari metadata glosarium.

Filter hanya menata section berperan body dan back: paragraf prosa, sel tabel,
dan isi footnote. Div daftar pustaka citeproc (``id="refs"``, class
``csl-bib-body``) dilewati. Cover, front matter, dan TOC dilewati. Heading, caption
tabel/gambar, inline code, blok kode, math, link, dan span ``ForeignTerm`` yang
sudah ada juga dilewati. Daftar istilah dibaca dari metadata ``foreign_terms``
yang disiapkan pipeline; filter tidak membuka berkas. Pencocokan
case-insensitive, whole word, dan istilah terpanjang menang atas istilah yang
lebih pendek.
"""

import copy
from typing import Any

from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant
from autooffice.docx.errors import FilterError
from autooffice.docx.filter import terms


def _string(text: str) -> dict[str, object]:
    """Bangun node metadata ``MetaString``."""
    return {"t": "MetaString", "c": text}


def _context(*entries: str) -> dict[str, object]:
    """Bangun konteks filter dengan metadata daftar istilah."""
    return {
        "metadata": {
            terms.TERMS_METADATA_KEY: {
                "t": "MetaList",
                "c": [_string(entry) for entry in entries],
            }
        }
    }


def _words(text: str) -> list[dict[str, object]]:
    """Bangun inline Pandoc dari kata-kata yang dipisah spasi."""
    result: list[dict[str, object]] = []
    for index, word in enumerate(text.split(" ")):
        if index:
            result.append({"t": "Space"})
        result.append({"t": "Str", "c": word})
    return result


def _paragraph(text: str) -> dict[str, object]:
    """Bangun blok ``Para`` dari teks sederhana."""
    return {"t": "Para", "c": _words(text)}


def _document(*blocks: dict[str, object]) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal dengan blok yang diberikan."""
    return {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)}


def _matches_span(value: object, text: str) -> bool:
    """True bila ada ``Span ForeignTerm`` dengan teks tertentu."""
    spans = _foreign_spans(value)
    return any(_span_text(span).casefold() == text.casefold() for span in spans)


def _foreign_spans(value: object) -> list[dict[str, object]]:
    """Kumpulkan semua ``Span`` yang memakai ``custom-style`` ``ForeignTerm``."""
    result: list[dict[str, object]] = []
    if isinstance(value, list):
        for item in value:
            result.extend(_foreign_spans(item))
        return result
    if not isinstance(value, dict):
        return result
    if value.get("t") == "Span" and terms._is_foreign_term(value):
        result.append(value)
    for item in value.values():
        result.extend(_foreign_spans(item))
    return result


def _span_text(span: dict[str, object]) -> str:
    """Ambil teks terlihat dari satu ``Span``."""
    content = span.get("c")
    if not isinstance(content, list) or len(content) < 2:
        return ""
    parts: list[str] = []

    def _collect(value: object) -> None:
        if isinstance(value, list):
            for item in value:
                _collect(item)
            return
        if not isinstance(value, dict):
            return
        if value.get("t") == "Str":
            parts.append(str(value.get("c")))
        elif value.get("t") == "Space":
            parts.append(" ")
        _collect(value.get("c"))

    _collect(content[1])
    return "".join(parts)


def _glossary_term_becomes_foreign_span() -> object:
    """Istilah glosarium menjadi span ``ForeignTerm``."""
    document = _document(_paragraph("Machine learning."))
    result = terms.apply(document, _context("machine learning"))
    return _matches_span(result, "machine learning")


def _term_outside_glossary_is_untouched() -> object:
    """Istilah di luar glosarium tetap teks biasa."""
    document = _document(_paragraph("Deep learning."))
    result = terms.apply(document, _context("machine learning"))
    return _foreign_spans(result) == [] and result == document


def _missing_glossary_is_allowed() -> bool:
    """Tanpa metadata glosarium, dokumen dikembalikan tanpa span istilah."""
    document = _document(_paragraph("Machine learning."))
    return terms.apply(copy.deepcopy(document), {}) == document


def _code_span_term_is_untouched() -> object:
    """Istilah di dalam code span dan code block tidak diubah."""
    document = _document(
        {
            "t": "Para",
            "c": [{"t": "Code", "c": [["", [], []], "machine learning"]}],
        },
        {"t": "CodeBlock", "c": [["", [], []], "machine learning"]},
    )
    original = copy.deepcopy(document)
    result = terms.apply(document, _context("machine learning"))
    return result == original


def _math_term_is_untouched() -> object:
    """Istilah di dalam math inline maupun display tidak diubah."""
    document = _document(
        {
            "t": "Para",
            "c": [{"t": "Math", "c": [{"t": "InlineMath"}, "machine learning"]}],
        },
        {
            "t": "Para",
            "c": [{"t": "Math", "c": [{"t": "DisplayMath"}, "machine learning"]}],
        },
    )
    original = copy.deepcopy(document)
    result = terms.apply(document, _context("machine learning"))
    return result == original


def _term_is_not_written_twice() -> object:
    """Filter kedua tidak menggandakan span istilah."""
    document = _document(_paragraph("Machine learning."))
    once = terms.apply(copy.deepcopy(document), _context("machine learning"))
    twice = terms.apply(copy.deepcopy(once), _context("machine learning"))
    return twice == once and len(_foreign_spans(twice)) == 1


def _empty_glossary_entry_is_rejected() -> object:
    """Entri metadata kosong ditolak dengan ``TERMS-GLOSSARY``."""
    return terms.apply(_document(_paragraph("Teks.")), _context(""))


def _duplicate_glossary_entry_is_rejected() -> object:
    """Istilah duplikat casefold ditolak dengan ``TERMS-DUPLICATE``."""
    return terms.parse_terms("machine learning\nMachine Learning\n")


def _no_code_touch() -> bool:
    """``Code`` dan ``CodeBlock`` tidak pernah menjadi ``ForeignTerm``."""
    return bool(_code_span_term_is_untouched())


def _no_math_touch() -> bool:
    """``Math`` inline dan display tidak pernah menjadi ``ForeignTerm``."""
    return bool(_math_term_is_untouched())


def _idempotent() -> bool:
    """Menerapkan filter dua kali tidak menggandakan span."""
    return bool(_term_is_not_written_twice())


CONTRACT = Contract(
    lane="2.5-terms",
    scope=(
        "src/autooffice/docx/filter/terms.py",
        "src/autooffice/docx/contracts/terms.py",
        "src/autooffice/docx/engine/pipeline.py",
        "src/autooffice/docx/config/schema.py",
        "tests/docx/test_filter_terms.py",
    ),
    implemented=True,
    invariants=(
        Invariant("no_code_touch", _no_code_touch),
        Invariant("no_math_touch", _no_math_touch),
        Invariant("idempotent", _idempotent),
    ),
    error_codes=("TERMS-GLOSSARY", "TERMS-DUPLICATE"),
    budget_ms=100,
    config=(
        ConfigKey(
            "glossary",
            "document.md",
            "opsional; tanpa glossary tidak ada span istilah",
            "missing_glossary_is_allowed",
        ),
    ),
    literals=(),
    cases=(
        Case("glossary_term_becomes_foreign_span", _glossary_term_becomes_foreign_span, True),
        Case("missing_glossary_is_allowed", _missing_glossary_is_allowed, True),
        Case("term_outside_glossary_is_untouched", _term_outside_glossary_is_untouched, True),
        Case("code_span_term_is_untouched", _code_span_term_is_untouched, True),
        Case("math_term_is_untouched", _math_term_is_untouched, True),
        Case("term_is_not_written_twice", _term_is_not_written_twice, True),
        Case(
            "empty_glossary_entry_is_rejected",
            _empty_glossary_entry_is_rejected,
            FilterError,
            "TERMS-GLOSSARY",
        ),
        Case(
            "duplicate_glossary_entry_is_rejected",
            _duplicate_glossary_entry_is_rejected,
            FilterError,
            "TERMS-DUPLICATE",
        ),
    ),
)
