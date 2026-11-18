"""Kontrak filter daftar isi: marker, judul metadata, dan satu field TOC.

Kasus di modul ini memeriksa perilaku nyata transformasi ``toc``: marker
diganti judul bergaya ``TOCHeading`` dan satu field, judul berasal dari
metadata, marker wajib saat daftar isi aktif, marker ditolak saat nonaktif,
dan field TOC lama yang tidak lengkap ditolak.
"""

from typing import Any
from xml.etree import ElementTree

from autooffice.docx_next.contracts import Case, ConfigKey, Contract, Invariant
from autooffice.docx_next.errors import FilterError
from autooffice.docx_next.filter import toc

__all__ = ["CONTRACT"]

TOC_INSTRUCTION = 'TOC \\o "1-3" \\h \\z \\u'
W_NAMESPACE = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _meta_text(text: str) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaString``."""
    return {"t": "MetaString", "c": text}


def _meta_bool(value: bool) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaBool``."""
    return {"t": "MetaBool", "c": value}


def _meta_map(values: dict[str, Any]) -> dict[str, Any]:
    """Bangun nilai metadata ``MetaMap``."""
    return {"t": "MetaMap", "c": values}


def _titles(title: str = "DAFTAR ISI") -> dict[str, Any]:
    """Bangun metadata ``titles.toc`` yang wajib ada."""
    return {"titles": _meta_map({"toc": _meta_text(title)})}


def _marker() -> dict[str, Any]:
    """Bangun ``RawBlock`` HTML berisi marker daftar isi."""
    return {"t": "RawBlock", "c": ["html", "<!-- daftar-isi -->"]}


def _paragraph(text: str) -> dict[str, Any]:
    """Bangun paragraf sederhana."""
    return {"t": "Para", "c": [{"t": "Str", "c": text}]}


def _header(text: str) -> dict[str, Any]:
    """Bangun ``Header`` level satu."""
    return {"t": "Header", "c": [1, ["", [], []], [{"t": "Str", "c": text}]]}


def _code_block(text: str) -> dict[str, Any]:
    """Bangun ``CodeBlock`` tanpa atribut."""
    return {"t": "CodeBlock", "c": [["", [], []], text]}


def _apply(
    blocks: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> list[Any]:
    """Jalankan filter pada blok dan kembalikan blok hasil."""
    document = {"blocks": blocks}
    merged = _titles()
    if metadata is not None:
        merged.update(metadata)
    result = toc.apply(document, {"metadata": merged})["blocks"]
    assert isinstance(result, list)
    return result


def _toc_fields(blocks: list[Any]) -> list[dict[str, Any]]:
    """Kumpulkan ``RawBlock`` OpenXML yang memuat instruksi TOC utama."""
    return [
        block
        for block in blocks
        if isinstance(block, dict)
        and block.get("t") == "RawBlock"
        and isinstance(block.get("c"), list)
        and block["c"][0] == "openxml"
        and TOC_INSTRUCTION in block["c"][1]
    ]


def _marker_count(blocks: list[Any]) -> int:
    """Hitung marker daftar isi yang tersisa."""
    return sum(1 for block in blocks if block == _marker())


def _title_text(block: object) -> str:
    """Ambil teks dari paragraf judul bergaya ``TOCHeading``."""
    if not isinstance(block, dict):
        return ""
    content = block.get("c")
    if not isinstance(content, list) or len(content) != 2 or content[0] != "openxml":
        return ""
    root = ElementTree.fromstring(f'<root xmlns:w="{W_NAMESPACE}">{content[1]}</root>')
    return "".join(root.itertext())


def _marker_case() -> object:
    """Marker diganti judul dan tepat satu field TOC."""
    result = _apply([_paragraph("Awal"), _marker(), _paragraph("Akhir")])
    return (
        [block["t"] for block in result],
        _title_text(result[1]),
        len(_toc_fields(result)),
        _marker_count(result),
    )


def _title_case() -> object:
    """Judul daftar isi berasal dari metadata ``titles.toc``."""
    result = _apply([_marker()], _titles("DAFTAR SINGKAT"))
    return _title_text(result[0])


def _missing_title_case() -> object:
    """Marker tanpa ``titles.toc`` harus ditolak."""
    return toc.apply({"blocks": [_marker()]}, {"metadata": {}})


def _duplicate_marker_case() -> object:
    """Dua marker tetap menghasilkan satu field TOC."""
    result = _apply(
        [_paragraph("Awal"), _marker(), _paragraph("Tengah"), _marker(), _paragraph("Akhir")]
    )
    return (len(_toc_fields(result)), _marker_count(result))


def _without_marker_case() -> object:
    """Daftar isi aktif tanpa marker harus ditolak."""
    return toc.apply(
        {"blocks": [_paragraph("Awal"), _header("BAB I"), _paragraph("Isi")]},
        {"metadata": _titles()},
    )


def _code_block_case() -> object:
    """Marker di dalam blok kode tidak dianggap marker aktif."""
    code = _code_block("<!-- daftar-isi -->")
    result = _apply([code, _marker(), _header("BAB I")])
    return (result[0] == code, [block["t"] for block in result], len(_toc_fields(result)))


def _disabled_case() -> object:
    """``autooffice-toc: false`` menolak marker yang masih tertulis."""
    return toc.apply(
        {"blocks": [_paragraph("Awal"), _marker(), _paragraph("Akhir")]},
        {"metadata": {toc.TOC_METADATA_KEY: _meta_bool(False)}},
    )


def _disabled_without_marker_case() -> object:
    """``autooffice-toc: false`` tanpa marker tidak mengubah dokumen."""
    return _apply(
        [_paragraph("Awal"), _paragraph("Akhir")],
        {toc.TOC_METADATA_KEY: _meta_bool(False)},
    )


def _default_case() -> object:
    """Tanpa metadata ``autooffice-toc``, daftar isi tetap aktif."""
    result = _apply([_marker()])
    return (len(_toc_fields(result)), _marker_count(result))


def _malformed_case() -> object:
    """Field TOC lama yang tidak lengkap ditolak."""
    malformed = {
        "t": "RawBlock",
        "c": [
            "openxml",
            '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:instrText>TOC \\o "1-3"</w:instrText></w:r></w:p>',
        ],
    }
    return toc.apply({"blocks": [malformed]}, {})


def _single_toc() -> object:
    """Hanya satu field TOC yang dihasilkan untuk dua marker."""
    result = _apply([_paragraph("Awal"), _marker(), _paragraph("Tengah"), _marker()])
    return len(_toc_fields(result)) == 1


def _marker_respected() -> object:
    """Judul dan field berada pada posisi marker, blok lain tidak berubah."""
    result = _apply([_paragraph("Awal"), _marker(), _paragraph("Akhir")])
    return (
        _title_text(result[1]) == "DAFTAR ISI"
        and len(_toc_fields(result)) == 1
        and result[0] == _paragraph("Awal")
        and result[-1] == _paragraph("Akhir")
    )


def _idempotent_case() -> object:
    """Menjalankan filter dua kali tidak menggandakan judul atau field."""
    original = {
        "meta": {},
        "blocks": [_paragraph("Awal"), _marker(), _header("BAB I")],
    }
    first = toc.apply(original, {"metadata": _titles()})
    second = toc.apply(first, {"metadata": _titles()})
    return (second == first, len(_toc_fields(second["blocks"])))


CONTRACT = Contract(
    lane="2.2-toc",
    scope=(
        "src/autooffice/docx_next/filter/toc.py",
        "tests/docx_next/test_filter_toc.py",
    ),
    implemented=True,
    invariants=(
        Invariant("single_toc", _single_toc),
        Invariant("marker_respected", _marker_respected),
    ),
    error_codes=("TOC-TITLE", "TOC-FIELD", "TOC-MARKER-MISSING", "TOC-MARKER-UNEXPECTED"),
    budget_ms=50,
    config=(
        ConfigKey(
            "toc",
            "document.md",
            "opsional; default true",
            "toc_defaults_to_enabled",
        ),
        ConfigKey(
            "titles.toc",
            "document.md",
            "toc tidak false",
            "missing_toc_title_is_rejected",
        ),
    ),
    literals=(),
    cases=(
        Case(
            "toc_marker_replaced_by_single_field",
            _marker_case,
            (["Para", "RawBlock", "RawBlock", "Para"], "DAFTAR ISI", 1, 0),
        ),
        Case("toc_title_comes_from_metadata", _title_case, "DAFTAR SINGKAT"),
        Case("second_toc_field_is_not_created", _duplicate_marker_case, (1, 0)),
        Case(
            "toc_without_marker_is_rejected",
            _without_marker_case,
            FilterError,
            "TOC-MARKER-MISSING",
        ),
        Case(
            "toc_marker_inside_code_block_is_ignored",
            _code_block_case,
            (True, ["CodeBlock", "RawBlock", "RawBlock", "Header"], 1),
        ),
        Case(
            "toc_marker_when_disabled_is_rejected",
            _disabled_case,
            FilterError,
            "TOC-MARKER-UNEXPECTED",
        ),
        Case(
            "toc_disabled_without_marker_is_unchanged",
            _disabled_without_marker_case,
            [_paragraph("Awal"), _paragraph("Akhir")],
        ),
        Case("toc_defaults_to_enabled", _default_case, (1, 0)),
        Case("toc_transform_is_idempotent", _idempotent_case, (True, 1)),
        Case("missing_toc_title_is_rejected", _missing_title_case, FilterError, "TOC-TITLE"),
        Case("malformed_toc_field_is_rejected", _malformed_case, FilterError, "TOC-FIELD"),
    ),
)
