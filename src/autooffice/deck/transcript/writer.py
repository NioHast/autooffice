"""Penulis artefak transkrip untuk build deck v2."""

from pathlib import Path

from ..errors import DECK_OUTPUT, DeckError


def write_transcript_copy(source: str | Path, destination: str | Path) -> Path:
    """Salin ``transcripts.md`` byte demi byte ke direktori output."""
    source_path = Path(source)
    destination_path = Path(destination)
    try:
        data = source_path.read_bytes()
    except OSError as error:
        raise DeckError(
            DECK_OUTPUT,
            f"transkrip sumber tidak dapat dibaca: {error}",
            path=str(source_path),
        ) from error
    try:
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_path.write_bytes(data)
    except OSError as error:
        raise DeckError(
            DECK_OUTPUT,
            f"transkrip tidak dapat ditulis: {error}",
            path=str(destination_path),
        ) from error
    return destination_path


__all__ = ["write_transcript_copy"]
