"""Tes checker batas modul filter DOCX."""

import json
from pathlib import Path

import pytest

from tools.quality import check_filter_contract

FILTER_DIRECTORY = "src/autooffice/docx_next/filter"


def _write(root: Path, name: str, text: str) -> Path:
    path = root / FILTER_DIRECTORY / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _check(root: Path) -> check_filter_contract.Result:
    return check_filter_contract.check(root)


def test_missing_filter_directory_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _check(tmp_path)
    code = check_filter_contract.main([str(tmp_path)])

    assert result.directory_exists is False
    assert result.violations == ()
    assert code == 0
    assert "belum ada modul filter" in capsys.readouterr().out


def test_empty_filter_directory_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / FILTER_DIRECTORY).mkdir(parents=True)

    result = _check(tmp_path)
    code = check_filter_contract.main([str(tmp_path)])

    assert result.directory_exists is True
    assert result.file_count == 0
    assert result.violations == ()
    assert code == 0
    assert "Pelanggaran: 0" in capsys.readouterr().out


def test_clean_module_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "captions.py",
        "import json\n\n\ndef transform(value: dict[str, str]) -> str:\n"
        "    return json.dumps(value)\n",
    )

    result = _check(tmp_path)

    assert result.file_count == 1
    assert result.violations == ()


def test_print_is_rejected(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "captions.py", 'print("halo")\n')

    result = _check(tmp_path)
    code = check_filter_contract.main([str(tmp_path)])

    assert [item.kind for item in result.violations] == ["stdout"]
    assert result.violations[0].line == 1
    assert code == 1
    assert "captions.py:1: [stdout]" in capsys.readouterr().out


@pytest.mark.parametrize(
    "source",
    [
        "import subprocess\n",
        "import subprocess as process\n",
        "from subprocess import run\n",
    ],
)
def test_subprocess_import_is_rejected(tmp_path: Path, source: str) -> None:
    _write(tmp_path, "equations.py", source)

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["import"]
    assert check_filter_contract.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "source",
    [
        "import socket\n",
        "import requests\n",
        "import urllib.request\n",
        "from http import client\n",
    ],
)
def test_network_import_is_rejected(tmp_path: Path, source: str) -> None:
    _write(tmp_path, "terms.py", source)

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["import"]


def test_main_module_may_use_stdin_and_stdout(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "__main__.py",
        'import sys\n\npayload = sys.stdin.read()\nprint(payload)\nsys.stdout.write("{}\\n")\n',
    )

    result = _check(tmp_path)

    assert result.file_count == 1
    assert result.violations == ()


def test_other_module_may_not_use_sys_stdout(tmp_path: Path) -> None:
    _write(tmp_path, "toc.py", 'import sys\n\nsys.stdout.write("x")\n')

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["stdout"]


def test_stdout_alias_is_rejected(tmp_path: Path) -> None:
    _write(tmp_path, "lists.py", 'from sys import stdout\n\nstdout.write("x")\n')

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["stdout"]


@pytest.mark.parametrize(
    "source",
    [
        "import autooffice.docx\n",
        "from autooffice.docx.render import render\n",
        "from autooffice import docx\n",
    ],
)
def test_legacy_package_import_is_rejected(tmp_path: Path, source: str) -> None:
    _write(tmp_path, "frontmatter.py", source)

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["legacy-import"]
    assert check_filter_contract.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    ("name", "source"),
    [
        ("writer.py", 'with open("out.txt", "w") as handle:\n    handle.write("x")\n'),
        ("appender.py", 'open("out.txt", "a").close()\n'),
        ("path_writer.py", 'from pathlib import Path\n\nPath("out.txt").write_text("x")\n'),
        ("path_bytes.py", 'from pathlib import Path\n\nPath("out.bin").write_bytes(b"x")\n'),
        ("replacer.py", 'import os\n\nos.replace("a.txt", "b.txt")\n'),
        ("shutil_import.py", "import shutil\n"),
    ],
)
def test_file_write_is_rejected(tmp_path: Path, name: str, source: str) -> None:
    _write(tmp_path, name, source)

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["file-write"]


def test_main_module_still_rejects_file_writes(tmp_path: Path) -> None:
    _write(tmp_path, "__main__.py", 'open("out.txt", "w").close()\n')

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["file-write"]


def test_syntax_error_is_rejected(tmp_path: Path) -> None:
    _write(tmp_path, "broken.py", "def broken(:\n")

    result = _check(tmp_path)

    assert [item.kind for item in result.violations] == ["unreadable"]


def test_json_output_lists_violations(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "lists.py", "import socket\n")

    code = check_filter_contract.main([str(tmp_path), "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert code == 1
    assert payload["exists"] is True
    assert payload["file_count"] == 1
    assert payload["violations"][0]["file"] == f"{FILTER_DIRECTORY}/lists.py"
    assert payload["violations"][0]["kind"] == "import"


def test_json_missing_filter_directory_reports_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = check_filter_contract.main([str(tmp_path), "--json"])

    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["exists"] is False
    assert payload["message"] == "belum ada modul filter"
    assert payload["violations"] == []


def test_missing_root_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_filter_contract.main([str(tmp_path / "absent")])

    assert code == 2
    assert "akar repo tidak ditemukan" in capsys.readouterr().err
