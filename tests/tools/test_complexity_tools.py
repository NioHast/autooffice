"""Tes checker kompleksitas fungsi AutoOffice berbasis AST."""

import json
from pathlib import Path

import pytest

from tools.quality import check_complexity, gate


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _large_function_source() -> str:
    lines = ["def overloaded(alpha, beta, gamma, delta, epsilon, zeta):"]
    lines.append("    total = 0")
    indent = "    "
    for level in range(5):
        lines.append(f"{indent}if flag_{level}:")
        indent += "    "
    lines.append(f"{indent}total = 1")
    for index in range(6):
        lines.append(f"    if extra_{index}:")
        lines.append("        total += 1")
    for _ in range(32):
        lines.append("    total += 1")
    return "\n".join(lines) + "\n"


def test_simple_function_passes(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )

    result = check_complexity.check([str(path)])

    assert result.file_count == 1
    assert result.function_count == 1
    assert result.violations == ()


def test_simple_function_metrics_are_counted(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )

    functions = check_complexity.measure(path.read_text(encoding="utf-8"))

    assert len(functions) == 1
    function = functions[0]
    assert function.name == "add"
    assert function.line == 1
    assert function.statements == 1
    assert function.effective_lines == 2
    assert function.branches == 0
    assert function.depth == 0
    assert function.params == 2


def test_function_over_every_soft_limit_fails(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        _large_function_source(),
    )

    result = check_complexity.check([str(path)])
    values = {item.metric: item.value for item in result.violations}

    assert values == {
        "statements": 51,
        "branches": 11,
        "depth": 5,
        "params": 6,
    }
    assert {item.function for item in result.violations} == {"overloaded"}
    assert {item.threshold for item in result.violations} == {50, 10, 4, 5}


def test_empty_file_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _write(tmp_path, "src/autooffice/docx/empty.py", "")

    result = check_complexity.check([str(path)])
    code = check_complexity.main([str(path)])

    assert result.file_count == 1
    assert result.function_count == 0
    assert result.violations == ()
    assert code == 0
    assert capsys.readouterr().out == ""


def test_missing_path_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_complexity.main([str(tmp_path / "absent")])

    assert code == 2
    assert "path tidak ditemukan" in capsys.readouterr().err


def test_unparseable_file_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _write(tmp_path, "broken.py", "def broken(:\n")

    code = check_complexity.main([str(path)])

    assert code == 2
    assert "tidak dapat diperiksa" in capsys.readouterr().err


def test_json_output_is_machine_readable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def wide(a, b, c, d, e, f):\n    return a\n",
    )

    code = check_complexity.main(["--json", str(path)])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["files"] == 1
    assert payload["functions"] == 1
    assert payload["findings"] == 1
    assert payload["limits"]["statements"] == 50
    assert payload["violations"][0]["metric"] == "params"
    assert payload["violations"][0]["value"] == 6
    assert payload["violations"][0]["threshold"] == 5
    assert payload["violations"][0]["hard_ceiling"] is False


def test_text_output_prints_violation_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def wide(a, b, c, d, e, f):\n    return a\n",
    )

    code = check_complexity.main([str(path)])
    output = capsys.readouterr().out

    assert code == 1
    assert "FILE:LINE" in output
    assert "FUNCTION" in output
    assert "METRIC" in output
    assert path.as_posix() in output
    assert "wide" in output
    assert "params" in output


def test_default_patterns_cover_docx_and_deck_next() -> None:
    assert check_complexity.DEFAULT_PATTERNS == (
        "src/autooffice/docx/**/*.py",
        "src/autooffice/deck_next/**/*.py",
    )


def test_gate_complexity_is_one_blocking_step() -> None:
    steps = {step.name: step for step in gate.build_steps()}

    assert steps["complexity"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_complexity.py",
    )
    assert steps["complexity"].blocking is True


def test_default_targets_scan_docx_and_deck_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )
    _write(
        tmp_path,
        "src/autooffice/deck_next/render/module.py",
        "def multiply(left: int, right: int) -> int:\n    return left * right\n",
    )
    monkeypatch.chdir(tmp_path)

    result = check_complexity.check()

    assert result.file_count == 2
    assert result.function_count == 2
    assert result.violations == ()


def test_default_target_skips_absent_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )
    monkeypatch.chdir(tmp_path)

    result = check_complexity.check()

    assert result.file_count == 1
    assert result.function_count == 1
    assert result.violations == ()


def test_multiple_patterns_are_combined(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )
    _write(
        tmp_path,
        "src/autooffice/deck_next/render/module.py",
        "def multiply(left: int, right: int) -> int:\n    return left * right\n",
    )
    patterns = [
        str(tmp_path / "src" / "autooffice" / "docx" / "**" / "*.py"),
        str(tmp_path / "src" / "autooffice" / "deck_next"),
    ]

    result = check_complexity.check(patterns)

    assert result.file_count == 2
    assert result.function_count == 2


def test_duplicate_patterns_count_files_once(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "src/autooffice/docx/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )

    result = check_complexity.check([str(path), str(path.parent)])

    assert result.file_count == 1
    assert result.function_count == 1


def test_glob_pattern_selects_nested_files(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "src/autooffice/docx/deep/module.py",
        "def add(left: int, right: int) -> int:\n    return left + right\n",
    )
    pattern = str(tmp_path / "src" / "autooffice" / "docx" / "**" / "*.py")

    result = check_complexity.check([pattern])

    assert result.file_count == 1
    assert result.function_count == 1


def test_help_documents_thresholds_and_exit_codes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as error:
        check_complexity.main(["--help"])

    output = " ".join(capsys.readouterr().out.split())
    assert error.value.code == 0
    assert "statements 50" in output
    assert "branches 10" in output
    assert "Kode keluar" in output
