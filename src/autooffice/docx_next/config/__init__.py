"""Konfigurasi engine DOCX generasi baru."""

from .resolve import DEFAULT_FORMAT, format_path, resolve_reference
from .schema import (
    CaptionConfig,
    DocumentConfig,
    TitleConfig,
    validate_config,
    validate_front_matter,
)

__all__ = [
    "DEFAULT_FORMAT",
    "CaptionConfig",
    "DocumentConfig",
    "TitleConfig",
    "format_path",
    "resolve_reference",
    "validate_config",
    "validate_front_matter",
]
