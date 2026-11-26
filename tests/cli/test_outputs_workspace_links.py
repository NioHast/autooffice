"""Tes identitas root workspace internal terhadap symlink dan junction."""

import os
from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.outputs import validate_deck_input, validate_deck_outputs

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


def _file_link_or_skip(link: Path, target: Path) -> None:
    """Buat symlink berkas atau lewati tes bila tidak tersedia."""
    try:
        link.symlink_to(target)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink berkas tidak tersedia: {exc}")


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


@pytest.mark.parametrize("child", ["state", "cache"])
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


def test_deck_outputs_rejects_link_in_any_cache_subpath(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    document = source.parent
    cache_root = document / ".autooffice" / "cache"
    cache_root.mkdir(parents=True)
    target, sentinel = _target_with_sentinel(document, ".git")
    link = cache_root / "anything"
    _dir_link_or_skip(link, target)
    try:
        with pytest.raises(CliError) as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert ".autooffice/cache/anything" in str(error.value)
        assert sentinel.read_text(encoding="utf-8") == _SENTINEL
    finally:
        _remove_dir_link(link)


def test_deck_outputs_rejects_link_at_depth_two(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    document = source.parent
    cache_root = document / ".autooffice" / "cache" / "a"
    cache_root.mkdir(parents=True)
    target, sentinel = _target_with_sentinel(document, ".git")
    link = cache_root / "b"
    _dir_link_or_skip(link, target)
    try:
        with pytest.raises(CliError) as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert ".autooffice/cache/a/b" in str(error.value)
        assert sentinel.read_text(encoding="utf-8") == _SENTINEL
    finally:
        _remove_dir_link(link)


def test_deck_outputs_accepts_regular_files_inside_state(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    autooffice = source.parent / ".autooffice"
    state_dir = autooffice / "state"
    cache_dir = autooffice / "cache" / "plantuml"
    state_dir.mkdir(parents=True)
    cache_dir.mkdir(parents=True)
    state_file = state_dir / "deck.json"
    state_file.write_text("{}", encoding="utf-8")
    (cache_dir / "hash.png").write_bytes(b"png")
    (autooffice / "newdir").mkdir()
    (autooffice / "newdir" / "note.txt").write_text("catatan", encoding="utf-8")

    outputs = validate_deck_outputs(source)

    assert outputs.state == state_file
    assert state_file.read_text(encoding="utf-8") == "{}"
    assert (cache_dir / "hash.png").read_bytes() == b"png"


@pytest.mark.parametrize("name", ["plantuml", "omml"])
def test_deck_outputs_rejects_file_at_required_cache_dir(
    tmp_path: Path,
    name: str,
) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    cache_dir = source.parent / ".autooffice" / "cache"
    cache_dir.mkdir(parents=True)
    blocker = cache_dir / name
    blocker.write_text("bukan direktori", encoding="utf-8")

    with pytest.raises(CliError, match=f"cache/{name}") as error:
        validate_deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"
    assert blocker.is_file()


def test_deck_outputs_accepts_required_cache_directories(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    cache_dir = source.parent / ".autooffice" / "cache"
    (cache_dir / "plantuml").mkdir(parents=True)
    (cache_dir / "omml").mkdir()

    assert (
        validate_deck_outputs(source).state == source.parent / ".autooffice" / "state" / "deck.json"
    )


def test_deck_outputs_rejects_excessively_deep_state_tree(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    current = source.parent / ".autooffice" / "cache" / "deep"
    current.mkdir(parents=True)
    for _ in range(40):
        current = current / "a"
        current.mkdir()

    with pytest.raises(CliError, match="kedalaman") as error:
        validate_deck_outputs(source)

    assert error.value.code == "CLI-STATE-PATH"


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


def test_deck_outputs_rejects_state_file_symlink_outside(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    state_dir = source.parent / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    target = tmp_path / "outside-state.json"
    target.write_text("{}", encoding="utf-8")
    link = state_dir / "deck.json"
    _file_link_or_skip(link, target)
    try:
        with pytest.raises(CliError, match="symlink") as error:
            validate_deck_outputs(source)

        assert error.value.code == "CLI-STATE-PATH"
        assert target.read_text(encoding="utf-8") == "{}"
    finally:
        link.unlink(missing_ok=True)


def test_deck_input_rejects_state_file_symlink_outside(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    state_dir = source.parent / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    target = tmp_path / "outside-state.json"
    target.write_text("{}", encoding="utf-8")
    link = state_dir / "deck.json"
    _file_link_or_skip(link, target)
    try:
        with pytest.raises(CliError, match="symlink") as error:
            validate_deck_input(source)

        assert error.value.code == "CLI-STATE-PATH"
    finally:
        link.unlink(missing_ok=True)


def test_deck_outputs_rejects_read_only_state_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    state_dir = source.parent / ".autooffice" / "state"
    state_dir.mkdir(parents=True)
    state_file = state_dir / "deck.json"
    state_file.write_text("{}", encoding="utf-8")
    real_access = os.access

    def access(path: str | Path, mode: int) -> bool:
        if Path(path) == state_file and mode & os.W_OK:
            return False
        return real_access(path, mode)

    monkeypatch.setattr("autooffice.cli.outputs.os.access", access)

    assert validate_deck_outputs(source).state == state_file
    with pytest.raises(CliError, match="berkas state tidak dapat ditimpa") as error:
        validate_deck_outputs(source, require_writable_state=True)

    assert error.value.code == "CLI-STATE-PATH"
    assert state_file.read_text(encoding="utf-8") == "{}"


def test_deck_outputs_accepts_regular_review_file(tmp_path: Path) -> None:
    source, _ = _source_with_sentinel(tmp_path, "deck.yaml")
    autooffice = source.parent / ".autooffice"
    autooffice.mkdir()
    (autooffice / "review").write_text("bukan direktori", encoding="utf-8")

    outputs = validate_deck_outputs(source)

    assert outputs.state == autooffice / "state" / "deck.json"
    assert (autooffice / "review").is_file()
