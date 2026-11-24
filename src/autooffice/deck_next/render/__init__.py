"""Render deck v2 ke PPTX native melalui binder template."""

from .binder import AsposeBinder, TableFit, TableIR, TemplateBinder
from .build import BuildResult, build_deck

__all__ = [
    "AsposeBinder",
    "BuildResult",
    "TableFit",
    "TableIR",
    "TemplateBinder",
    "build_deck",
]
