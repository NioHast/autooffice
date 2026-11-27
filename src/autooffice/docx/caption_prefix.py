"""Parser prefix label dan nomor pada teks caption sumber.

Filter caption dan verifier package memakai parser yang sama agar batas antara
judul biasa dan prefix manual konsisten. Label berasal dari konfigurasi aktif;
tidak ada label tampilan yang ditulis tetap di modul ini.
"""

import re
from collections.abc import Iterable

__all__ = ["ENGLISH_LABELS", "find_prefix"]

# Label Inggris tetap dikenali sebagai prefix manual agar perilaku filter dan
# verifier sama, meskipun label aktif dokumen memakai bahasa lain.
ENGLISH_LABELS: tuple[str, ...] = ("Table", "Figure")


def _pattern(labels: tuple[str, ...]) -> re.Pattern[str] | None:
    """Bangun pola label dan nomor, atau ``None`` bila tidak ada label."""
    if not labels:
        return None
    ordered = sorted(set(labels), key=lambda value: (-len(value), value.casefold()))
    alternation = "|".join(re.escape(label) for label in ordered)
    return re.compile(
        rf"^\s*(?P<label>{alternation})(?![A-Za-z0-9_])[\W_]*"
        r"(?P<number>\d+(?:\.\d+)*)(?![A-Za-z0-9_])(?!\.\d)",
        re.IGNORECASE,
    )


def find_prefix(text: str, labels: Iterable[str]) -> str | None:
    """Kembalikan prefix label dan nomor pada caption sumber, bila ada."""
    pattern = _pattern(tuple(label for label in labels if label))
    if pattern is None:
        return None
    match = pattern.match(text)
    return None if match is None else match.group(0).strip()
