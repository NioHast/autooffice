"""Validasi caption dan urutan heading untuk engine DOCX baru.

API publik utama adalah :func:`validate_markdown`, yang menerima teks Markdown
dan mengembalikan seluruh temuan tanpa menulis berkas. Pemeriksaan caption
dimulai dari Heading 1 pertama agar halaman sampul dan pengesahan bebas dari
kewajiban caption. Pemeriksaan urutan heading memastikan body dimulai dengan
Heading 1 sebelum Heading 2/3. :class:`ValidationError` disediakan bagi
pemanggil yang ingin langsung menggagalkan build.
"""

from .body_order import BodyOrderIssue, check_body_order
from .captions import (
    CaptionIssue,
    body_start_line,
    check_markdown,
    check_text,
    ensure_valid,
    validate_markdown,
)
from .errors import BODY_ORDER_CODE, CAPTION_CODE, ValidationError

__all__ = [
    "BODY_ORDER_CODE",
    "CAPTION_CODE",
    "BodyOrderIssue",
    "CaptionIssue",
    "ValidationError",
    "body_start_line",
    "check_body_order",
    "check_markdown",
    "check_text",
    "ensure_valid",
    "validate_markdown",
]
