"""Tes identitas root workspace internal terhadap symlink dan junction."""

import os
from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.outputs import validate_deck_outputs

_SENTINEL = "jangan hilang"
_OUTSIDE = "sentinel luar"


def _junction_or_skip(link: Path, target: Path) -> None:
    """Buat junction Windows atau lewati tes bila tidak tersedia."""

    if os.name != "nt":
        pytest.skip("junction hanya tersedia di Windows")
    try:
        import _winapi

        _winapi.CreateJunction(str(target.resolve()), str(link))
    except (AttributeError, ImportError, OSError) as exc:  # pragma: no cover - platform
        pytest.skip(f"junction tidak tersedia: {exc}")


def _dir_link_or_skip(link: Path, target: Path) -> None:
    """Buat junction di Windows, symlink direktori di platform lain."""

    if os.name == "nt":
        _junction_or_skip(link, target)
        return
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink
        pytest.skip(f"symlink tidak tersedia: {exc}")


def _remove_dir_link(link: Path) -> None:
    if not link.exists() and not link.is_symlink():
        return
    try:
        link.unlink()
    except OSError:  # pragma: no cover - junction Windows lama
        link.rmdir()


def _source_with_sentinel(tmp_path: Path, name: str = "document.md") -> tuple[Path, Path]:
    document = tmp_path / "document"
    document.mkdir()
    source = document / name
    source.write_text("sumber", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text(_OUTSIDE, encoding="utf-8")
    return source, outside


def _target_with_sentinel(document: Path, target_name: str) -> tuple[Path, Path]:
    if target_name == ".":
        target = document
    else:
        target = document / target_name
        target.mkdir()
    sentinel = target / "sentinel.txt"
    sentinel.write_text(_SENTINEL, encoding="utf-8")
    return target, sentinel


@pytest.mark.parametrize("target_name", [".git", "."])
def test_deck_outputs_rejects_state_root_link_to_internal_target(
    tmp_path: Path,
    target_name: str,
) -> None:
    source, outside = _source_with_sentinel(tmp_path, "deck.yaml")
    target, sentinel = _target_with_sentinel(source.parent, target_name)
    link = source.parent / ".autooffice"
    _dir_link_or_skip(link, target)
    try:
        with pytest.raises(CliError) as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert source.read_text(encoding="utf-8") == "sumber"
        assert outside.read_text(encoding="utf-8") == _OUTSIDE
        assert sentinel.read_text(encoding="utf-8") == _SENTINEL
    finally:
        _remove_dir_link(link)


@pytest.mark.parametrize("child", ["state", "cache", "review"])
def test_deck_outputs_rejects_state_child_link_to_git(tmp_path: Path, child: str) -> None:
    source, outside = _source_with_sentinel(tmp_path, "deck.yaml")
    document = source.parent
    state_root = document / ".autooffice"
    state_root.mkdir()
    target, sentinel = _target_with_sentinel(document, ".git")
    link = state_root / child
    _dir_link_or_skip(link, target)
    try:
        with pytest.raises(CliError) as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert source.read_text(encoding="utf-8") == "sumber"
        assert outside.read_text(encoding="utf-8") == _OUTSIDE
        assert sentinel.read_text(encoding="utf-8") == _SENTINEL
    finally:
        _remove_dir_link(link)


@pytest.mark.parametrize("child", [("cache", "plantuml"), ("cache", "omml")])
def test_deck_outputs_rejects_nested_cache_link_to_git(
    tmp_path: Path,
    child: tuple[str, ...],
) -> None:
    source, outside = _source_with_sentinel(tmp_path, "deck.yaml")
    document = source.parent
    cache_root = document / ".autooffice" / "cache"
    cache_root.mkdir(parents=True)
    target, sentinel = _target_with_sentinel(document, ".git")
    link = cache_root / child[1]
    _dir_link_or_skip(link, target)
    try:
        with pytest.raises(CliError) as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert source.read_text(encoding="utf-8") == "sumber"
        assert outside.read_text(encoding="utf-8") == _OUTSIDE
        assert sentinel.read_text(encoding="utf-8") == _SENTINEL
    finally:
        _remove_dir_link(link)


@pytest.mark.parametrize(
    "relative",
    [Path(".autooffice"), Path(".autooffice/state"), Path(".autooffice/cache")],
)
def test_deck_outputs_rejects_state_path_file(
    tmp_path: Path,
    relative: Path,
) -> None:
    source, outside = _source_with_sentinel(tmp_path, "deck.yaml")
    blocker = source.parent / relative
    blocker.parent.mkdir(parents=True, exist_ok=True)
    blocker.write_text("bukan direktori", encoding="utf-8")

    with pytest.raises(CliError, match="bukan direktori") as error:
        validate_deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"
    assert blocker.is_file()
    assert outside.read_text(encoding="utf-8") == _OUTSIDE


def test_deck_outputs_rejects_unwritable_state_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    state_dir = source.parent / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == state_dir:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)

    assert validate_deck_outputs(source).state == state_dir / "deck.json"
    with pytest.raises(CliError, match="state tidak dapat ditulis") as error:
        validate_deck_outputs(source, require_writable_state=True)

    assert error.value.code == "CLI-STATE-PATH"
    assert not (state_dir / "deck.json").exists()


def test_deck_outputs_rejects_unwritable_state_even_with_writable_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    out = tmp_path / "out"
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == source.parent:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)

    with pytest.raises(CliError, match="state tidak dapat ditulis") as error:
        validate_deck_outputs(source, out, require_writable_state=True)

    assert error.value.code == "CLI-STATE-PATH"
    assert not out.exists()


def test_normal_state_directories_are_accepted(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    document = source.parent
    (document / ".autooffice" / "state").mkdir(parents=True)

    assert validate_deck_outputs(source).state == document / ".autooffice" / "state" / "deck.json"
