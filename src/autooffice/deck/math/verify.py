"""Verifikasi OMML pada paket PPTX berdasarkan rencana math IR."""

from collections.abc import Sequence
from pathlib import Path

from lxml import etree

from ..errors import DeckError
from ..model.ir import DeckIR
from .omml import A14_M, M_OMATH, M_OMATH_PARA
from .package import (
    _a,
    _find_shape,
    _p,
    _paragraph_text,
    _parse_xml,
    _read_package,
    _slide_part_names,
)
from .plan import MathShape, count_math_segments, math_shapes


def _math_violations(paragraph: etree._Element, shape: MathShape, planned_index: int) -> list[str]:
    """Periksa satu paragraf terhadap segmen math IR."""
    planned = shape.paragraphs[planned_index]
    violations: list[str] = []
    math_segments = [segment for segment in planned.segments if segment.kind != "text"]
    elements = paragraph.findall(A14_M)
    prefix = f"slides[{shape.slide_index}] shape {shape.shape_name!r}"
    if len(elements) != len(math_segments):
        violations.append(
            f"{prefix} paragraf[{planned_index}] memuat {len(elements)} a14:m, "
            f"wajib {len(math_segments)}"
        )
    for element in elements:
        if element.find(f".//{M_OMATH}") is None:
            violations.append(f"{prefix} paragraf[{planned_index}] a14:m tanpa m:oMath")
    for element, segment in zip(elements, math_segments, strict=False):
        has_paragraph = element.find(f".//{M_OMATH_PARA}") is not None
        if segment.kind == "display" and not has_paragraph:
            violations.append(f"{prefix} paragraf[{planned_index}] math display tanpa m:oMathPara")
    expected_text = "".join(segment.value for segment in planned.segments if segment.kind == "text")
    actual_text = _paragraph_text(paragraph)
    if actual_text != expected_text:
        violations.append(
            f"{prefix} paragraf[{planned_index}] teks {actual_text!r} "
            f"tidak sama dengan IR {expected_text!r}"
        )
    return violations


def _shape_violations(root: etree._Element, shape: MathShape) -> list[str]:
    """Periksa satu shape math pada slide."""
    prefix = f"slides[{shape.slide_index}] shape {shape.shape_name!r}"
    try:
        element = _find_shape(root, shape.shape_name, f"slides[{shape.slide_index}]")
    except DeckError as error:
        return [error.message]
    text_body = element.find(_p("txBody"))
    if text_body is None:
        return [f"{prefix} tidak memiliki txBody"]
    paragraphs = text_body.findall(_a("p"))
    if len(paragraphs) != len(shape.paragraphs):
        return [
            f"{prefix} memuat {len(paragraphs)} paragraf, wajib {len(shape.paragraphs)}",
        ]
    violations: list[str] = []
    for index, paragraph in enumerate(paragraphs):
        violations.extend(_math_violations(paragraph, shape, index))
    return violations


def _math_element_violations(
    parts: dict[str, bytes],
    slide_parts: Sequence[str],
) -> tuple[list[str], int]:
    """Periksa setiap a14:m memuat m:oMath dan hitung total elemen."""
    violations: list[str] = []
    actual_total = 0
    for part_name in slide_parts:
        if part_name not in parts:
            violations.append(f"part slide {part_name!r} tidak ada di paket")
            continue
        root = _parse_xml(parts[part_name], part_name)
        elements = root.findall(f".//{A14_M}")
        actual_total += len(elements)
        for element in elements:
            if element.find(f".//{M_OMATH}") is None:
                violations.append(f"{part_name} memuat a14:m tanpa m:oMath")
    return violations, actual_total


def _math_shape_violations(
    parts: dict[str, bytes],
    slide_parts: Sequence[str],
    shapes: Sequence[MathShape],
) -> list[str]:
    """Periksa shape math per slide terhadap paket dan IR."""
    violations: list[str] = []
    grouped: dict[int, list[MathShape]] = {}
    for shape in shapes:
        grouped.setdefault(shape.slide_index, []).append(shape)
    for slide_index in sorted(grouped):
        if slide_index >= len(slide_parts):
            violations.append(f"slide index {slide_index} tidak ada di paket")
            continue
        part_name = slide_parts[slide_index]
        if part_name not in parts:
            continue
        root = _parse_xml(parts[part_name], part_name)
        for shape in grouped[slide_index]:
            violations.extend(_shape_violations(root, shape))
    return violations


def verify_math(path: Path, deck: DeckIR) -> list[str]:
    """Kembalikan pelanggaran OMML pada paket PPTX final."""
    shapes = math_shapes(deck)
    try:
        parts = _read_package(path)
        slide_parts = _slide_part_names(parts)
    except DeckError as error:
        return [error.message]
    violations, actual_total = _math_element_violations(parts, slide_parts)
    expected_total = count_math_segments(shapes)
    if actual_total != expected_total:
        violations.append(
            f"paket memuat {actual_total} a14:m, wajib {expected_total} segmen math IR"
        )
    violations.extend(_math_shape_violations(parts, slide_parts, shapes))
    return violations


__all__ = ["verify_math"]
