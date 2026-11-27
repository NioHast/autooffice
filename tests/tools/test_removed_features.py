"""Tes pemeriksa fitur PDF, COM, Mermaid, dan aset font yang sudah dihapus AutoOffice."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.quality import check_removed_features, gate

CLEAN_PYPROJECT = """\
[project]
name = "sample"
dependencies = ["lxml==6.1.3"]

[project.optional-dependencies]
dev = ["pytest==9.2.0"]
google = ["google-auth-oauthlib==1.5.0"]
"""

LISTED_RULE_IDS: tuple[str, ...] = (
    "import",
    "path",
    "mermaid-source",
    "font-dir",
    "dependency",
    "extra",
    "contract",
)


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _violations(root: Path) -> tuple[check_removed_features.Violation, ...]:
    return check_removed_features.check(root).violations


def _make_forbidden_path(root: Path, relative: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if Path(relative).suffix:
        path.write_text("", encoding="utf-8")
    else:
        path.mkdir()
        (path / "sisa.py").write_text("", encoding="utf-8")


def test_clean_tree_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "pyproject.toml", CLEAN_PYPROJECT)
    _write(tmp_path, "src/autooffice/__init__.py", "")
    _write(
        tmp_path,
        "tests/test_guard.py",
        "import importlib.util\n\n"
        'assert importlib.util.find_spec("autooffice.pdf") is None\n'
        'assert "import win32com.client" not in "teks negatif"\n'
        'assert "windows" not in "extra terlarang"\n',
    )

    result = check_removed_features.check(tmp_path)
    code = check_removed_features.main([str(tmp_path)])

    assert result.file_count == 2
    assert result.violations == ()
    assert code == 0
    assert "Pelanggaran aktif: 0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("source", "module"),
    [
        ("import win32com.client\n", "win32com"),
        ("from win32com.client import Dispatch\n", "win32com"),
        ("import pythoncom\n", "pythoncom"),
        ("from pythoncom import CoInitialize\n", "pythoncom"),
        ("import pywin32\n", "pywin32"),
    ],
)
def test_com_import_fails(tmp_path: Path, source: str, module: str) -> None:
    _write(tmp_path, "src/autooffice/com_bridge.py", source)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-import"]
    assert module in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "source",
    [
        "import autooffice.pdf\n",
        "import autooffice.pdf.word\n",
        "from autooffice.pdf import word\n",
        "from autooffice import pdf\n",
    ],
)
def test_pdf_import_fails(tmp_path: Path, source: str) -> None:
    _write(tmp_path, "src/autooffice/render.py", source)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-import"]
    assert "autooffice.pdf" in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_relative_pdf_import_fails(tmp_path: Path) -> None:
    _write(tmp_path, "src/autooffice/__init__.py", "from . import pdf\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-import"]
    assert "autooffice.pdf" in findings[0].message


@pytest.mark.parametrize("module", check_removed_features.REMOVED_MODULES)
def test_removed_module_import_fails(tmp_path: Path, module: str) -> None:
    _write(tmp_path, "src/autooffice/consumer.py", f"import {module}\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-import"]
    assert module in findings[0].message
    assert "sudah dihapus" in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize("module", check_removed_features.REMOVED_MODULES)
def test_removed_module_from_import_fails(tmp_path: Path, module: str) -> None:
    parent, _, leaf = module.rpartition(".")
    _write(tmp_path, "tests/test_consumer.py", f"from {parent} import {leaf}\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-import"]
    assert module in findings[0].message


@pytest.mark.parametrize("module", check_removed_features.REMOVED_MODULES)
@pytest.mark.parametrize("form", ["dotted", "path"])
def test_removed_module_in_pyproject_fails(tmp_path: Path, module: str, form: str) -> None:
    reference = module if form == "dotted" else module.replace(".", "/")
    _write(
        tmp_path,
        "pyproject.toml",
        f'[tool.setuptools.packages.find]\nexclude = ["{reference}"]\n',
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-package"]
    assert module in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_import_linter_removed_module_is_detected(tmp_path: Path) -> None:
    module = "autooffice.google.slides"
    _write(
        tmp_path,
        "pyproject.toml",
        '[tool.importlinter]\nroot_packages = ["autooffice"]\n'
        "\n"
        "[[tool.importlinter.contracts]]\n"
        'name = "slide tanpa modul lama"\n'
        'type = "forbidden"\n'
        'source_modules = ["autooffice.deck"]\n'
        f'forbidden_modules = ["{module}"]\n',
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-contract"]
    assert module in findings[0].message


@pytest.mark.parametrize("relative", check_removed_features.FORBIDDEN_PATHS)
def test_forbidden_path_is_detected(tmp_path: Path, relative: str) -> None:
    _make_forbidden_path(tmp_path, relative)

    findings = _violations(tmp_path)

    assert [item.file for item in findings if item.rule == "forbidden-path"] == [relative]


def test_forbidden_path_fails_the_cli(tmp_path: Path) -> None:
    _make_forbidden_path(tmp_path, check_removed_features.FORBIDDEN_PATHS[0])

    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    ("cache_directory", "artifact"),
    [
        ("__pycache__", "x.cpython-315.pyc"),
        (".pytest_cache", "CACHEDIR.TAG"),
    ],
)
def test_forbidden_directory_with_only_cache_passes(
    tmp_path: Path,
    cache_directory: str,
    artifact: str,
) -> None:
    path = tmp_path / "src/autooffice/deck_next" / cache_directory
    path.mkdir(parents=True)
    (path / artifact).write_bytes(b"cache")

    assert _violations(tmp_path) == ()
    assert check_removed_features.main([str(tmp_path)]) == 0


def test_forbidden_directory_with_source_file_fails(tmp_path: Path) -> None:
    path = tmp_path / "src/autooffice/deck_next"
    path.mkdir(parents=True)
    (path / "x.py").write_text("", encoding="utf-8")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-path"]
    assert findings[0].file == "src/autooffice/deck_next"


def test_forbidden_directory_without_source_or_config_passes(tmp_path: Path) -> None:
    path = tmp_path / "src/autooffice/deck_next"
    path.mkdir(parents=True)
    (path / "notes.bin").write_bytes(b"biner")

    assert _violations(tmp_path) == ()


def test_forbidden_path_tracked_by_git_fails_with_cache_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "src/autooffice/deck_next" / "__pycache__"
    path.mkdir(parents=True)
    (path / "x.cpython-315.pyc").write_bytes(b"cache")
    monkeypatch.setattr(
        check_removed_features,
        "_read_tracked_index",
        lambda root: check_removed_features.TrackedIndex(
            files=frozenset({"src/autooffice/deck_next/__pycache__/x.cpython-315.pyc"})
        ),
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-path"]
    assert findings[0].file == "src/autooffice/deck_next"


def test_forbidden_path_absent_everywhere_passes(tmp_path: Path) -> None:
    assert _violations(tmp_path) == ()
    assert check_removed_features.main([str(tmp_path)]) == 0


def test_missing_git_index_is_reported_as_note(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = check_removed_features.check(tmp_path)
    code = check_removed_features.main([str(tmp_path)])
    output = capsys.readouterr().out

    assert result.violations == ()
    assert len(result.notes) == 1
    assert "dilewati" in result.notes[0]
    assert code == 0
    assert "Catatan:" in output
    assert "dilewati" in output


def test_missing_git_index_is_reported_in_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = check_removed_features.main(["--format", "json", str(tmp_path)])
    payload = json.loads(capsys.readouterr().out)

    assert code == 0
    assert payload["notes"]
    assert "dilewati" in payload["notes"][0]


def test_git_missing_with_git_directory_is_violation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(check_removed_features.shutil, "which", lambda name: None)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "git tidak ditemukan" in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_git_timeout_is_violation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".git").mkdir()
    recorded: dict[str, object] = {}
    monkeypatch.setattr(check_removed_features.shutil, "which", lambda name: "git")

    def timeout(*args: object, **kwargs: object) -> None:
        recorded.update(kwargs)
        raise subprocess.TimeoutExpired(["git"], 1.0)

    monkeypatch.setattr(check_removed_features.subprocess, "run", timeout)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "batas waktu" in findings[0].message
    assert recorded["timeout"] == check_removed_features.GIT_TIMEOUT_SECONDS


def test_git_failure_reports_stderr_cause(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".git").mkdir()

    def failed(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            ["git"],
            128,
            stdout=b"",
            stderr=b"fatal: detected dubious ownership",
        )

    monkeypatch.setattr(check_removed_features.subprocess, "run", failed)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "dubious ownership" in findings[0].message


def test_tracked_deleted_forbidden_file_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "src/autooffice/deck_next.py"
    path.parent.mkdir(parents=True)
    path.write_text("", encoding="utf-8")
    relative = path.relative_to(tmp_path).as_posix()
    subprocess.run(["git", "add", "-f", relative], cwd=tmp_path, check=True)
    path.unlink()
    assert not path.exists()

    findings = _violations(tmp_path)

    matches = [
        item
        for item in findings
        if item.rule == "forbidden-path" and item.file == "src/autooffice/deck_next.py"
    ]
    assert len(matches) == 1
    assert "masih dilacak git" in matches[0].message


def test_tracked_deleted_directory_file_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "src/autooffice/google/charts/__init__.py"
    path.parent.mkdir(parents=True)
    path.write_text("", encoding="utf-8")
    relative = path.relative_to(tmp_path).as_posix()
    subprocess.run(["git", "add", "-f", relative], cwd=tmp_path, check=True)
    path.unlink()
    path.parent.rmdir()

    findings = _violations(tmp_path)

    matches = [
        item
        for item in findings
        if item.rule == "forbidden-path" and item.file == "src/autooffice/google/charts"
    ]
    assert len(matches) == 1
    assert "masih dilacak git" in matches[0].message


def test_tracked_cache_path_is_read_from_git_index(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    cache = tmp_path / "src/autooffice/deck_next/__pycache__"
    cache.mkdir(parents=True)
    artifact = cache / "x.cpython-315.pyc"
    artifact.write_bytes(b"cache")
    subprocess.run(
        ["git", "add", "-f", artifact.relative_to(tmp_path).as_posix()],
        cwd=tmp_path,
        check=True,
    )

    findings = _violations(tmp_path)

    assert "src/autooffice/deck_next/__pycache__/x.cpython-315.pyc" in (
        check_removed_features._tracked_files(tmp_path)
    )
    assert [item.rule for item in findings] == ["forbidden-path"]
    assert findings[0].file == "src/autooffice/deck_next"
    assert "masih dilacak git" in findings[0].message


def test_forbidden_font_directory_is_reported_once(tmp_path: Path) -> None:
    relative = next(
        path
        for path in check_removed_features.FORBIDDEN_PATHS
        if path.startswith(f"{check_removed_features.FONT_ASSETS_DIRECTORY}/")
    )
    _make_forbidden_path(tmp_path, relative)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-path"]
    assert findings[0].file == relative
    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "suffix",
    [
        check_removed_features.MERMAID_SOURCE_SUFFIX,
        check_removed_features.MERMAID_SOURCE_SUFFIX.upper(),
    ],
    ids=["lower", "upper"],
)
def test_mermaid_source_file_fails(tmp_path: Path, suffix: str) -> None:
    name = f"diagram{suffix}"
    _write(tmp_path, f"diagrams/{name}", "flowchart LR\n  A --> B\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["mermaid-source"]
    assert findings[0].file == f"diagrams/{name}"
    assert "mmdc" in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize("directory", [".git", ".venv", "dist"])
def test_mermaid_source_in_skipped_directory_passes(tmp_path: Path, directory: str) -> None:
    if directory == ".git":
        if shutil.which("git") is None:
            pytest.skip("git tidak tersedia")
        subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    name = f"diagram{check_removed_features.MERMAID_SOURCE_SUFFIX}"
    _write(tmp_path, f"{directory}/history/{name}", "flowchart LR\n")

    assert _violations(tmp_path) == ()


def test_mermaid_suffix_mentioned_as_text_passes(tmp_path: Path) -> None:
    suffix = check_removed_features.MERMAID_SOURCE_SUFFIX
    _write(tmp_path, "docs/dev/notes.md", f"Simpan sumber diagram sebagai `diagram{suffix}`.\n")
    _write(tmp_path, "archive/history/lessons.md", f"Berkas `{suffix}` sudah dihapus.\n")
    _write(tmp_path, "src/autooffice/notes.py", f'SOURCE_SUFFIX = "{suffix}"\n')

    assert _violations(tmp_path) == ()


def test_mermaid_source_is_reported_in_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    name = f"diagram{check_removed_features.MERMAID_SOURCE_SUFFIX}"
    _write(tmp_path, name, "flowchart LR\n")

    code = check_removed_features.main(["--format", "json", str(tmp_path)])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["total"] == 1
    assert payload["violations"][0]["rule"] == "mermaid-source"


def test_unexpected_font_directory_fails(tmp_path: Path) -> None:
    relative = f"{check_removed_features.FONT_ASSETS_DIRECTORY}/open-sans"
    _write(tmp_path, f"{relative}/OpenSans-Regular.ttf", "")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-font"]
    assert findings[0].file == relative
    assert min(check_removed_features.ALLOWED_FONT_DIRECTORIES) in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_allowed_font_directory_passes(tmp_path: Path) -> None:
    allowed = min(check_removed_features.ALLOWED_FONT_DIRECTORIES)
    relative = (
        f"{check_removed_features.FONT_ASSETS_DIRECTORY}/{allowed}/LiberationSans-Regular.ttf"
    )
    _write(tmp_path, relative, "")

    assert _violations(tmp_path) == ()
    assert check_removed_features.main([str(tmp_path)]) == 0


def test_repository_font_directories_match_allowlist() -> None:
    fonts = check_removed_features.REPO_ROOT / check_removed_features.FONT_ASSETS_DIRECTORY

    names = {child.name for child in fonts.iterdir() if child.is_dir()}

    assert names == set(check_removed_features.ALLOWED_FONT_DIRECTORIES)


def test_forbidden_extra_and_dependency_are_detected(tmp_path: Path) -> None:
    extra = check_removed_features.FORBIDDEN_EXTRAS[0]
    dependency = check_removed_features.FORBIDDEN_DEPENDENCIES[0]
    _write(
        tmp_path,
        "pyproject.toml",
        "[project]\n"
        'name = "sample"\n'
        "\n"
        "[project.optional-dependencies]\n"
        f'{extra} = ["{dependency}==306"]\n',
    )

    rules = {item.rule for item in _violations(tmp_path)}

    assert {"forbidden-extra", "forbidden-dependency"} <= rules
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_forbidden_dependency_is_detected(tmp_path: Path) -> None:
    dependency = check_removed_features.FORBIDDEN_DEPENDENCIES[-1]
    _write(
        tmp_path,
        "pyproject.toml",
        f'[project]\nname = "sample"\ndependencies = ["{dependency}>=6"]\n',
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-dependency"]
    assert dependency in findings[0].message


def test_import_linter_contract_is_detected(tmp_path: Path) -> None:
    contract_module = check_removed_features.FORBIDDEN_CONTRACT_MODULE
    _write(
        tmp_path,
        "pyproject.toml",
        '[tool.importlinter]\nroot_packages = ["autooffice"]\n'
        "\n"
        "[[tool.importlinter.contracts]]\n"
        'name = "docx tanpa pdf"\n'
        'type = "forbidden"\n'
        'source_modules = ["autooffice.docx"]\n'
        f'forbidden_modules = ["{contract_module}"]\n',
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["forbidden-contract"]
    assert contract_module in findings[0].message


def test_json_format_reports_violations(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(tmp_path, "src/autooffice/com_bridge.py", "import win32com.client\n")

    code = check_removed_features.main(["--format", "json", str(tmp_path)])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["passed"] is False
    assert payload["total"] == 1
    assert payload["violations"][0]["rule"] == "forbidden-import"


def test_list_reports_declared_rules_and_targets(capsys: pytest.CaptureFixture[str]) -> None:
    code = check_removed_features.main(["--list"])

    output = capsys.readouterr().out
    assert code == 0
    declared_targets = (
        *check_removed_features.FORBIDDEN_IMPORT_ROOTS,
        *check_removed_features.FORBIDDEN_PATHS,
        check_removed_features.MERMAID_SOURCE_SUFFIX,
        check_removed_features.FONT_ASSETS_DIRECTORY,
        *sorted(check_removed_features.ALLOWED_FONT_DIRECTORIES),
        *check_removed_features.FORBIDDEN_DEPENDENCIES,
        *check_removed_features.FORBIDDEN_EXTRAS,
        check_removed_features.FORBIDDEN_CONTRACT_MODULE,
    )
    for target in declared_targets:
        assert target in output
    for rule in LISTED_RULE_IDS:
        assert rule in output


def test_missing_root_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_removed_features.main([str(tmp_path / "tidak-ada")])

    assert code == 2
    assert "akar repo tidak ditemukan" in capsys.readouterr().err


def test_invalid_pyproject_returns_two(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(tmp_path, "pyproject.toml", '[project\nname = "sample"\n')

    code = check_removed_features.main([str(tmp_path)])

    assert code == 2
    assert "check_removed_features" in capsys.readouterr().err


def test_repository_is_clean() -> None:
    result = check_removed_features.check()

    assert result.file_count > 0
    assert result.violations == ()


def test_removed_term_in_markdown_is_detected(tmp_path: Path) -> None:
    _write(tmp_path, "docs/note.md", "Gunakan `--terms` untuk memilih glosarium.\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert "--terms" in findings[0].message
    assert findings[0].file == "docs/note.md"
    assert findings[0].line == 1
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_removed_term_in_agents_markdown_is_detected(tmp_path: Path) -> None:
    _write(tmp_path, "AGENTS.md", "Jangan hidupkan lagi `docx_next`.\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert "docx_next" in findings[0].message
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_removed_term_in_readme_is_detected(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "Gunakan `--keep-intermediate` untuk workspace.\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert findings[0].file == "README.md"
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_removed_term_in_decision_index_is_detected(tmp_path: Path) -> None:
    _write(tmp_path, "docs/decisions/README.md", "Engine `docx_next` sudah diganti.\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert findings[0].file == "docs/decisions/README.md"
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_removed_term_in_historical_documentation_passes(tmp_path: Path) -> None:
    _write(tmp_path, "docs/decisions/0001-lama.md", "Flag `--terms` sudah dihapus.\n")
    _write(tmp_path, "docs/dev/archive/notes.md", "Package `docx_next` sudah dihapus.\n")

    assert _violations(tmp_path) == ()


def test_negative_statement_in_markdown_passes(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/user/note.md",
        "Tidak ada manifest `.laporan/manifest.json` pada build baru.\n",
    )

    assert _violations(tmp_path) == ()


def test_postfix_negation_in_markdown_passes(tmp_path: Path) -> None:
    _write(tmp_path, "docs/user/note.md", "Flag `--terms` tidak lagi didukung.\n")

    assert _violations(tmp_path) == ()


def test_negation_does_not_leak_from_previous_line(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/user/note.md",
        "Build ini tanpa manifest.\nGunakan `--terms` untuk glosarium.\n",
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert findings[0].line == 2
    assert check_removed_features.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "text",
    [
        "Gunakan `--terms` untuk memilih glosarium.\n",
        "Gunakan `--keep-intermediate` untuk menyimpan workspace.\n",
        "Konfigurasi `format.yaml` masih dibaca.\n",
        "Konfigurasi `structure.yaml` masih dibaca.\n",
        "Engine `docx_next` masih dipakai.\n",
        "Alat `adeu` masih dipakai.\n",
        "Manifest `.laporan/manifest.json` masih ditulis.\n",
    ],
    ids=[
        "terms",
        "keep-intermediate",
        "format-yaml",
        "structure-yaml",
        "docx-next",
        "adeu",
        "manifest",
    ],
)
def test_each_removed_term_in_markdown_is_detected(tmp_path: Path, text: str) -> None:
    _write(tmp_path, "docs/note.md", text)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-term"]
    assert check_removed_features.main([str(tmp_path)]) == 1


def test_gate_wires_removed_features_before_tests() -> None:
    steps = gate.build_steps()
    names = [step.name for step in steps]
    step = steps[names.index("removed-features")]

    assert names.index("doc-refs") + 1 == names.index("removed-features")
    assert names.index("removed-features") < names.index("tests")
    assert step.blocking is True
    assert step.command == ("uv", "run", "python", "tools/quality/check_removed_features.py")


def test_opt_in_com_measurement_import_is_allowed(tmp_path: Path) -> None:
    _write(
        tmp_path,
        check_removed_features.COM_MEASUREMENT_FILE,
        "import win32com.client\n",
    )

    assert _violations(tmp_path) == ()
