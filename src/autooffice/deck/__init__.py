"""Domain deck: schema, IR, dan kontrak template."""

from .cache import CACHE_ROOT, OMML_SUBDIR, PLANTUML_SUBDIR, REQUIRED_CACHE_DIRS
from .config.loader import load_deck
from .errors import DeckError
from .model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR, TableIR
from .render.binder import AsposeBinder, TemplateBinder
from .render.build import BuildResult, build_deck
from .template.contract import TemplateReport, assert_template, check_template
from .verify.output import verify_output

__all__ = [
    "CACHE_ROOT",
    "OMML_SUBDIR",
    "PLANTUML_SUBDIR",
    "REQUIRED_CACHE_DIRS",
    "AsposeBinder",
    "BlockIR",
    "BuildResult",
    "ChartIR",
    "DeckError",
    "DeckIR",
    "SeriesIR",
    "SlideIR",
    "TableIR",
    "TemplateBinder",
    "TemplateReport",
    "assert_template",
    "build_deck",
    "check_template",
    "load_deck",
    "verify_output",
]
