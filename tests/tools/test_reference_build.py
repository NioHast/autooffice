"""Tes pembangun reference DOCX dan pemeriksa C14N per part."""

import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = ROOT / "tools" / "reference" / "build.py"
CHECK_SCRIPT = ROOT / "tools" / "reference" / "check_ref.py"
BASE_DOCX = ROOT / "tools" / "reference" / "base.docx"


def _run(script: Path, *arguments: Path | str) -> subprocess.CompletedProcess[str]:
    """Jalankan skrip dengan interpreter tes yang sama."""

    return subprocess.run(
        [sys.executable, str(script), *(str(item) for item in arguments)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_build_twice_is_identical(tmp_path: Path) -> None:
    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"

    first_run = _run(BUILD_SCRIPT, "--out", first)
    second_run = _run(BUILD_SCRIPT, "--out", second)

    assert first_run.returncode == 0, first_run.stderr
    assert second_run.returncode == 0, second_run.stderr
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_check_ref_accepts_built_reference(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    build = _run(BUILD_SCRIPT, "--out", reference)
    assert build.returncode == 0, build.stderr

    check = _run(CHECK_SCRIPT, reference)

    assert check.returncode == 0, check.stdout + check.stderr
    assert "OK:" in check.stdout


def test_check_ref_detects_changed_spec(tmp_path: Path) -> None:
    source = BUILD_SCRIPT.read_text(encoding="utf-8")
    changed = source.replace(
        "margin_left_twips: int = 2268",
        "margin_left_twips: int = 2270",
        1,
    )
    assert changed != source
    mutated_builder = tmp_path / "build.py"
    mutated_builder.write_text(changed, encoding="utf-8", newline="\n")

    mutated = tmp_path / "mutated.docx"
    build = _run(
        mutated_builder,
        "--base",
        BASE_DOCX,
        "--out",
        mutated,
    )
    assert build.returncode == 0, build.stderr

    check = _run(CHECK_SCRIPT, mutated)

    assert check.returncode == 1, check.stdout + check.stderr
    assert "word/document.xml" in check.stdout
    assert "pgMar" in check.stdout
    assert "@w:left" in check.stdout
    assert "2268" in check.stdout
    assert "2270" in check.stdout
