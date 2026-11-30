"""Tes copy checker dan transkrip ringkas deck v2."""

import json
from pathlib import Path

import pytest

from autooffice.cli.main import main
from autooffice.deck.copy import (
    AllowEntry,
    CopyConfig,
    CopyConfigError,
    Diagnostic,
    check_copy,
    has_errors,
    load_copy_config,
    loads_copy_config,
)
from autooffice.deck.errors import DECK_COPY_RULE, DECK_INPUT, DeckError
from autooffice.deck.model.ir import BlockIR, CardIR, DeckIR, SlideIR
from autooffice.deck.render.build import build_deck
from autooffice.deck.transcript import parse_transcript, transcript_path

LONG_TITLE = " ".join(["kata"] * 26)


def _deck(title: str, *, notes: str | None = None) -> DeckIR:
    blocks = [BlockIR(slot="title", kind="text", payload={"text": title})]
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji", "author": "Penulis"},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="content",
                order=0,
                blocks=tuple(blocks),
                notes=notes,
            ),
        ),
    )


def _deck_yaml(title: str, *, notes: str | None = None) -> str:
    lines = [
        "schema: autooffice.deck/v2",
        "meta:",
        "  title: Uji Copy",
        "  author: Penulis",
        "theme:",
        "  name: indigo",
        "slides:",
        "  - id: s01",
        "    layout: flow",
        "    kicker: KONTEKS",
        f"    title: {json.dumps(title, ensure_ascii=False)}",
        '    step1: {heading: "01", text: "Satu"}',
        '    step2: {heading: "02", text: "Dua"}',
        '    step3: {heading: "03", text: "Tiga"}',
        '    step4: {heading: "04", text: "Empat"}',
    ]
    if notes is not None:
        lines.append(f"    note: {json.dumps(notes, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def _transcript_yaml() -> str:
    return "\n".join(
        [
            "# Transkrip Uji",
            "",
            "## s01. Pembuka",
            "**Perkiraan durasi:** 30 detik",
            "",
            "### Indonesia",
            "",
            "Halo semua.",
            "",
            "### English",
            "",
            "Hello everyone.",
            "",
        ]
    )


def _write_deck(path: Path, title: str, *, notes: str | None = None) -> Path:
    path.write_text(_deck_yaml(title, notes=notes), encoding="utf-8")
    return path


def test_banned_phrase_is_error_with_slide_and_block() -> None:
    diagnostics = check_copy(_deck("Solusi terbaik untuk tim"))

    assert [(item.rule, item.severity, item.slide_id, item.block_id) for item in diagnostics] == [
        ("banned_phrases", "error", "s01", "title")
    ]
    assert has_errors(diagnostics) is True


def test_card_body_uses_card_locator_and_copy_rules() -> None:
    card = CardIR(
        title="Judul bersih",
        body="Solusi terbaik \u2014 cepat.",
        source="Sumber bersih",
    )
    deck = DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji", "author": "Penulis"},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="cards-3",
                order=0,
                blocks=(),
                cards=(card,),
            ),
        ),
    )

    diagnostics = check_copy(deck)

    assert [(item.rule, item.block_id) for item in diagnostics] == [
        ("banned_phrases", "cards[0].body"),
        ("dash", "cards[0].body"),
    ]
    assert all(item.locator == "s01.cards[0].body" for item in diagnostics)


def test_card_bullets_use_per_item_locator_and_allow_key() -> None:
    card = CardIR(
        title="Judul bersih",
        bullets=("Solusi terbaik untuk tim.", "Butir bersih."),
    )
    deck = DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji", "author": "Penulis"},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="cards-2",
                order=0,
                blocks=(),
                cards=(card,),
            ),
        ),
    )

    diagnostics = check_copy(deck)

    assert [(item.rule, item.block_id) for item in diagnostics] == [
        ("banned_phrases", "cards[0].bullets[0]")
    ]
    assert diagnostics[0].locator == "s01.cards[0].bullets[0]"

    config = CopyConfig(
        allow=(
            AllowEntry(
                key="s01.cards[0].bullets[0]",
                rules=("banned_phrases",),
                reason="Butir contoh yang disengaja.",
            ),
        )
    )
    assert check_copy(deck, config) == ()


def test_em_dash_and_en_dash_are_errors() -> None:
    em = check_copy(_deck("Pendekatan \u2014 cepat"))
    en = check_copy(_deck("Rentang 10\u201320 menit"))

    assert [item.rule for item in em] == ["dash"]
    assert [item.rule for item in en] == ["dash"]
    assert all(item.severity == "error" for item in (*em, *en))


def test_sentence_length_is_warning() -> None:
    diagnostics = check_copy(_deck(LONG_TITLE))

    assert [(item.rule, item.severity, item.block_id) for item in diagnostics] == [
        ("sentence_length", "warning", "title")
    ]
    assert has_errors(diagnostics) is False


def test_allow_with_reason_suppresses_matching_diagnostic() -> None:
    config = loads_copy_config(
        "\n".join(
            [
                "schema: 1",
                "allow:",
                "  - key: s01.title",
                "    rules: [banned_phrases]",
                "    reason: kutipan langsung dari narasumber",
                "",
            ]
        )
    )

    assert check_copy(_deck("Solusi terbaik untuk tim"), config) == ()


def test_allow_requires_reason() -> None:
    with pytest.raises(CopyConfigError, match="reason"):
        loads_copy_config(
            "\n".join(
                [
                    "schema: 1",
                    "allow:",
                    "  - key: s01.title",
                    "    rules: [dash]",
                    "",
                ]
            )
        )


def test_default_targets_check_notes_and_transcript() -> None:
    deck = _deck("Judul Bersih", notes="Solusi terbaik ada di catatan.")
    transcript = parse_transcript(
        "## s01. Judul\n\n### Indonesia\n\nSolusi terbaik ada di transkrip.\n",
        ["s01"],
    )

    notes_diagnostics = check_copy(deck)
    transcript_diagnostics = check_copy(_deck("Judul Bersih"), transcript=transcript)

    assert [item.block_id for item in notes_diagnostics] == ["notes"]
    assert [item.block_id for item in transcript_diagnostics] == ["transcript.id"]


@pytest.mark.parametrize("locator", ["s01.notes", "s01.note"])
def test_note_allow_accepts_legacy_and_new_locators(locator: str) -> None:
    config = loads_copy_config(
        "\n".join(
            [
                "schema: 1",
                "allow:",
                f"  - key: {locator}",
                "    rules: [banned_phrases]",
                "    reason: catatan pembicara sudah disetujui",
                "",
            ]
        )
    )
    deck = _deck("Judul Bersih", notes="Solusi terbaik ada di catatan.")

    assert check_copy(deck, config) == ()


def test_targets_can_disable_notes_and_transcript() -> None:
    config = loads_copy_config("schema: 1\ntargets:\n  notes: false\n  transcript: false\n")
    deck = _deck("Judul Bersih", notes="Solusi terbaik ada di catatan.")
    transcript = parse_transcript(
        "## s01. Judul\n\n### Indonesia\n\nSolusi terbaik ada di transkrip.\n",
        ["s01"],
    )

    assert check_copy(deck, config, transcript=transcript) == ()


def test_legacy_rule_configuration_is_rejected_hard() -> None:
    with pytest.raises(CopyConfigError) as caught:
        loads_copy_config(
            "\n".join(
                [
                    "schema: 1",
                    "rules:",
                    "  title_case:",
                    "    severity: error",
                    "  sentence_length:",
                    "    max_words: 4",
                    "",
                ]
            )
        )

    error = caught.value
    assert error.code == DECK_COPY_RULE
    assert error.path.endswith("rules.title_case")
    assert "title_case" in error.message
    assert "banned_phrases, dash, dan sentence_length" in error.message


def test_transcript_valid_maps_by_slide_id_and_duration() -> None:
    transcript = parse_transcript(
        "\n".join(
            [
                "# Transkrip Bebas",
                "",
                "## s02. Penutup",
                "",
                "### Indonesia",
                "",
                "Penutup.",
                "",
                "**Perkiraan durasi:** 15 detik",
                "",
                "## s01. Pembuka",
                "",
                "### Indonesia",
                "",
                "Pembuka.",
                "",
            ]
        ),
        ("s01", "s02"),
    )

    assert [section.slide_id for section in transcript.sections] == ["s02", "s01"]
    assert transcript.by_slide_id["s02"].duration_seconds == 15
    assert transcript.by_slide_id["s01"].english is None


@pytest.mark.parametrize(
    ("transcript", "line", "message"),
    [
        ("## s99. Asing\n\n### Indonesia\n\nHalo.\n", 1, "tidak dikenal"),
        (
            "## s01. Pembuka\n\n### Indonesia\n\nHalo.\n\n"
            "## s01. Duplikat\n\n### Indonesia\n\nHalo lagi.\n",
            7,
            "duplikat",
        ),
        (
            "## s01. Pembuka\n\n### Indonesia\n\nHalo.\n\n**Perkiraan durasi:** 0 detik\n",
            7,
            "Durasi",
        ),
    ],
)
def test_transcript_invalid_inputs_are_deck_input_with_line(
    transcript: str,
    line: int,
    message: str,
) -> None:
    with pytest.raises(DeckError) as caught:
        parse_transcript(transcript, ("s01",))

    assert caught.value.code == DECK_INPUT
    assert str(caught.value.path).endswith(f":{line}")
    assert message in caught.value.message


def test_build_writes_transcript_artifact_byte_identical(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Judul Bersih")
    transcript_source = tmp_path / "transcripts.md"
    transcript_source.write_text(_transcript_yaml(), encoding="utf-8")
    first_output = tmp_path / "first" / "deck.pptx"
    second_output = tmp_path / "second" / "deck.pptx"

    first = build_deck(source, first_output)
    second = build_deck(source, second_output)

    expected = tmp_path / "first" / "deck.transcript.md"
    assert first.transcript_path == expected
    assert second.transcript_path is not None
    assert expected.read_bytes() == transcript_source.read_bytes()
    assert first.output.read_bytes() == second.output.read_bytes()
    assert first.transcript_path.read_bytes() == second.transcript_path.read_bytes()


def test_build_with_copy_warning_and_transcript_succeeds(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Judul dengan lima kata tambahan")
    (tmp_path / "copy.yaml").write_text(
        "schema: 1\nrules:\n  sentence_length:\n    max_words: 4\n",
        encoding="utf-8",
    )
    (tmp_path / "transcripts.md").write_text(_transcript_yaml(), encoding="utf-8")

    first = build_deck(source, tmp_path / "first" / "deck.pptx")
    second = build_deck(source, tmp_path / "second" / "deck.pptx")

    assert first.output.is_file()
    assert first.transcript_path is not None
    assert first.transcript_path.is_file()
    assert any("sentence_length" in warning for warning in first.warnings)
    assert [item.rule for item in first.diagnostics] == ["sentence_length"]
    assert first.output.read_bytes() == second.output.read_bytes()
    assert first.transcript_path.read_bytes() == second.transcript_path.read_bytes()


def test_build_copy_error_fails_before_output(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Solusi terbaik untuk tim")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_INPUT
    assert "banned_phrases" in caught.value.message
    assert not output.exists()


def test_build_copy_warning_is_recorded_and_build_succeeds(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", LONG_TITLE)
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(source, output)

    assert output.is_file()
    assert any("sentence_length" in warning for warning in result.warnings)
    assert [item.rule for item in result.diagnostics] == ["sentence_length"]


def test_build_copy_allow_from_copy_yaml_lets_build_pass(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Solusi terbaik untuk tim")
    (tmp_path / "copy.yaml").write_text(
        "\n".join(
            [
                "schema: 1",
                "allow:",
                "  - key: s01.title",
                "    rules: [banned_phrases]",
                "    reason: kutipan langsung",
                "",
            ]
        ),
        encoding="utf-8",
    )

    result = build_deck(source, tmp_path / "out" / "deck.pptx")

    assert result.output.is_file()
    assert result.diagnostics == ()


def test_build_transcript_error_fails_before_output(tmp_path: Path) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Judul Bersih")
    (tmp_path / "transcripts.md").write_text(
        "## s99. Asing\n\n### Indonesia\n\nHalo.\n",
        encoding="utf-8",
    )
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(source, output)

    assert caught.value.code == DECK_INPUT
    assert str(caught.value.path).endswith(":1")
    assert not output.exists()


def test_load_copy_config_reads_file_next_to_deck(tmp_path: Path) -> None:
    config_path = tmp_path / "copy.yaml"
    config_path.write_text("schema: 1\nrules:\n  dash:\n    severity: off\n", encoding="utf-8")

    config = load_copy_config(config_path, deck_dir=tmp_path)

    assert config.rule("dash").active is False


def test_cli_check_runs_copy_and_transcript(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path / "deck.yaml", LONG_TITLE)
    (tmp_path / "transcripts.md").write_text(_transcript_yaml(), encoding="utf-8")
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    assert main(["check", str(source)]) == 0

    captured = capsys.readouterr()
    assert "[PERINGATAN]" in captured.err
    assert "sentence_length" in captured.err
    assert "[INFO] transkrip:" in captured.out
    assert transcript_path(source).name == "transcripts.md"


def test_cli_check_reports_copy_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Solusi terbaik untuk tim")
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    assert main(["check", str(source)]) == 1

    captured = capsys.readouterr()
    assert "[ERROR]" in captured.err
    assert "banned_phrases" in captured.err


def test_cli_check_reports_transcript_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path / "deck.yaml", "Judul Bersih")
    (tmp_path / "transcripts.md").write_text(
        "## s99. Asing\n\n### Indonesia\n\nHalo.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    assert main(["check", str(source)]) == 1

    captured = capsys.readouterr()
    assert "DECK-INPUT" in captured.err
    assert "transcripts.md:1" in captured.err


def test_diagnostic_has_stable_format() -> None:
    diagnostic = Diagnostic(
        rule="dash",
        severity="error",
        slide_id="s01",
        block_id="title",
        message="Teks memakai em dash.",
    )

    assert diagnostic.locator == "s01.title"
    assert diagnostic.format() == "s01.title [dash]: Teks memakai em dash."


def test_transcript_ir_keys_include_english_only_when_present() -> None:
    transcript = parse_transcript(_transcript_yaml(), ("s01",))
    without_english = parse_transcript(
        "## s01. Pembuka\n\n### Indonesia\n\nHalo.\n",
        ("s01",),
    )

    assert transcript.keys() == ("s01.transcript.id", "s01.transcript.en")
    assert without_english.source == "transcripts.md"
    assert len(without_english) == 1
    assert without_english.keys() == ("s01.transcript.id",)
