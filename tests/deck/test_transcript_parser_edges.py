"""Tes edge parser transkrip deck v2."""

from pathlib import Path

import pytest

from autooffice.deck.errors import DECK_INPUT, DeckError
from autooffice.deck.transcript import parse_transcript
from autooffice.deck.transcript.parser import _buffer_for, _SectionBuilder, load_transcript


def _parse_error(text: str) -> DeckError:
    with pytest.raises(DeckError) as caught:
        parse_transcript(text, ("s01",))
    return caught.value


def test_text_outside_slide_is_rejected() -> None:
    error = _parse_error("teks liar\n")

    assert error.code == DECK_INPUT
    assert "di luar bagian slide" in error.message


def test_content_before_language_heading_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n\nteks tanpa bahasa\n")

    assert "### Indonesia" in error.message


def test_section_without_indonesian_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n\n")

    assert "wajib memiliki '### Indonesia'" in error.message


def test_empty_prose_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n### Indonesia\n\n   \n")

    assert "tidak boleh kosong" in error.message


def test_invalid_section_heading_is_rejected() -> None:
    error = _parse_error("## s01 Judul\n")

    assert "Heading bagian" in error.message


def test_top_level_heading_before_section_is_allowed() -> None:
    transcript = parse_transcript(
        "# Transkrip\n\n## s01. Judul\n### Indonesia\n\nHalo.\n",
        ("s01",),
    )

    assert transcript.sections[0].indonesian.text == "Halo."


def test_unknown_heading_inside_section_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n### Indonesia\n\nHalo.\n# Liar\n")

    assert "Heading tidak dikenal" in error.message


def test_english_before_indonesian_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n### English\n\nHello.\n")

    assert "sebelum" in error.message


def test_duplicate_language_headings_are_rejected() -> None:
    duplicate_id = _parse_error("## s01. Judul\n### Indonesia\n\nHalo.\n### Indonesia\n\nLagi.\n")
    duplicate_en = _parse_error(
        "## s01. Judul\n### Indonesia\n\nHalo.\n### English\n\nHello.\n### English\n\nAgain.\n"
    )

    assert "duplikat" in duplicate_id.message
    assert "duplikat" in duplicate_en.message


def test_unknown_language_heading_is_rejected() -> None:
    error = _parse_error("## s01. Judul\n### French\n\nBonjour.\n")

    assert "tidak dikenal" in error.message


def test_duplicate_and_invalid_duration_are_rejected() -> None:
    duplicate = _parse_error(
        "## s01. Judul\n### Indonesia\n\nHalo.\n"
        "**Perkiraan durasi:** 1 detik\n**Perkiraan durasi:** 2 detik\n"
    )
    invalid = _parse_error(
        "## s01. Judul\n### Indonesia\n\nHalo.\n**Perkiraan durasi:** dua detik\n"
    )

    assert "hanya boleh muncul sekali" in duplicate.message
    assert "harus berbentuk" in invalid.message


def test_buffer_for_falls_back_for_both_languages() -> None:
    builder = _SectionBuilder(slide_id="s01", title="Judul", heading_line=1)

    assert _buffer_for(builder, "id") is builder.indonesian
    assert _buffer_for(builder, "en") is builder.english


def test_load_transcript_reports_missing_file(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak dapat dibaca"):
        load_transcript(tmp_path / "missing.md", ("s01",))


def test_load_transcript_reports_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "transcripts.md"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(DeckError, match="UTF-8"):
        load_transcript(path, ("s01",))
