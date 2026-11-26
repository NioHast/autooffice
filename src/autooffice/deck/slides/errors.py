"""Error terpadu untuk adapter Google Slides deck v2."""

from typing import Never

from ..errors import DECK_SLIDES, DeckError


class SlidesError(DeckError):
    """Kegagalan adapter Slides yang selalu memakai kode ``DECK-SLIDES``."""

    def __init__(self, message: str, *, path: str = "$") -> None:
        super().__init__(DECK_SLIDES, message, path=path)


def fail(message: str, *, path: str = "$") -> Never:
    """Lempar satu error adapter Slides."""
    raise SlidesError(message, path=path)


__all__ = ["DECK_SLIDES", "SlidesError", "fail"]
