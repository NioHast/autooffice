"""Parser sintaks math inline dan display pada teks deck."""

from dataclasses import dataclass
from typing import Literal, Never

from ..errors import DECK_SCHEMA, DeckError

SegmentKind = Literal["text", "inline", "display"]


@dataclass(frozen=True, slots=True)
class Segment:
    """Satu potongan teks biasa atau ekspresi math."""

    kind: SegmentKind
    value: str


def _fail(path: str, message: str) -> Never:
    """Lempar error schema untuk sintaks math yang tidak lengkap."""
    raise DeckError(DECK_SCHEMA, message, path=path or "$")


def _find_close(text: str, start: int, marker: str) -> int:
    """Cari penutup math tanpa menganggap dolar yang di-escape sebagai penutup."""
    index = start
    while index < len(text):
        if text[index] == "\\":
            index += 2
            continue
        if text.startswith(marker, index):
            return index
        index += 1
    return -1


def _append_text(segments: list[Segment], buffer: list[str]) -> None:
    """Tambahkan buffer teks biasa bila tidak kosong."""
    if buffer:
        segments.append(Segment("text", "".join(buffer)))
        buffer.clear()


def split_math(text: str, *, path: str = "$") -> tuple[Segment, ...]:
    r"""Pecah teks menjadi segmen teks, math inline, dan math display.

    ``$...$`` menjadi segmen ``inline`` dan ``$$...$$`` menjadi segmen
    ``display``. Pasangan ``\\$`` menjadi dolar literal pada segmen teks.
    Dolar yang tidak berpasangan menghasilkan error schema pada ``path``.
    """
    segments: list[Segment] = []
    buffer: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "$":
            buffer.append("$")
            index += 2
            continue
        if char != "$":
            buffer.append(char)
            index += 1
            continue
        _append_text(segments, buffer)
        if text.startswith("$$", index):
            end = _find_close(text, index + 2, "$$")
            if end < 0:
                _fail(path, "dolar display tidak berpasangan")
            segments.append(Segment("display", text[index + 2 : end]))
            index = end + 2
        else:
            end = _find_close(text, index + 1, "$")
            if end < 0:
                _fail(path, "dolar inline tidak berpasangan")
            segments.append(Segment("inline", text[index + 1 : end]))
            index = end + 1
    if buffer:
        segments.append(Segment("text", "".join(buffer)))
    if not segments:
        return (Segment("text", text),)
    return tuple(segments)


def needs_rewrite(segments: tuple[Segment, ...], text: str) -> bool:
    """True bila segmen perlu ditulis ulang dari teks IR mentah."""
    if len(segments) != 1 or segments[0].kind != "text":
        return True
    return segments[0].value != text


__all__ = ["Segment", "SegmentKind", "needs_rewrite", "split_math"]
