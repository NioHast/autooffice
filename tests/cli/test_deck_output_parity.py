"""Tes paritas validasi output dan state deck antara build dan ``--dry-run``."""

import os
from pathlib import Path

import pytest

from autooffice.cli.main import main

DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Paritas
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Deck Paritas
    author: Tim AutoOffice
"""


def _write_deck(root: Path, name: str = "deck.yaml") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    source = root / name
    source.write_text(DECK, encoding="utf-8")
    return source


def _dir_link_or_skip(link: Path, target: Path) -> None:
    if os.name == "nt":
        try:
            import _winapi

            _winapi.CreateJunction(str(target.resolve()), str(link))
        except (AttributeError, ImportError, OSError) as exc:  # pragma: no cover - platform
            pytest.skip(f"junction tidak tersedia: {exc}")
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


def _failing_commands(
    capsys: pytest.CaptureFixture[str],
    source: Path,
    out: Path,
) -> tuple[tuple[int, str], tuple[int, str]]:
    """Jalankan dry-run lalu build dan kembalikan (exit, stderr) keduanya."""
    dry_code = main(["build", str(source), "--target", "pptx", "--out", str(out), "--dry-run"])
    dry_stderr = capsys.readouterr().err
    build_code = main(["build", str(source), "--target", "pptx", "--out", str(out)])
    build_stderr = capsys.readouterr().err
    return (dry_code, dry_stderr), (build_code, build_stderr)


def _assert_parity(
    capsys: pytest.CaptureFixture[str],
    source: Path,
    out: Path,
    expected_code: str,
) -> None:
    (dry_code, dry_stderr), (build_code, build_stderr) = _failing_commands(capsys, source, out)

    assert dry_code == build_code == 2
    assert expected_code in dry_stderr
    assert dry_stderr == build_stderr
    assert not out.exists()


def test_dry_run_matches_build_for_trailing_dot_stem(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, "foo..yaml")

    _assert_parity(capsys, source, tmp_path / "out", "CLI-INPUT-NAME")


def test_dry_run_matches_build_for_excessively_long_stem(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, f"laporan-{'a' * 220}.yaml")

    _assert_parity(capsys, source, tmp_path / "out", "CLI-INPUT-NAME")


def test_dry_run_matches_build_for_state_root_link_outside_deck(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck_root = tmp_path / "deck"
    source = _write_deck(deck_root)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = deck_root / ".autooffice"
    _dir_link_or_skip(link, outside)
    try:
        _assert_parity(capsys, source, tmp_path / "out", "CLI-STATE-PATH")
        assert list(outside.iterdir()) == []
    finally:
        _remove_dir_link(link)


def test_dry_run_matches_build_for_slides_trailing_dot_stem(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, "foo..yaml")
    out = tmp_path / "out"

    dry_code = main(["build", str(source), "--target", "slides", "--out", str(out), "--dry-run"])
    dry_stderr = capsys.readouterr().err
    build_code = main(["build", str(source), "--target", "slides", "--out", str(out)])
    build_stderr = capsys.readouterr().err

    assert dry_code == build_code == 2
    assert "CLI-INPUT-NAME" in dry_stderr
    assert dry_stderr == build_stderr
    assert not out.exists()


def test_check_matches_build_for_trailing_dot_stem(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, "foo..yaml")
    out = tmp_path / "out"

    check_code = main(["check", str(source)])
    check_stderr = capsys.readouterr().err
    build_code = main(["build", str(source), "--target", "pptx", "--out", str(out)])
    build_stderr = capsys.readouterr().err

    assert check_code == build_code == 2
    assert "CLI-INPUT-NAME" in check_stderr
    assert check_stderr == build_stderr
    assert not out.exists()


def test_check_matches_build_for_state_root_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path)
    (tmp_path / ".autooffice").write_text("bukan direktori", encoding="utf-8")
    out = tmp_path / "out"

    check_code = main(["check", str(source)])
    check_stderr = capsys.readouterr().err
    build_code = main(["build", str(source), "--target", "pptx", "--out", str(out)])
    build_stderr = capsys.readouterr().err

    assert check_code == build_code == 2
    assert "CLI-STATE-PATH" in check_stderr
    assert check_stderr == build_stderr
    assert not out.exists()


@pytest.mark.parametrize("name", ["plantuml", "omml"])
def test_dry_run_matches_build_for_cache_path_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
) -> None:
    source = _write_deck(tmp_path)
    cache_dir = tmp_path / ".autooffice" / "cache"
    cache_dir.mkdir(parents=True)
    blocker = cache_dir / name
    blocker.write_text("bukan direktori", encoding="utf-8")

    _assert_parity(capsys, source, tmp_path / "out", "CLI-STATE-PATH")

    assert blocker.is_file()


def test_dry_run_matches_build_when_out_is_dangling_symlink(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path)
    out = tmp_path / "out"
    target = tmp_path / "missing-target"
    try:
        out.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink direktori tidak tersedia: {exc}")

    (dry_code, dry_stderr), (build_code, build_stderr) = _failing_commands(capsys, source, out)

    assert dry_code == build_code == 2
    assert "CLI-OUT-NOT-DIR" in dry_stderr
    assert dry_stderr == build_stderr
    assert not target.exists()


def test_dry_run_matches_build_when_out_points_to_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path)
    out = tmp_path / "out"
    out.write_text("bukan direktori", encoding="utf-8")

    (dry_code, dry_stderr), (build_code, build_stderr) = _failing_commands(capsys, source, out)

    assert dry_code == build_code == 2
    assert "CLI-OUT-NOT-DIR" in dry_stderr
    assert dry_stderr == build_stderr
    assert out.is_file()
