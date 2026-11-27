"""Tes langkah gate figures-check dan pemeriksa manifest figures tanpa render."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from tools.quality import check_figures

SOURCE = b"@startuml\nA -> B\n@enduml\n"
PNG_DATA = b"\x89PNG\r\n\x1a\nbukan-png-untuk-hash"


def _write(path: Path, data: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data, encoding="utf-8")
    return path


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_project(
    root: Path,
    relative: str = "proyek",
    *,
    source: bytes = SOURCE,
    output: bytes = PNG_DATA,
) -> Path:
    """Buat proyek figures sinkron dengan manifest yang cocok."""
    project = root / relative if relative else root
    source_path = _write(project / "figures/src/alur.puml", source)
    output_path = _write(project / "figures/out/alur.png", output)
    payload = {
        source_path.relative_to(project).as_posix(): {
            "output": output_path.relative_to(project).as_posix(),
            "source_sha256": _digest(source),
            "output_sha256": _digest(output),
        }
    }
    _write(project / "figures/figures.json", json.dumps(payload, indent=2) + "\n")
    return project


def _run(root: Path) -> int:
    return check_figures.main(["--root", str(root)])


def test_synced_project_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _make_project(tmp_path)

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 0
    assert "OK proyek (1 figur)" in output
    assert "GAGAL" not in output


def test_changed_source_fails_with_relative_path(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _make_project(tmp_path)
    _write(project / "figures/src/alur.puml", b"@startuml\nA -> C\n@enduml\n")

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "GAGAL proyek (1 figur)" in output
    assert "proyek/figures/src/alur.puml: hash source berubah" in output


def test_missing_png_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _make_project(tmp_path)
    (project / "figures/out/alur.png").unlink()

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "proyek/figures/out/alur.png: output tidak ditemukan" in output


def test_source_without_manifest_fails_under_strict_policy(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Sumber tanpa manifest adalah kegagalan gate, bukan proyek yang dilewati."""
    _write(tmp_path / "proyek/figures/src/alur.puml", SOURCE)

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "GAGAL proyek (0 figur)" in output
    assert "manifest tidak ditemukan: figures/figures.json" in output
    assert "figures/src/alur.puml: source tanpa entri manifest" in output


def test_output_only_directory_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Direktori figures yang hanya berisi out/ bukan proyek yang dilewati."""
    _write(tmp_path / "proyek/figures/out/asing.png", PNG_DATA)

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "GAGAL proyek (0 figur)" in output
    assert "proyek/figures/out/asing.png: output tanpa entri manifest" in output
    assert "manifest tidak ditemukan: figures/figures.json" in output


def test_orphan_png_after_manifest_entry_removed_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _make_project(tmp_path)
    _write(project / "figures/figures.json", "{}\n")

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "proyek/figures/out/alur.png: output tanpa entri manifest" in output


def test_non_utf8_manifest_fails_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = _make_project(tmp_path)
    (project / "figures/figures.json").write_bytes(b"\xff\xfe{}")

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "GAGAL proyek (0 figur)" in output
    assert "manifest tidak dapat dibaca" in output


def test_missing_root_exits_two(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = check_figures.main(["--root", str(tmp_path / "tidak-ada")])

    assert code == 2
    assert "akar repo tidak ditemukan" in capsys.readouterr().err


def test_file_root_exits_two(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = _write(tmp_path / "berkas", "bukan direktori")

    code = check_figures.main(["--root", str(path)])

    assert code == 2
    assert "akar repo bukan direktori" in capsys.readouterr().err


def test_multiple_projects_one_failure(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _make_project(tmp_path, "baik")
    broken = _make_project(tmp_path, "rusak")
    _write(broken / "figures/src/alur.puml", b"@startuml\nX -> Y\n@enduml\n")

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 1
    assert "OK baik (1 figur)" in output
    assert "GAGAL rusak (1 figur)" in output
    assert "rusak/figures/src/alur.puml: hash source berubah" in output


def test_repository_without_figures_projects_passes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 0
    assert "belum ada proyek figures" in output
    assert "figures/figures.json" in output


def test_figures_directory_without_manifest_or_source_exits_two(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "figures").mkdir()

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 2
    assert "tidak ada manifest figures/figures.json" in output


def test_check_does_not_call_renderer(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _make_project(tmp_path)
    monkeypatch.delenv("AUTOOFFICE_JAVA", raising=False)
    monkeypatch.delenv("AUTOOFFICE_PLANTUML", raising=False)

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("renderer tidak boleh dipanggil saat check")

    monkeypatch.setattr(subprocess, "run", forbidden)

    code = _run(tmp_path)

    assert code == 0
    assert "OK proyek (1 figur)" in capsys.readouterr().out


def test_discovery_skips_ignored_directories(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _make_project(tmp_path, "proyek")
    for ignored in (".git", ".venv", "out"):
        broken = _make_project(tmp_path / ignored, "rusak")
        _write(broken / "figures/src/alur.puml", b"@startuml\nberubah\n@enduml\n")
    nested = tmp_path / "nested"
    _write(nested / ".git", "gitdir: ../.git/worktrees/nested\n")
    broken = _make_project(nested, "rusak")
    _write(broken / "figures/src/alur.puml", b"@startuml\nberubah\n@enduml\n")

    code = _run(tmp_path)

    output = capsys.readouterr().out
    assert code == 0
    assert "OK proyek (1 figur)" in output
    assert "rusak" not in output
