"""Render blok PlantUML untuk engine DOCX generasi baru.

:func:`render_plantuml` mengganti code fence PlantUML dengan gambar Markdown,
menulis PNG ke ``workspace/gambar``, dan menulis Markdown materialized ke
``workspace/document.md``. :func:`render_plantuml_text` melakukan render yang
sama tanpa menulis Markdown sehingga pipeline dapat menulis materialized satu
kali setelah seluruh transformasi teks selesai. Modul ini tidak mengimpor
engine DOCX lama dan tidak mengubah urutan build.
"""

from .constants import (
    CACHE_FORMAT,
    DEFAULT_TIMEOUT,
    IMAGE_DIR,
    JAVA_ENV_VAR,
    JAVA_HOME_ENV_VAR,
    PLANTUML_ENV_VAR,
    SOURCE_DATE_EPOCH,
)
from .errors import PlantUmlError
from .extract import PlantUmlBlock, extract_blocks
from .hashing import render_hash
from .materialize import render_plantuml, render_plantuml_text, write_markdown
from .options import RenderOptions, RenderSettings
from .tools import find_plantuml

__all__ = [
    "CACHE_FORMAT",
    "DEFAULT_TIMEOUT",
    "IMAGE_DIR",
    "JAVA_ENV_VAR",
    "JAVA_HOME_ENV_VAR",
    "PLANTUML_ENV_VAR",
    "SOURCE_DATE_EPOCH",
    "PlantUmlBlock",
    "PlantUmlError",
    "RenderOptions",
    "RenderSettings",
    "extract_blocks",
    "find_plantuml",
    "render_hash",
    "render_plantuml",
    "render_plantuml_text",
    "write_markdown",
]
