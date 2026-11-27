"""Pembangun fragmen field WordprocessingML untuk filter AST.

Filter caption, persamaan, dan daftar menulis field kompleks sebagai
``RawInline`` OpenXML. Modul ini menyatukan bentuk rangkaian run ``begin``,
``instrText``, ``separate``, hasil cache, dan ``end`` agar instruksi field
tidak dirakit ulang di setiap filter. Hasil cache default kosong; pemanggil
dapat mengisi cache angka build agar viewer yang belum memperbarui field tetap
menampilkan nilai yang benar. Nilai cache berada di dalam field, bukan teks
biasa, dan Word menimpanya saat memperbarui field.
"""

from typing import Any

__all__ = [
    "field_inline",
    "field_quote",
    "field_runs",
    "raw_inline",
    "text_run",
]


def _escape_xml(value: str) -> str:
    """Escape teks agar aman di dalam elemen XML mentah."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def field_quote(value: str) -> str:
    """Escape isi argumen field Word dengan kutip ganda."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def text_run(text: str) -> str:
    """Bangun satu run teks dengan spasi dipertahankan."""
    if not text:
        return ""
    return f'<w:r><w:t xml:space="preserve">{_escape_xml(text)}</w:t></w:r>'


def _result_run(cached: str, hidden: bool) -> str:
    """Bangun run hasil field, termasuk nilai cache opsional."""
    properties = "<w:rPr><w:vanish/></w:rPr>" if hidden else ""
    if not cached:
        return f"<w:r>{properties}<w:t/></w:r>"
    return f'<w:r>{properties}<w:t xml:space="preserve">{_escape_xml(cached)}</w:t></w:r>'


def field_runs(instruction: str, *, cached: str = "", hidden: bool = False) -> str:
    """Bangun rangkaian run field kompleks beserta hasil cache.

    Instruksi kosong ditolak agar field yang tidak dapat diperbarui Word tidak
    pernah masuk ke dokumen.
    """
    if not instruction.strip():
        raise ValueError("instruksi field tidak boleh kosong")
    escaped = _escape_xml(instruction)
    return (
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve"> {escaped} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"{_result_run(cached, hidden)}"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


def raw_inline(xml: str) -> dict[str, Any]:
    """Bungkus fragmen run sebagai inline OpenXML Pandoc."""
    return {"t": "RawInline", "c": ["openxml", xml]}


def field_inline(instruction: str, *, cached: str = "", hidden: bool = False) -> dict[str, Any]:
    """Bungkus satu field kompleks sebagai inline OpenXML Pandoc."""
    return raw_inline(field_runs(instruction, cached=cached, hidden=hidden))
