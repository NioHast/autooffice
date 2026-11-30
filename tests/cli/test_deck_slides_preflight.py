"""Tes urutan preflight Slides: output/state, deck+aset, lalu kredensial Google."""

import os
from pathlib import Path

import pytest

from autooffice.cli.main import main

VALID_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Preflight
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Deck Preflight
    author: Tim AutoOffice
"""

MISSING_ASSET_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Aset
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: image-full
    kicker: KONTEKS
    title: Foto
    image1:
      source: assets/hilang.png
      alt: Foto hilang
"""

INVALID_YAML = """\
schema: autooffice.deck/v2
meta: [
"""


def _write_deck(tmp_path: Path, text: str) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(text, encoding="utf-8")
    return source


def _fail_if_credentials_loaded() -> object:
    raise AssertionError("kredensial Google tidak boleh dimuat untuk deck tidak valid")


def test_slides_invalid_deck_fails_before_credentials_and_token(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, INVALID_YAML)
    token = tmp_path / "token.json"
    calls: list[str] = []

    def fake_load_credentials(*_args: object, **_kwargs: object) -> object:
        calls.append("load")
        token.write_text('{"token": "palsu"}', encoding="utf-8")
        return object()

    monkeypatch.setattr(
        "autooffice.deck.slides.google_clients.load_credentials",
        fake_load_credentials,
    )
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "slides", "--out", str(out)]) == 1

    error = capsys.readouterr().err
    assert "DECK-" in error
    assert "kredensial" not in error
    assert calls == []
    assert not token.exists()
    assert not out.exists()


def test_slides_missing_asset_fails_before_google_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, MISSING_ASSET_DECK)
    monkeypatch.setattr("autooffice.cli.deck_build._google_clients", _fail_if_credentials_loaded)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "slides", "--out", str(out)]) == 1

    error = capsys.readouterr().err
    assert error.startswith("[ERROR] DECK-INPUT: ")
    assert "assets/hilang.png" in error
    assert not out.exists()


def test_slides_unwritable_state_fails_before_google_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, VALID_DECK)
    state_dir = tmp_path / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == state_dir:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)
    monkeypatch.setattr("autooffice.cli.deck_build._google_clients", _fail_if_credentials_loaded)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "slides", "--out", str(out)]) == 2

    error = capsys.readouterr().err
    assert "CLI-STATE-PATH" in error
    assert "state tidak dapat ditulis" in error
    assert not out.exists()


def test_slides_dry_run_rejects_unwritable_state_without_google(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, VALID_DECK)
    state_dir = tmp_path / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == state_dir:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "slides", "--out", str(out), "--dry-run"]) == 2

    assert "CLI-STATE-PATH" in capsys.readouterr().err
    assert not out.exists()


def _file_link_or_skip(link: Path, target: Path) -> None:
    """Buat symlink berkas atau lewati tes bila tidak tersedia."""
    try:
        link.symlink_to(target)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink berkas tidak tersedia: {exc}")


def _read_only_state_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    state_dir = tmp_path / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    state_file = state_dir / "deck.json"
    state_file.write_text("{}", encoding="utf-8")
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == state_file and mode & os.W_OK:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)
    return state_file


@pytest.mark.parametrize("dry_run", [False, True], ids=["build", "dry-run"])
def test_slides_read_only_state_file_fails_before_google_clients(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    dry_run: bool,
) -> None:
    source = _write_deck(tmp_path, VALID_DECK)
    state_file = _read_only_state_file(tmp_path, monkeypatch)
    monkeypatch.setattr("autooffice.cli.deck_build._google_clients", _fail_if_credentials_loaded)
    out = tmp_path / "out"
    argv = ["build", str(source), "--target", "slides", "--out", str(out)]
    if dry_run:
        argv.append("--dry-run")

    assert main(argv) == 2

    error = capsys.readouterr().err
    assert "CLI-STATE-PATH" in error
    assert "berkas state tidak dapat ditimpa" in error
    assert state_file.read_text(encoding="utf-8") == "{}"
    assert not out.exists()


@pytest.mark.parametrize("mode", ["check", "build", "dry-run"])
def test_state_file_symlink_rejected_in_all_commands(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    source = _write_deck(tmp_path, VALID_DECK)
    state_dir = tmp_path / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    target = tmp_path / "outside-state.json"
    target.write_text("{}", encoding="utf-8")
    link = state_dir / "deck.json"
    _file_link_or_skip(link, target)
    monkeypatch.setattr("autooffice.cli.deck_build._google_clients", _fail_if_credentials_loaded)
    out = tmp_path / "out"
    try:
        if mode == "check":
            code = main(["check", str(source)])
        else:
            argv = ["build", str(source), "--target", "slides", "--out", str(out)]
            if mode == "dry-run":
                argv.append("--dry-run")
            code = main(argv)

        assert code == 2
        error = capsys.readouterr().err
        assert "CLI-STATE-PATH" in error
        assert "symlink" in error
        assert target.read_text(encoding="utf-8") == "{}"
        assert not out.exists()
    finally:
        link.unlink(missing_ok=True)


def test_combined_targets_preflight_state_before_writing_pptx(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, VALID_DECK)
    _read_only_state_file(tmp_path, monkeypatch)
    monkeypatch.setattr("autooffice.cli.deck_build._google_clients", _fail_if_credentials_loaded)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "pptx,slides", "--out", str(out)]) == 2

    error = capsys.readouterr().err
    assert "CLI-STATE-PATH" in error
    assert "berkas state tidak dapat ditimpa" in error
    assert not (out / "deck.pptx").exists()
    assert not out.exists()
