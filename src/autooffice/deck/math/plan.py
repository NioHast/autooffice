"""Rencana math per shape yang diturunkan dari IR deck."""

from dataclasses import dataclass

from ..errors import DECK_UNSUPPORTED, DeckError
from ..model.ir import BlockIR, DeckIR
from ..template.spec import list_row_names, toc_group_row_names
from .text import Segment, needs_rewrite, split_math


@dataclass(frozen=True, slots=True)
class MathParagraph:
    """Satu paragraf shape beserta segmen math hasil parsing."""

    text: str
    path: str
    segments: tuple[Segment, ...]


@dataclass(frozen=True, slots=True)
class MathShape:
    """Satu shape teks yang memuat math pada slide tertentu."""

    slide_index: int
    shape_name: str
    paragraphs: tuple[MathParagraph, ...]


def _lines(text: str) -> tuple[str, ...]:
    """Pisahkan teks menjadi paragraf seperti binder."""
    return tuple(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))


def _single_line(text: str) -> str:
    """Normalisasi newline bullet seperti binder."""
    return text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")


def _payload_text(block: BlockIR, key: str) -> str:
    """Ambil teks payload yang sudah divalidasi schema."""
    value = block.payload.get(key)
    if not isinstance(value, str):
        raise DeckError(
            DECK_UNSUPPORTED,
            "payload math wajib berupa teks",
            path=f"{block.slot}.{key}",
        )
    return value


def _payload_items(block: BlockIR) -> tuple[str, ...]:
    """Ambil daftar item bullet yang sudah divalidasi schema."""
    value = block.payload.get("items")
    if not isinstance(value, (list, tuple)):
        raise DeckError(
            DECK_UNSUPPORTED,
            "payload bullet math wajib berupa array teks",
            path=block.slot,
        )
    return tuple(str(item) for item in value)


def _paragraph(text: str, path: str) -> MathParagraph:
    """Bangun satu paragraf rencana math."""
    return MathParagraph(text=text, path=path, segments=split_math(text, path=path))


def _text_paragraphs(block: BlockIR, slide_index: int) -> tuple[MathParagraph, ...]:
    """Paragraf untuk blok text, termasuk heading point atau step."""
    base = f"slides[{slide_index}].{block.slot}"
    paragraphs: list[MathParagraph] = []
    heading = block.payload.get("heading")
    if isinstance(heading, str) and heading:
        paragraphs.append(_paragraph(heading, f"{base}.heading"))
    text = _payload_text(block, "text")
    for line in _lines(text):
        paragraphs.append(_paragraph(line, f"{base}.text" if heading else base))
    return tuple(paragraphs)


def _bullet_paragraphs(block: BlockIR, slide_index: int) -> tuple[MathParagraph, ...]:
    """Paragraf untuk setiap item bullet."""
    return tuple(
        _paragraph(_single_line(item), f"slides[{slide_index}].{block.slot}[{index}]")
        for index, item in enumerate(_payload_items(block))
    )


def _numbered_shapes(block: BlockIR, slide_index: int) -> tuple[MathShape, ...]:
    """Shape teks per baris untuk TOC atau list bernomor."""
    shapes: list[MathShape] = []
    for index, paragraph in enumerate(_bullet_paragraphs(block, slide_index)):
        if block.kind == "toc_group":
            shape_name = toc_group_row_names(block.slot, index + 1)[1]
        else:
            shape_name = list_row_names(index + 1)[1]
        shape = _math_shape(
            slide_index,
            shape_name.removeprefix("ph_"),
            (paragraph,),
        )
        if shape is not None:
            shapes.append(shape)
    return tuple(shapes)


def _metric_shapes(block: BlockIR, slide_index: int) -> tuple[MathShape, ...]:
    """Shape nilai dan label untuk blok metric."""
    result: list[MathShape] = []
    for key in ("value", "label"):
        text = _payload_text(block, key)
        paragraphs = tuple(
            _paragraph(line, f"slides[{slide_index}].{block.slot}.{key}") for line in _lines(text)
        )
        shape = _math_shape(slide_index, f"{block.slot}_{key}", paragraphs)
        if shape is not None:
            result.append(shape)
    return tuple(result)


def _math_shape(
    slide_index: int,
    shape_name: str,
    paragraphs: tuple[MathParagraph, ...],
) -> MathShape | None:
    """Bentuk MathShape bila ada paragraf yang perlu ditulis ulang."""
    if not any(needs_rewrite(item.segments, item.text) for item in paragraphs):
        return None
    return MathShape(
        slide_index=slide_index,
        shape_name=shape_name,
        paragraphs=paragraphs,
    )


def math_shapes(deck: DeckIR) -> tuple[MathShape, ...]:
    """Kembalikan seluruh shape teks yang memuat math atau escape dolar."""
    result: list[MathShape] = []
    for slide_index, slide in enumerate(deck.slides):
        for block in slide.blocks:
            if block.kind == "text":
                shape = _math_shape(
                    slide_index,
                    block.slot,
                    _text_paragraphs(block, slide_index),
                )
                if shape is not None:
                    result.append(shape)
            elif block.kind == "bullets":
                shape = _math_shape(
                    slide_index,
                    block.slot,
                    _bullet_paragraphs(block, slide_index),
                )
                if shape is not None:
                    result.append(shape)
            elif block.kind in {"toc_group", "list_items"}:
                result.extend(_numbered_shapes(block, slide_index))
            elif block.kind == "metric":
                result.extend(_metric_shapes(block, slide_index))
    return tuple(result)


def count_math_segments(shapes: tuple[MathShape, ...]) -> int:
    """Hitung seluruh segmen math pada rencana shape."""
    return sum(
        1
        for shape in shapes
        for paragraph in shape.paragraphs
        for segment in paragraph.segments
        if segment.kind != "text"
    )


__all__ = [
    "MathParagraph",
    "MathShape",
    "count_math_segments",
    "math_shapes",
]
