"""Tes jalur CLI build dan check engine deck."""

import json
from pathlib import Path

import pytest
from pptx import Presentation

from autooffice.cli.main import main

DECK_V2 = """\
schema: autooffice.deck/v2
meta:
  title: Deck CLI v2
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Deck CLI v2
    author: Tim AutoOffice
  - id: s02
    layout: content
    title: Ringkasan
    points:
      - Satu
      - Dua
"""

INVALID_YAML = """\
schema: autooffice.deck/v2
meta: [
"""


@pytest.fixture
def deck_v2(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(DECK_V2, encoding="utf-8")
    return source


@pytest.fixture
def invalid_deck(tmp_path: Path) -> Path:
    source = tmp_path / "invalid.yaml"
    source.write_text(INVALID_YAML, encoding="utf-8")
    return source


def test_deck_builds_pptx_and_manifest(deck_v2: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"

    assert (
        main(
            [
                "build",
                str(deck_v2),
                "--target",
                "pptx",
                "--out",
                str(out),
                "--theme",
                "hitam",
            ]
        )
        == 0
    )

    pptx = out / "deck.pptx"
    manifest_path = out / "build.json"
    assert pptx.is_file()
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["theme"] == "hitam"
    assert len(Presentation(str(pptx)).slides) == 2


def test_deck_build_ignores_removed_engine_environment(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "legacy")
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out)]) == 0
    assert (out / "deck.pptx").is_file()


def test_deck_invalid_yaml_returns_domain_error(
    invalid_deck: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["build", str(invalid_deck), "--target", "pptx", "--out", str(tmp_path / "out")])

    captured = capsys.readouterr()
    assert code == 1
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err


def test_deck_slides_without_credentials_reports_error(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTOOFFICE_GOOGLE_TOKEN", str(tmp_path / "missing-token.json"))

    code = main(["build", str(deck_v2), "--target", "slides"])

    captured = capsys.readouterr()
    assert code == 1
    assert "[ERROR]" in captured.err
    assert "Traceback" not in captured.err


def test_deck_requires_target(
    deck_v2: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["build", str(deck_v2)])

    captured = capsys.readouterr()
    assert code == 2
    assert "--target" in captured.err


def test_deck_check_validates_v2_deck(
    deck_v2: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(deck_v2)]) == 0

    assert "[OK]" in capsys.readouterr().out


def test_deck_check_reports_domain_error(
    invalid_deck: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(invalid_deck)]) == 1

    captured = capsys.readouterr()
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err
