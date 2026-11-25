"""Variant PPTX native menjadi staging artefak Google Slides.

Setiap chart native diganti rectangle pada rect yang sama. Shape teks yang
memuat math diganti picture PNG dengan alt text tanpa delimiter math. Part
chart beserta workbook tertanamnya dilepas dari package agar upload tidak
membawa chart native yang tidak dipakai.
"""

import io
import os
import tempfile
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.exc import PackageNotFoundError
from pptx.presentation import Presentation as PresentationType
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.slide import Slide
from pptx.util import Emu

from autooffice.design.theme import resolve_theme

from ..math.image import plain_text, render_math_image
from ..math.plan import MathShape, math_shapes
from ..model.ir import BlockIR, DeckIR
from ..render.build import normalize_package
from .errors import SlidesError

CHART_PLACEHOLDER_PREFIX = "autooffice-chart:"
DEFAULT_VARIANT_SUFFIX = ".slides-upload.pptx"
DEFAULT_THEME = "indigo"


@dataclass(frozen=True, slots=True)
class VariantResult:
    """Hasil variant Slides beserta warning math yang tidak menggagalkan build."""

    path: Path
    warnings: tuple[str, ...] = ()

    @property
    def output(self) -> Path:
        """Alias path output untuk pemanggil yang memakai nama eksplisit."""
        return self.path


def _slide_ids(deck: DeckIR | None, count: int) -> tuple[str, ...]:
    if deck is None:
        return tuple(f"s{index + 1:02d}" for index in range(count))
    slides = tuple(deck.slides)
    if len(slides) != count:
        raise SlidesError(
            f"Deck memuat {len(slides)} slide, PPTX memuat {count} slide.",
            path="deck.slides",
        )
    return tuple(slide.slide_id for slide in slides)


def _chart_blocks(deck: DeckIR | None, index: int) -> tuple[BlockIR, ...]:
    if deck is None:
        return ()
    return tuple(block for block in deck.slides[index].blocks if block.kind == "chart")


def _chart_block(blocks: tuple[BlockIR, ...], slot: str, ordinal: int) -> BlockIR | None:
    for block in blocks:
        if block.slot == slot:
            return block
    if len(blocks) == 1:
        return blocks[0]
    if 0 <= ordinal < len(blocks):
        return blocks[ordinal]
    return None


def _slot_for(shape_name: str, blocks: tuple[BlockIR, ...], ordinal: int) -> str:
    name = shape_name.strip()
    if name.startswith("ph_"):
        name = name[3:]
    if any(block.slot == name for block in blocks):
        return name
    if len(blocks) == 1:
        return blocks[0].slot
    if name.startswith("chart"):
        return name
    return f"chart{ordinal + 1}"


def _descr(shape: object) -> str:
    element = getattr(shape, "_element", None)
    if element is None:
        return ""
    try:
        properties = element.xpath(".//p:cNvPr")
    except AttributeError, ValueError:
        return ""
    if not properties:
        return ""
    value = properties[0].get("descr")
    return value if isinstance(value, str) else ""


def _geometry(shape: object, *, name: str) -> tuple[int, int, int, int]:
    values: list[int] = []
    for field_name in ("left", "top", "width", "height"):
        value = getattr(shape, field_name, None)
        if value is None:
            raise SlidesError(f"Shape '{name}' tidak memiliki geometry lengkap.", path=name)
        values.append(int(value))
    left, top, width, height = values
    if width <= 0 or height <= 0:
        raise SlidesError(f"Shape '{name}' memiliki geometry tidak valid.", path=name)
    return left, top, width, height


def _alt_for(block: BlockIR | None, descr: str) -> str:
    if block is not None and block.chart is not None and block.chart.alt.strip():
        return block.chart.alt
    return descr


def _replace_chart(
    slide: Slide,
    shape: GraphicFrame,
    *,
    slide_id: str,
    slot: str,
    alt: str,
) -> None:
    left, top, width, height = _geometry(shape, name=getattr(shape, "name", slot))
    rid = getattr(shape._element, "chart_rId", None)
    slide.shapes._spTree.remove(shape._element)
    if rid:
        slide.part.drop_rel(rid)
    rectangle = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Emu(left),
        Emu(top),
        Emu(width),
        Emu(height),
    )
    rectangle.name = f"{CHART_PLACEHOLDER_PREFIX}{slide_id}.{slot}"
    rectangle._element.nvSpPr.cNvPr.set("descr", alt)
    rectangle.fill.background()
    rectangle.line.fill.background()


def _slide_label(deck: DeckIR | None, index: int, ids: tuple[str, ...]) -> str:
    if deck is not None:
        return deck.slides[index].slide_id
    return ids[index]


def _replace_charts(
    slide: Slide,
    index: int,
    deck: DeckIR | None,
    slide_id: str,
) -> None:
    """Ganti seluruh chart native pada satu slide dengan placeholder rectangle."""
    chart_shapes = [shape for shape in list(slide.shapes) if getattr(shape, "has_chart", False)]
    blocks = _chart_blocks(deck, index)
    for ordinal, shape in enumerate(chart_shapes):
        if not isinstance(shape, GraphicFrame):
            raise SlidesError(
                f"Shape chart '{shape.name}' bukan graphicFrame.",
                path=str(shape.name),
            )
        slot = _slot_for(str(shape.name), blocks, ordinal)
        block = _chart_block(blocks, slot, ordinal)
        _replace_chart(
            slide,
            shape,
            slide_id=slide_id,
            slot=slot,
            alt=_alt_for(block, _descr(shape)),
        )


def _theme_ink(deck: DeckIR | None) -> str:
    """Warna teks math dari token ``colors.ink`` tema deck."""
    theme_name = deck.theme_name if deck is not None else DEFAULT_THEME
    return resolve_theme(theme_name).colors.ink


@dataclass(frozen=True, slots=True)
class _MathContext:
    """Warna, label slide, dan penampung warning untuk satu slide."""

    color: str
    slide_id: str
    warnings: list[str]


def _replace_shapes(
    presentation: PresentationType,
    deck: DeckIR | None,
    ids: tuple[str, ...],
    math_plan: Mapping[int, tuple[MathShape, ...]],
    warnings: list[str],
) -> None:
    """Terapkan penggantian chart dan math pada seluruh slide."""
    ink = _theme_ink(deck)
    for index, slide in enumerate(presentation.slides):
        slide_id = _slide_label(deck, index, ids)
        _replace_charts(slide, index, deck, slide_id)
        context = _MathContext(color=ink, slide_id=slide_id, warnings=warnings)
        for plan in math_plan.get(index, ()):
            shape = _find_shape(slide, plan.shape_name, slide_id=slide_id)
            _replace_math(slide, shape, plan, context)


def _math_plan(
    deck: DeckIR | None,
    slide_count: int,
) -> dict[int, tuple[MathShape, ...]]:
    """Kelompokkan rencana math per indeks slide."""
    if deck is None:
        return {}
    grouped: dict[int, list[MathShape]] = {}
    for shape in math_shapes(deck):
        if shape.slide_index >= slide_count:
            raise SlidesError(
                f"Shape math '{shape.shape_name}' berada di slide index "
                f"{shape.slide_index}, tetapi PPTX hanya memuat {slide_count} slide.",
                path=shape.shape_name,
            )
        grouped.setdefault(shape.slide_index, []).append(shape)
    return {index: tuple(shapes) for index, shapes in grouped.items()}


def _find_shape(slide: Slide, name: str, *, slide_id: str) -> BaseShape:
    matches = [shape for shape in slide.shapes if str(shape.name) == name]
    if len(matches) != 1:
        raise SlidesError(
            f"Shape math '{name}' pada slide '{slide_id}' ditemukan "
            f"{len(matches)} kali; wajib tepat satu.",
            path=name,
        )
    return matches[0]


def _contain_rect(
    rect: tuple[float, float, float, float],
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    """Skala gambar agar muat penuh di rect tanpa crop dan tanpa stretch."""
    left, top, width, height = rect
    if image_width <= 0 or image_height <= 0:
        raise SlidesError("PNG math memiliki ukuran tidak valid.")
    if image_width / image_height >= width / height:
        picture_width = width
        picture_height = width * image_height / image_width
    else:
        picture_height = height
        picture_width = height * image_width / image_height
    return (
        left + (width - picture_width) / 2,
        top + (height - picture_height) / 2,
        picture_width,
        picture_height,
    )


def _replace_math(
    slide: Slide,
    shape: BaseShape,
    plan: MathShape,
    context: _MathContext,
) -> None:
    text = "\n".join(paragraph.text for paragraph in plan.paragraphs)
    image = render_math_image(text, color=context.color)
    if image.warning is not None:
        context.warnings.append(
            f"math slide '{context.slide_id}' shape '{plan.shape_name}': {image.warning}"
        )
    rect = _geometry(shape, name=plan.shape_name)
    picture_left, picture_top, picture_width, picture_height = _contain_rect(
        rect,
        image.width,
        image.height,
    )
    picture = slide.shapes.add_picture(
        io.BytesIO(image.png),
        Emu(round(picture_left)),
        Emu(round(picture_top)),
        Emu(round(picture_width)),
        Emu(round(picture_height)),
    )
    picture.name = str(getattr(shape, "name", plan.shape_name))
    picture._element.xpath("./p:nvPicPr/p:cNvPr")[0].set("descr", plain_text(text))
    slide.shapes._spTree.remove(shape._element)


def _variant_package(
    presentation: PresentationType,
    output: Path,
    *,
    title: str,
    author: str,
) -> None:
    temporary: Path | None = None
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{output.name}.",
            suffix=".tmp",
            dir=output.parent,
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        presentation.save(str(temporary))
        data = normalize_package(
            temporary.read_bytes(),
            title=title,
            author=author,
        )
        temporary.write_bytes(data)
        os.replace(temporary, output)
        temporary = None
    except OSError as error:
        raise SlidesError(
            f"Variant Slides tidak dapat ditulis: {output}: {error}",
            path=str(output),
        ) from error
    finally:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)


def build_slides_variant_result(
    pptx_path: str | Path,
    output_path: str | Path | DeckIR | None = None,
    deck: DeckIR | None = None,
    *,
    title: str | None = None,
    author: str | None = None,
) -> VariantResult:
    """Buat staging PPTX Slides dan kembalikan warning math yang muncul."""
    source = Path(pptx_path)
    if output_path is not None and not isinstance(output_path, str | Path):
        if deck is not None:
            raise SlidesError("Deck diberikan dua kali pada build_slides_variant.")
        deck = output_path
        output_path = None
    output = (
        Path(output_path)
        if output_path is not None
        else source.with_name(f"{source.stem}{DEFAULT_VARIANT_SUFFIX}")
    )
    try:
        presentation = Presentation(str(source))
    except (OSError, ValueError, PackageNotFoundError) as error:
        raise SlidesError(
            f"PPTX tidak dapat dibaca: {source}: {error}",
            path=str(source),
        ) from error
    ids = _slide_ids(deck, len(presentation.slides))
    math_plan = _math_plan(deck, len(presentation.slides))
    warnings: list[str] = []
    _replace_shapes(presentation, deck, ids, math_plan, warnings)
    meta: Mapping[str, object] = deck.meta if deck is not None else {}
    core = presentation.core_properties
    effective_title = title if title is not None else str(meta.get("title", ""))
    if not effective_title:
        effective_title = core.title or ""
    effective_author = author if author is not None else str(meta.get("author", ""))
    if not effective_author:
        effective_author = core.author or ""
    _variant_package(
        presentation,
        output,
        title=effective_title,
        author=effective_author,
    )
    return VariantResult(path=output, warnings=tuple(warnings))


def build_slides_variant(
    pptx_path: str | Path,
    output_path: str | Path | DeckIR | None = None,
    deck: DeckIR | None = None,
    *,
    title: str | None = None,
    author: str | None = None,
) -> Path:
    """Buat staging PPTX Slides dari PPTX native.

    Signature utama adalah ``build_slides_variant(pptx, output, deck)``.
    ``build_slides_variant(pptx, deck)`` juga diterima dan menulis staging di
    samping input dengan suffix ``.slides-upload.pptx``. Warning math tersedia
    lewat ``build_slides_variant_result``.
    """
    return build_slides_variant_result(
        pptx_path,
        output_path,
        deck,
        title=title,
        author=author,
    ).path


build_variant = build_slides_variant
make_slides_variant = build_slides_variant

__all__ = [
    "CHART_PLACEHOLDER_PREFIX",
    "DEFAULT_VARIANT_SUFFIX",
    "VariantResult",
    "build_slides_variant",
    "build_slides_variant_result",
    "build_variant",
    "make_slides_variant",
]
