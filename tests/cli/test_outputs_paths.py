"""Tes path output deck, validasi direktori output, dan identitas state."""

from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.outputs import (
    ensure_directory,
    validate_deck_outputs,
    validate_output_directory,
)


def _symlink_dir_or_skip(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink tidak tersedia: {exc}")


def test_deck_outputs_rejects_source_without_stem() -> None:
    with pytest.raises(CliError, match="tidak memiliki stem") as error:
        validate_deck_outputs(Path("."))

    assert error.value.code == "CLI-INPUT-NAME"
    assert error.value.exit_code == 2


def test_deck_outputs_rejects_state_symlink_outside_deck(
    tmp_path: Path,
) -> None:
    deck_root = tmp_path / "deck"
    deck_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    _symlink_dir_or_skip(deck_root / ".autooffice", outside)

    source = deck_root / "deck.yaml"
    source.write_text("schema: autooffice.deck/v1\n", encoding="utf-8")

    with pytest.raises(CliError, match="keluar dari direktori deck") as error:
        validate_deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"
    assert list(outside.iterdir()) == []


def test_deck_outputs_rejects_cache_subdir_symlink_outside_deck(
    tmp_path: Path,
) -> None:
    deck_root = tmp_path / "deck"
    deck_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    cache_root = deck_root / ".autooffice" / "cache"
    cache_root.mkdir(parents=True)
    _symlink_dir_or_skip(cache_root / "plantuml", outside)

    source = deck_root / "deck.yaml"
    source.write_text("schema: autooffice.deck/v1\n", encoding="utf-8")

    with pytest.raises(CliError, match="keluar dari direktori deck") as error:
        validate_deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"
    assert list(outside.iterdir()) == []


def test_validate_output_directory_accepts_existing_directory(tmp_path: Path) -> None:
    assert validate_output_directory(tmp_path) == tmp_path


def test_validate_output_directory_accepts_missing_path_without_creating(
    tmp_path: Path,
) -> None:
    target = tmp_path / "baru" / "out"

    assert validate_output_directory(target) == target
    assert not target.exists()
    assert not target.parent.exists()


def test_validate_output_directory_rejects_existing_file(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(CliError, match="bukan berkas") as error:
        validate_output_directory(blocker)

    assert error.value.code == "CLI-OUT-NOT-DIR"
    assert error.value.exit_code == 2


def test_validate_output_directory_rejects_dangling_symlink(tmp_path: Path) -> None:
    out = tmp_path / "out"
    target = tmp_path / "missing-target"
    try:
        out.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink direktori tidak tersedia: {exc}")

    with pytest.raises(CliError, match="symlink rusak") as error:
        validate_output_directory(out)

    assert error.value.code == "CLI-OUT-NOT-DIR"
    assert error.value.exit_code == 2
    assert not target.exists()


def test_validate_output_directory_rejects_path_blocked_by_file(
    tmp_path: Path,
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    target = blocker / "out"

    with pytest.raises(CliError, match="bukan direktori") as error:
        validate_output_directory(target)

    assert error.value.code == "CLI-OUT-NOT-DIR"
    assert error.value.exit_code == 2
    assert not target.exists()


def test_validate_output_directory_rejects_inaccessible_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("autooffice.cli.outputs.os.access", lambda *_args: False)

    with pytest.raises(CliError, match="tidak dapat dibuat atau diakses") as error:
        validate_output_directory(tmp_path / "out")

    assert error.value.code == "CLI-OUT-CREATE"
    assert error.value.exit_code == 2


def test_validate_output_directory_wraps_access_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_access(*_args: object) -> bool:
        raise OSError("akses gagal")

    monkeypatch.setattr("autooffice.cli.outputs.os.access", fail_access)

    with pytest.raises(CliError, match="tidak dapat dibuat atau diakses") as error:
        validate_output_directory(tmp_path)

    assert error.value.code == "CLI-OUT-CREATE"


def test_deck_outputs_validates_blocked_output_directory(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    source = tmp_path / "deck.yaml"
    source.write_text("schema: autooffice.deck/v2\n", encoding="utf-8")

    with pytest.raises(CliError) as error:
        validate_deck_outputs(source, blocker / "out")

    assert error.value.code == "CLI-OUT-NOT-DIR"
    assert not (blocker / "out").exists()


def test_ensure_directory_wraps_mkdir_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(CliError, match="tidak dapat dibuat") as error:
        ensure_directory(blocker / "sub")

    assert error.value.code == "CLI-OUT-CREATE"
    assert error.value.exit_code == 2


def test_ensure_directory_rejects_existing_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "file"
    target.write_text("x", encoding="utf-8")
    monkeypatch.setattr(Path, "mkdir", lambda self, *args, **kwargs: None)

    with pytest.raises(CliError, match="bukan direktori") as error:
        ensure_directory(target)

    assert error.value.code == "CLI-OUT-NOT-DIR"
