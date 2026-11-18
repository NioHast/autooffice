"""Validasi caption tabel dan alt text gambar untuk engine DOCX baru.

API publik utama adalah :func:`validate_markdown`, yang menerima teks Markdown
dan mengembalikan seluruh temuan tanpa menulis berkas. Pemeriksaan dimulai dari
Heading 1 pertama agar halaman sampul dan pengesahan bebas dari kewajiban
caption. :class:`ValidationError` disediakan bagi pemanggil yang ingin langsung
menggagalkan build.
"""

from .captions import (
    CaptionIssue,
    body_start_line,
    check_markdown,
    check_text,
    ensure_valid,
    validate_markdown,
)
from .errors import ValidationError

__all__ = [
    "CaptionIssue",
    "ValidationError",
    "body_start_line",
    "check_markdown",
    "check_text",
    "ensure_valid",
    "validate_markdown",
]
