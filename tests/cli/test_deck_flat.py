"""Tes permukaan CLI untuk error kualitas struktural DECK-FLAT."""

import json
from pathlib import Path

import pytest

from autooffice.cli.main import main
from autooffice.deck.quality import NO_VISUAL_RECOMMENDATION, PROSE_RECOMMENDATION

FLAT_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Monoton
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: prose
    kicker: PROSA
    title: Satu
    body: Paragraf satu.
  - id: s02
    layout: prose
    kicker: PROSA
    title: Dua
    body: Paragraf dua.
  - id: s03
    layout: prose
    kicker: PROSA
    title: Tiga
    body: Paragraf tiga.
  - id: s04
    layout: prose
    kicker: PROSA
    title: Empat
    body: Paragraf empat.
"""


def _flat_deck(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(FLAT_DECK, encoding="utf-8")
    return source


def test_check_json_reports_code_path_and_message(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _flat_deck(tmp_path)

    code = main(["check", str(source), "--json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    issues = payload["issues"]
    assert code == 1
    assert payload["ok"] is False
    assert [issue["code"] for issue in issues] == ["DECK-FLAT"] * 3
    assert [issue["severity"] for issue in issues] == ["error"] * 3
    assert [issue["path"] for issue in issues] == [
        "slides[0,1,2,3]",
        "slides",
        "slides[0,1,2,3]",
    ]
    assert "100.0%" in issues[0]["message"]
    assert PROSE_RECOMMENDATION in issues[0]["message"]
    assert NO_VISUAL_RECOMMENDATION in issues[1]["message"]
    assert PROSE_RECOMMENDATION in issues[2]["message"]
    assert all("cards-2" not in issue["message"] for issue in issues)
    assert all("image-split-cards" not in issue["message"] for issue in issues)


def test_build_fails_before_writing_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _flat_deck(tmp_path)
    out = tmp_path / "out"

    code = main(
        [
            "build",
            str(source),
            "--target",
            "pptx",
            "--out",
            str(out),
            "--json",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    issues = payload["issues"]
    assert code == 1
    assert payload["ok"] is False
    assert issues[0]["code"] == "DECK-FLAT"
    assert not out.exists()
    assert not (out / "deck.pptx").exists()
    assert not (out / "build.json").exists()


def test_dry_run_rejects_flat_deck(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _flat_deck(tmp_path)
    out = tmp_path / "out"

    code = main(
        [
            "build",
            str(source),
            "--target",
            "pptx",
            "--out",
            str(out),
            "--dry-run",
            "--json",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["ok"] is False
    assert payload["dry_run"] is True
    assert payload["issues"][0]["code"] == "DECK-FLAT"
    assert not out.exists()


def test_slides_target_rejects_flat_deck(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _flat_deck(tmp_path)
    out = tmp_path / "out"

    code = main(
        [
            "build",
            str(source),
            "--target",
            "slides",
            "--out",
            str(out),
            "--json",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["ok"] is False
    assert payload["issues"][0]["code"] == "DECK-FLAT"
    assert not out.exists()
    assert not (tmp_path / ".autooffice").exists()
