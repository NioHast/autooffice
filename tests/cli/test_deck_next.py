"""Tes sakelar env dan jalur CLI engine deck v2."""

import json
from pathlib import Path

import pytest
from pptx import Presentation

from autooffice.cli.build import BuildOutcome
from autooffice.cli.main import main
from autooffice.cli.targets import InputKind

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


def test_next_engine_builds_pptx_and_manifest(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")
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


def test_next_engine_invalid_yaml_returns_domain_error(
    invalid_deck: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    code = main(["build", str(invalid_deck), "--target", "pptx", "--out", str(tmp_path / "out")])

    captured = capsys.readouterr()
    assert code == 1
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err


@pytest.mark.parametrize("engine", [None, "other"])
def test_without_next_env_uses_existing_engine(
    engine: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if engine is None:
        monkeypatch.delenv("AUTOOFFICE_DECK_ENGINE", raising=False)
    else:
        monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", engine)
    source = tmp_path / "deck.yaml"
    source.write_text("schema: autooffice.deck/v1\n", encoding="utf-8")
    calls: list[tuple[object, ...]] = []

    def fake_build(
        input: Path,
        targets: tuple[str, ...],
        out: Path | None,
        theme: str | None,
        dry_run: bool,
        keep_intermediate: bool,
        sync: str | None,
    ) -> BuildOutcome:
        calls.append((input, targets, out, theme, dry_run, keep_intermediate, sync))
        return BuildOutcome(source=input, kind=InputKind.DECK, targets=tuple(targets))

    monkeypatch.setattr("autooffice.cli.main.build_deck", fake_build)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "pptx", "--out", str(out)]) == 0

    assert len(calls) == 1
    assert calls[0][1] == ("pptx",)


def test_next_engine_slides_without_credentials_reports_error(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTOOFFICE_GOOGLE_TOKEN", str(tmp_path / "missing-token.json"))

    code = main(["build", str(deck_v2), "--target", "slides"])

    captured = capsys.readouterr()
    assert code == 1
    assert "[ERROR]" in captured.err
    assert "belum didukung" not in captured.err
    assert "Traceback" not in captured.err


def test_next_engine_requires_pptx_target(
    deck_v2: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    code = main(["build", str(deck_v2)])

    captured = capsys.readouterr()
    assert code == 2
    assert "--target pptx" in captured.err


def test_next_engine_check_validates_v2_deck(
    deck_v2: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    assert main(["check", str(deck_v2)]) == 0

    assert "[OK]" in capsys.readouterr().out


def test_next_engine_check_reports_domain_error(
    invalid_deck: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "next")

    assert main(["check", str(invalid_deck)]) == 1

    captured = capsys.readouterr()
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err
