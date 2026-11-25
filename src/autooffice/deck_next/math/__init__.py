"""Math deck: parsing sintaks, konversi OMML, dan rencana per shape."""

from .image import MathImageResult, render_math_image
from .omml import MathKind, PandocOmml, convert_latex
from .plan import MathParagraph, MathShape, count_math_segments, math_shapes
from .text import Segment, SegmentKind, needs_rewrite, split_math

__all__ = [
    "MathImageResult",
    "MathKind",
    "MathParagraph",
    "MathShape",
    "PandocOmml",
    "Segment",
    "SegmentKind",
    "convert_latex",
    "count_math_segments",
    "math_shapes",
    "needs_rewrite",
    "render_math_image",
    "split_math",
]
