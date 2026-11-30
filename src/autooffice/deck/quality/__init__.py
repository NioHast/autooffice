"""Pemeriksaan kualitas struktural deck v2 tanpa I/O."""

from .flat import (
    AVAILABLE_VISUAL_LAYOUT_NAMES,
    NO_VISUAL_RECOMMENDATION,
    PROSE_LAYOUT,
    PROSE_RECOMMENDATION,
    RULE_LAYOUT_RATIO,
    RULE_NO_VISUAL,
    RULE_PROSE_RATIO,
    RULE_PROSE_RUN,
    STRUCTURAL_LAYOUTS,
    VISUAL_LAYOUT_NAMES,
    VISUAL_LAYOUTS,
    FlatIssue,
    check_flat,
    is_prose_slide,
)

__all__ = [
    "AVAILABLE_VISUAL_LAYOUT_NAMES",
    "NO_VISUAL_RECOMMENDATION",
    "PROSE_LAYOUT",
    "PROSE_RECOMMENDATION",
    "RULE_LAYOUT_RATIO",
    "RULE_NO_VISUAL",
    "RULE_PROSE_RATIO",
    "RULE_PROSE_RUN",
    "STRUCTURAL_LAYOUTS",
    "VISUAL_LAYOUTS",
    "VISUAL_LAYOUT_NAMES",
    "FlatIssue",
    "check_flat",
    "is_prose_slide",
]
