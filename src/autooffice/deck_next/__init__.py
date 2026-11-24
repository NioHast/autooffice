"""Domain deck: schema, IR, dan kontrak template."""

from .config.loader import load_deck
from .errors import DeckError
from .model.ir import BlockIR, DeckIR, SlideIR, TableIR
from .render.binder import AsposeBinder, TemplateBinder
from .render.build import BuildResult, build_deck
from .template.contract import TemplateReport, assert_template, check_template
from .verify.output import verify_output

__all__ = [
    "AsposeBinder",
    "BlockIR",
    "BuildResult",
    "DeckError",
    "DeckIR",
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
