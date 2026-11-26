"""Tes helper tulis atomik CLI dan identitas state direktori deck."""

from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.outputs import (
    atomic_copy,
    atomic_write_bytes,
    atomic_write_text,
    deck_outputs,
    ensure_directory,
)


def _symlink_dir_or_skip(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink tidak tersedia: {exc}")


def test_deck_outputs_rejects_source_without_stem() -> None:
    with pytest.raises(CliError, match="tidak memiliki stem") as error:
        deck_outputs(Path("."))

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
        deck_outputs(source)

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
        deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"
    assert list(outside.iterdir()) == []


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


def test_atomic_write_cleans_temporary_file_on_replace_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "out.txt"

    def fail_replace(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk penuh")

    monkeypatch.setattr("autooffice.cli.outputs.os.replace", fail_replace)

    with pytest.raises(CliError, match="tidak dapat ditulis") as error:
        atomic_write_text(target, "isi")

    assert error.value.code == "CLI-OUT-WRITE"
    assert error.value.exit_code == 1
    assert not target.exists()
    assert list(tmp_path.glob(".out.txt.*.tmp")) == []


def test_atomic_copy_reports_unreadable_source(tmp_path: Path) -> None:
    destination = tmp_path / "copy.txt"

    with pytest.raises(CliError, match="tidak dapat disalin") as error:
        atomic_copy(tmp_path / "missing.txt", destination)

    assert error.value.code == "CLI-OUT-COPY"
    assert not destination.exists()


def test_atomic_write_and_copy_report_temporary_file_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "out.txt"
    source = tmp_path / "source.txt"
    source.write_text("isi", encoding="utf-8")

    def fail_temporary(*_args: object, **_kwargs: object) -> None:
        raise OSError("tidak dapat membuat file sementara")

    monkeypatch.setattr("autooffice.cli.outputs.tempfile.NamedTemporaryFile", fail_temporary)

    with pytest.raises(CliError, match="tidak dapat ditulis") as write_error:
        atomic_write_text(target, "isi")

    with pytest.raises(CliError, match="tidak dapat disalin") as copy_error:
        atomic_copy(source, target)

    assert write_error.value.code == "CLI-OUT-WRITE"
    assert copy_error.value.code == "CLI-OUT-COPY"
    assert not target.exists()


def test_atomic_write_and_copy_fsync_before_replace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    source = tmp_path / "source.txt"
    source.write_text("isi", encoding="utf-8")
    target = tmp_path / "out.txt"

    monkeypatch.setattr(
        "autooffice.cli.outputs.os.fsync",
        lambda _descriptor: events.append("fsync"),
    )

    atomic_write_text(target, "halo")
    atomic_copy(source, target)

    assert events == ["fsync", "fsync"]
    assert target.read_text(encoding="utf-8") == "isi"


def test_atomic_write_cleans_temporary_file_on_type_error(tmp_path: Path) -> None:
    target = tmp_path / "out.bin"

    with pytest.raises(CliError, match="tidak dapat ditulis") as error:
        atomic_write_bytes(target, object())  # type: ignore[arg-type]

    assert error.value.code == "CLI-OUT-WRITE"
    assert not target.exists()
    assert list(tmp_path.glob(".out.bin.*.tmp")) == []


def test_atomic_copy_cleans_temporary_file_on_serialization_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "source.txt"
    source.write_text("isi", encoding="utf-8")
    target = tmp_path / "out.txt"

    def fail_copy(*_args: object, **_kwargs: object) -> None:
        raise ValueError("serialisasi gagal")

    monkeypatch.setattr("autooffice.cli.outputs.shutil.copyfileobj", fail_copy)

    with pytest.raises(CliError, match="tidak dapat disalin") as error:
        atomic_copy(source, target)

    assert error.value.code == "CLI-OUT-COPY"
    assert not target.exists()
    assert list(tmp_path.glob(".out.txt.*.tmp")) == []
