"""Tes satu jalur validasi input deck v2."""

from pathlib import Path

import pytest

from autooffice.deck.assets import deck_asset_error, missing_deck_assets
from autooffice.deck.errors import DECK_INPUT, DECK_TEMPLATE, DeckError
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR
from autooffice.deck.validation import (
    ValidationIssue,
    ValidationResult,
    require_valid_deck,
    validate_deck_inputs,
)


def _deck(
    *,
    theme: str = "indigo",
    text: str = "Judul Bersih",
    image_source: str | None = None,
) -> DeckIR:
    blocks = [BlockIR(slot="title", kind="text", payload={"text": text})]
    if image_source is not None:
        blocks.append(
            BlockIR(
                slot="image1",
                kind="image",
                payload={"source": image_source, "alt": "Foto"},
            )
        )
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji", "author": "Penulis"},
        theme_name=theme,
        slides=(
            SlideIR(
                slide_id="s01",
                layout="image-full" if image_source is not None else "table",
                order=0,
                blocks=tuple(blocks),
            ),
        ),
    )


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text("schema: autooffice.deck/v2\n", encoding="utf-8")
    return source


def _invalid_transcript(tmp_path: Path) -> Path:
    transcript = tmp_path / "transcripts.md"
    transcript.write_text(
        "## s99. Asing\n\n### Indonesia\n\nHalo.\n",
        encoding="utf-8",
    )
    return transcript


def test_validate_deck_inputs_keeps_fixed_issue_order(tmp_path: Path) -> None:
    source = _source(tmp_path)
    _invalid_transcript(tmp_path)
    deck = _deck(
        theme="tidak-ada",
        text="Solusi terbaik untuk tim",
        image_source="assets/hilang.png",
    )

    result = validate_deck_inputs(deck, source)

    assert result.has_errors is True
    assert [issue.code for issue in result.issues] == [
        DECK_TEMPLATE,
        DECK_INPUT,
        DECK_INPUT,
        DECK_INPUT,
    ]
    assert "copy checker menemukan error" in result.issues[1].message
    assert "banned_phrases" in result.issues[1].message
    assert result.issues[2].path is not None
    assert result.issues[2].path.endswith("transcripts.md:1")
    assert result.issues[3].message.startswith("aset deck tidak valid:")
    assert [diagnostic.rule for diagnostic in result.diagnostics] == ["banned_phrases"]


def test_require_valid_deck_raises_first_error(tmp_path: Path) -> None:
    source = _source(tmp_path)
    deck = _deck(theme="tidak-ada", text="Solusi terbaik untuk tim")

    result = validate_deck_inputs(deck, source)
    assert result.issues

    with pytest.raises(DeckError) as caught:
        require_valid_deck(deck, source)

    assert caught.value.code == DECK_TEMPLATE
    assert caught.value.path == result.issues[0].path


def test_require_valid_deck_uses_build_copy_message(tmp_path: Path) -> None:
    source = _source(tmp_path)
    deck = _deck(text="Solusi terbaik untuk tim")

    with pytest.raises(DeckError) as caught:
        require_valid_deck(deck, source)

    assert caught.value.code == DECK_INPUT
    assert caught.value.path == str(source)
    assert caught.value.message.startswith("copy checker menemukan error:")
    assert "banned_phrases" in caught.value.message


def test_validate_deck_inputs_returns_warnings_and_transcript(tmp_path: Path) -> None:
    source = _source(tmp_path)
    transcript = tmp_path / "transcripts.md"
    transcript.write_text(
        "## s01. Judul\n\n### Indonesia\n\nIsi transkrip.\n",
        encoding="utf-8",
    )
    deck = _deck(text=" ".join(["kata"] * 26))

    result = validate_deck_inputs(deck, source)

    assert result.issues == ()
    assert result.transcript_file == transcript
    assert any("sentence_length" in warning for warning in result.warnings)
    assert [diagnostic.rule for diagnostic in result.diagnostics] == ["sentence_length"]


def test_validate_deck_inputs_reports_missing_asset_like_engine(tmp_path: Path) -> None:
    source = _source(tmp_path)
    deck = _deck(image_source="assets/hilang.png")

    result = validate_deck_inputs(deck, source)
    expected = deck_asset_error(source, missing_deck_assets(deck, tmp_path))

    assert len(result.issues) == 1
    assert result.issues[0].code == DECK_INPUT
    assert result.issues[0].message == expected.message
    assert result.issues[0].path == expected.path


def test_validation_issue_and_result_are_stable_values() -> None:
    issue = ValidationIssue(
        code="DECK-INPUT",
        message="contoh",
        path="deck.yaml",
        severity="error",
    )
    result = ValidationResult(issues=(issue,), warnings=())

    assert result.has_errors is True
    assert result.issues[0] == issue
    assert result.diagnostics == ()
