"""Render deck v2 ke PPTX native melalui binder template."""

from .binder import AsposeBinder, TableIR, TemplateBinder
from .build import BuildResult, build_deck

__all__ = ["AsposeBinder", "BuildResult", "TableIR", "TemplateBinder", "build_deck"]
