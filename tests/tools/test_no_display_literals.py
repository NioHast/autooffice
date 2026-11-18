"""Tes checker literal teks tampilan hardcode pada engine docx_next."""

import json
from pathlib import Path

import pytest

from tools.quality import check_no_display_literals

TARGET = "src/autooffice/docx_next"


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _check(
    root: Path, source: str, relative: str = f"{TARGET}/filter/sample.py"
) -> check_no_display_literals.Result:
    _write(root, relative, source)
    return check_no_display_literals.check(root)


def test_table_of_contents_literal_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _check(tmp_path, 'TITLE = "DAFTAR ISI"\n')

    assert [(item.line, item.literal) for item in result.violations] == [(1, "DAFTAR ISI")]
    assert check_no_display_literals.main([str(tmp_path)]) == 1
    assert f"{TARGET}/filter/sample.py:1: DAFTAR ISI" in capsys.readouterr().out


def test_table_literal_fails(tmp_path: Path) -> None:
    result = _check(tmp_path, 'LABEL = "Tabel"\n')

    assert [(item.line, item.literal) for item in result.violations] == [(1, "Tabel")]


@pytest.mark.parametrize("literal", ["DAFTAR TABEL", "BAB I", "DAFTAR PUSTAKA"])
def test_uppercase_sequence_fails(tmp_path: Path, literal: str) -> None:
    result = _check(tmp_path, f"TITLE = {literal!r}\n")

    assert [item.literal for item in result.violations] == [literal]


@pytest.mark.parametrize("literal", ["TableCaption", "FigureTable", "TOCHeading"])
def test_camel_case_style_names_pass(tmp_path: Path, literal: str) -> None:
    result = _check(tmp_path, f"STYLE = {literal!r}\n")

    assert result.violations == ()


@pytest.mark.parametrize(
    "source",
    [
        "XML = \"<w:tblCaption w:val='Tabel'/>\"\n",
        'XML = "<w:instrText>SEQ Gambar</w:instrText>"\n',
        'XML = "<w:instrText>DAFTAR ISI</w:instrText>"\n',
    ],
)
def test_xml_literals_pass(tmp_path: Path, source: str) -> None:
    result = _check(tmp_path, source)

    assert result.violations == ()


@pytest.mark.parametrize(
    "literal",
    ["TOC", r"SEQ Gambar \* ARABIC", 'TC "Tabel 1.1 Data"', "PAGE"],
)
def test_field_instructions_pass(tmp_path: Path, literal: str) -> None:
    result = _check(tmp_path, f"FIELD = {literal!r}\n")

    assert result.violations == ()


@pytest.mark.parametrize("literal", ["Tabel {index}", "DAFTAR {name}"])
def test_format_literals_pass(tmp_path: Path, literal: str) -> None:
    result = _check(tmp_path, f"FORMAT = {literal!r}\n")

    assert result.violations == ()


def test_comments_are_not_checked(tmp_path: Path) -> None:
    result = _check(tmp_path, "# DAFTAR ISI\nVALUE = 1\n")

    assert result.violations == ()


def test_docstring_is_skipped(tmp_path: Path) -> None:
    result = _check(
        tmp_path,
        'def build():\n    """Judul DAFTAR ISI."""\n    return None\n',
    )

    assert result.violations == ()


def test_docstring_with_display_marker_is_skipped(tmp_path: Path) -> None:
    result = _check(
        tmp_path,
        '"""Modul DAFTAR TABEL."""\n\nTEXT = "body"\n',
    )

    assert result.violations == ()


@pytest.mark.parametrize(
    "source",
    [
        'PATTERN = re.compile(r"^Lampiran \\d+\\b")\n',
        'PATTERN = re.match(r"DAFTAR TABEL", text)\n',
        'PATTERN = re.fullmatch("Judul Tabel", text)\n',
    ],
)
def test_regex_arguments_are_skipped(tmp_path: Path, source: str) -> None:
    result = _check(tmp_path, source)

    assert result.violations == ()


def test_display_literal_outside_regex_still_fails(tmp_path: Path) -> None:
    result = _check(tmp_path, 'TEXT = "DAFTAR TABEL"\n')

    assert [item.literal for item in result.violations] == ["DAFTAR TABEL"]


def test_allowlist_exempts_matching_path_and_literal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relative = f"{TARGET}/filter/sample.py"
    _write(tmp_path, relative, 'TITLE = "DAFTAR ISI"\n')
    monkeypatch.setattr(
        check_no_display_literals,
        "ALLOWLIST",
        ((relative, "DAFTAR ISI", "judul berasal dari konfigurasi"),),
    )

    result = check_no_display_literals.check(tmp_path)

    assert result.violations == ()


def test_allowlist_is_scoped_to_exact_literal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relative = f"{TARGET}/filter/sample.py"
    _write(tmp_path, relative, 'TITLE = "DAFTAR ISI"\n')
    monkeypatch.setattr(
        check_no_display_literals,
        "ALLOWLIST",
        ((relative, "DAFTAR TABEL", "hanya untuk tabel"),),
    )

    result = check_no_display_literals.check(tmp_path)

    assert [item.literal for item in result.violations] == ["DAFTAR ISI"]


def test_clean_file_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = (
        'STYLE = "TableCaption"\n'
        'XML = "<w:t>Tabel</w:t>"\n'
        'FIELD = "SEQ Gambar \\\\* ARABIC"\n'
        'TEXT = "plain body text"\n'
    )
    result = _check(tmp_path, source)
    code = check_no_display_literals.main([str(tmp_path)])

    assert result.file_count == 1
    assert result.violations == ()
    assert code == 0
    assert capsys.readouterr().out == ""


def test_only_engine_directories_are_scanned(tmp_path: Path) -> None:
    _write(tmp_path, "src/autooffice/docx/legacy.py", 'LABEL = "Tabel"\n')
    _write(tmp_path, f"{TARGET}/config/sample.py", 'LABEL = "Tabel"\n')
    _write(tmp_path, f"{TARGET}/filter/sample.py", "VALUE = 1\n")

    result = check_no_display_literals.check(tmp_path)

    assert result.file_count == 1
    assert result.violations == ()


def test_default_target_uses_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path, f"{TARGET}/filter/deep/sample.py", 'LABEL = "Tabel"\n')
    monkeypatch.chdir(tmp_path)

    result = check_no_display_literals.check()

    assert [item.file for item in result.violations] == [f"{TARGET}/filter/deep/sample.py"]


def test_engine_subdirectory_can_be_scanned_directly(tmp_path: Path) -> None:
    _write(tmp_path, f"{TARGET}/package/sample.py", 'LABEL = "Tabel"\n')

    result = check_no_display_literals.check(tmp_path / TARGET / "package")

    assert [item.literal for item in result.violations] == ["Tabel"]


def test_json_output_is_machine_readable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    relative = f"{TARGET}/filter/sample.py"
    _write(tmp_path, relative, 'TITLE = "DAFTAR ISI"\n')

    code = check_no_display_literals.main(["--json", str(tmp_path)])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["files"] == 1
    assert payload["findings"] == 1
    violation = payload["violations"][0]
    assert violation["file"] == relative
    assert violation["line"] == 1
    assert violation["literal"] == "DAFTAR ISI"
    assert violation["matched"] == "DAFTAR ISI"


def test_missing_root_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_no_display_literals.main([str(tmp_path / "missing")])

    assert code == 2
    assert "akar tidak ditemukan" in capsys.readouterr().err
