"""Validasi caption, aset gambar, dan urutan heading untuk engine DOCX baru.

API publik utama adalah :func:`validate_markdown`, yang menerima teks Markdown
dan mengembalikan seluruh temuan tanpa menulis berkas. Pemeriksaan caption
dimulai dari Heading 1 pertama agar halaman sampul dan pengesahan bebas dari
kewajiban caption. Pemeriksaan urutan heading memastikan body dimulai dengan
Heading 1 sebelum Heading 2/3. :func:`validate_image_assets` memvalidasi setiap
gambar lokal dan menolak fence PlantUML. :class:`ValidationError` dan
:class:`AssetError` disediakan bagi pemanggil yang ingin langsung menggagalkan
build.
"""

from .assets import (
    ASSET_CODE,
    AssetError,
    ImageReference,
    image_references,
    validate_image_assets,
)
from .body_order import BodyOrderIssue, check_body_order
from .captions import (
    CaptionIssue,
    SourceCaption,
    body_start_line,
    check_markdown,
    check_text,
    ensure_valid,
    source_captions,
    validate_markdown,
)
from .errors import BODY_ORDER_CODE, CAPTION_CODE, ValidationError

__all__ = [
    "ASSET_CODE",
    "BODY_ORDER_CODE",
    "CAPTION_CODE",
    "AssetError",
    "BodyOrderIssue",
    "CaptionIssue",
    "ImageReference",
    "SourceCaption",
    "ValidationError",
    "body_start_line",
    "check_body_order",
    "check_markdown",
    "check_text",
    "ensure_valid",
    "image_references",
    "source_captions",
    "validate_image_assets",
    "validate_markdown",
]
