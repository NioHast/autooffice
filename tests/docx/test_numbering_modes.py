"""Tes sumber tunggal mode penomoran heading dan pemetaannya."""

import pytest

from autooffice.docx.numbering import (
    ARABIC_DOTTED,
    DEFAULT_HEADING_NUMBERING,
    FILTER_NUMBERING,
    HEADING_NUM_IDS,
    HEADING_NUMBERING_VALUES,
    ROMAN_CHAPTER,
    heading_num_id,
)


def test_supported_modes_are_ordered_and_documented() -> None:
    assert HEADING_NUMBERING_VALUES == (ROMAN_CHAPTER, ARABIC_DOTTED)
    assert DEFAULT_HEADING_NUMBERING == ROMAN_CHAPTER


def test_modes_map_to_reference_num_ids() -> None:
    assert HEADING_NUM_IDS == {ROMAN_CHAPTER: 1, ARABIC_DOTTED: 2}
    assert heading_num_id(ROMAN_CHAPTER) == 1
    assert heading_num_id(ARABIC_DOTTED) == 2


def test_modes_map_to_filter_metadata() -> None:
    assert FILTER_NUMBERING == {ROMAN_CHAPTER: "BAB_ROMAN", ARABIC_DOTTED: "ARABIC_DOTTED"}


def test_unknown_mode_is_rejected() -> None:
    with pytest.raises(ValueError, match="tidak dikenal") as error:
        heading_num_id("upper_roman")

    assert "upper_roman" in str(error.value)
