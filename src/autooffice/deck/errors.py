"""Error domain deck dengan kode stabil dan path field."""

from autooffice.errors import AutoOfficeError

DECK_SCHEMA = "DECK-SCHEMA"
DECK_UNKNOWN_KEY = "DECK-UNKNOWN-KEY"
DECK_YAML = "DECK-YAML"
DECK_INPUT = "DECK-INPUT"
DECK_COPY_RULE = "DECK-COPY-UNSUPPORTED-RULE"
DECK_TEMPLATE = "DECK-TEMPLATE"
DECK_OUTPUT = "DECK-OUTPUT"
DECK_TOOL = "DECK-TOOL"
DECK_RENDER = "DECK-RENDER"
DECK_FIT = "DECK-FIT"
DECK_SLIDES = "DECK-SLIDES"
DECK_UNSUPPORTED = "DECK-UNSUPPORTED"


class DeckError(AutoOfficeError):
    """Satu kegagalan domain deck yang membawa kode, path, dan pesan."""

    def __init__(self, code: str, message: str, *, path: str) -> None:
        self.code = code
        self.message = message
        self.path = path
        super().__init__(f"[{code}] {path}: {message}")


__all__ = [
    "DECK_COPY_RULE",
    "DECK_FIT",
    "DECK_INPUT",
    "DECK_OUTPUT",
    "DECK_RENDER",
    "DECK_SCHEMA",
    "DECK_SLIDES",
    "DECK_TEMPLATE",
    "DECK_TOOL",
    "DECK_UNKNOWN_KEY",
    "DECK_UNSUPPORTED",
    "DECK_YAML",
    "DeckError",
]
