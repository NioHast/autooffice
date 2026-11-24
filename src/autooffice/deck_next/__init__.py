"""Domain deck: schema, IR, dan kontrak template."""

from .config.loader import load_deck
from .errors import DeckError
from .model.ir import BlockIR, DeckIR, SlideIR
from .template.contract import TemplateReport, assert_template, check_template

__all__ = [
    "BlockIR",
    "DeckError",
    "DeckIR",
    "SlideIR",
    "TemplateReport",
    "assert_template",
    "check_template",
    "load_deck",
]
