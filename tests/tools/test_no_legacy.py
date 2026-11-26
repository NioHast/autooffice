"""Tes pemeriksa path, package, dan teknologi legacy AutoOffice."""

import shutil
import subprocess
from pathlib import Path

import pytest

from tools.quality import check_no_legacy


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _violations(root: Path) -> tuple[check_no_legacy.Violation, ...]:
    return check_no_legacy.check(root).violations


def test_clean_tree_exits_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write(tmp_path, "README.md", "# Repo\n")
    _write(tmp_path, "src/autooffice/__init__.py", "")

    result = check_no_legacy.check(tmp_path)
    code = check_no_legacy.main([str(tmp_path)])

    assert result.file_count == 2
    assert result.violations == ()
    assert code == 0
    assert "Pelanggaran aktif: 0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("from docgen import build\n", "docgen-import"),
        ("import docgen.cli\n", "docgen-import"),
        ("modul = docgen.docx\n", "docgen-module"),
        ("jalankan `docgen build` untuk membangun\n", "docgen-name"),
        ("metadata `docgen-golden` aktif\n", "docgen-name"),
        ("path src/docgen/lama.py tidak dipakai\n", "src-docgen"),
        ("path src/autooffice/legacy/lama.py tidak dipakai\n", "src-autooffice-legacy"),
        ("adapter scripts/word.ps1 sudah dihapus\n", "word-ps1"),
        ("manifest package.json tidak dipakai\n", "package-json"),
        ("dependency node_modules tidak dipakai\n", "node-modules"),
        ("renderer PptxGenJS sudah dihapus\n", "pptxgenjs"),
        ("renderer Reveal.js sudah dihapus\n", "reveal"),
    ],
)
def test_active_reference_is_violation(tmp_path: Path, text: str, rule: str) -> None:
    _write(tmp_path, "docs/aktif.md", text)

    assert {item.rule for item in _violations(tmp_path)} == {rule}
    assert check_no_legacy.main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "relative",
    [
        "src/autooffice.egg-info/PKG-INFO",
        "src/docgen.egg-info/PKG-INFO",
        "build/lib/autooffice/lama.py",
        "dist/autooffice/lama.py",
        ".cache/docgen.json",
        ".pytest_cache/docgen.txt",
        ".mypy_cache/docgen.txt",
        ".ruff_cache/docgen.txt",
        ".import_linter_cache/docgen.meta.json",
        "__pycache__/docgen.cpython-315.pyc",
    ],
)
def test_ignored_artifacts_are_skipped(tmp_path: Path, relative: str) -> None:
    _write(tmp_path, relative, "from docgen import build\n")

    assert _violations(tmp_path) == ()


def test_fixture_metadata_literal_is_allowed(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/dev/testing.md",
        "- `dc:creator` = `docgen-golden` (metadata historis)\n"
        "- `cp:lastModifiedBy` = `docgen-golden` (metadata historis)\n",
    )

    assert _violations(tmp_path) == ()


def test_fixture_metadata_allowance_does_not_hide_other_violations(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/dev/testing.md",
        "`docgen-golden`\nfrom docgen import build\n",
    )

    findings = _violations(tmp_path)

    assert {item.rule for item in findings} == {"docgen-import"}
    assert findings[0].line == 2


def test_fixture_metadata_literal_is_file_specific(tmp_path: Path) -> None:
    _write(tmp_path, "docs/aktif.md", "`docgen-golden`\n")

    assert {item.rule for item in _violations(tmp_path)} == {"docgen-name"}


def test_existing_legacy_paths_are_violations(tmp_path: Path) -> None:
    _write(tmp_path, "src/docgen/__init__.py", "")
    _write(tmp_path, "src/autooffice/legacy/__init__.py", "")
    _write(tmp_path, "package.json", "{}\n")
    _write(tmp_path, "node_modules/pkg/index.js", "module.exports = {};\n")
    _write(tmp_path, "scripts/word.ps1", "# adapter lama\n")

    rule = {item.rule for item in _violations(tmp_path)}

    assert rule == {
        "src-docgen",
        "src-autooffice-legacy",
        "package-json",
        "node-modules",
        "word-ps1",
    }


def test_forbidden_legacy_directory_with_only_cache_passes(tmp_path: Path) -> None:
    cache = tmp_path / "src/docgen/__pycache__"
    cache.mkdir(parents=True)
    (cache / "x.cpython-315.pyc").write_bytes(b"cache")

    assert _violations(tmp_path) == ()


def test_forbidden_legacy_directory_with_source_file_fails(tmp_path: Path) -> None:
    path = tmp_path / "src/docgen"
    path.mkdir(parents=True)
    (path / "x.py").write_text("", encoding="utf-8")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["src-docgen"]
    assert findings[0].file == "src/docgen"


def test_forbidden_legacy_path_tracked_by_git_fails_with_cache_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache = tmp_path / "src/autooffice/legacy/__pycache__"
    cache.mkdir(parents=True)
    (cache / "x.cpython-315.pyc").write_bytes(b"cache")
    monkeypatch.setattr(
        check_no_legacy,
        "_read_tracked_index",
        lambda root: check_no_legacy.TrackedIndex(
            files=frozenset({"src/autooffice/legacy/__pycache__/x.cpython-315.pyc"})
        ),
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["src-autooffice-legacy"]
    assert findings[0].file == "src/autooffice/legacy"


def test_node_modules_with_only_cache_passes(tmp_path: Path) -> None:
    cache = tmp_path / "node_modules/.cache"
    cache.mkdir(parents=True)
    (cache / "x.bin").write_bytes(b"cache")

    assert _violations(tmp_path) == ()


def test_absent_legacy_path_passes(tmp_path: Path) -> None:
    assert _violations(tmp_path) == ()
    assert check_no_legacy.main([str(tmp_path)]) == 0


def test_missing_git_index_is_reported_as_note(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    result = check_no_legacy.check(tmp_path)
    code = check_no_legacy.main([str(tmp_path)])
    output = capsys.readouterr().out

    assert result.violations == ()
    assert len(result.notes) == 1
    assert "dilewati" in result.notes[0]
    assert code == 0
    assert "Catatan:" in output
    assert "dilewati" in output


def test_git_missing_with_git_directory_is_violation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(check_no_legacy.shutil, "which", lambda name: None)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "git tidak ditemukan" in findings[0].message
    assert check_no_legacy.main([str(tmp_path)]) == 1


def test_git_timeout_is_violation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".git").mkdir()
    recorded: dict[str, object] = {}
    monkeypatch.setattr(check_no_legacy.shutil, "which", lambda name: "git")

    def timeout(*args: object, **kwargs: object) -> None:
        recorded.update(kwargs)
        raise subprocess.TimeoutExpired(["git"], 1.0)

    monkeypatch.setattr(check_no_legacy.subprocess, "run", timeout)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "batas waktu" in findings[0].message
    assert recorded["timeout"] == check_no_legacy.GIT_TIMEOUT_SECONDS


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

    monkeypatch.setattr(check_no_legacy.subprocess, "run", failed)

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["git-index"]
    assert "dubious ownership" in findings[0].message


@pytest.mark.parametrize(
    "relative",
    ["vendor/src/docgen", "foo/src/autooffice/legacy"],
)
def test_path_rule_matches_agree_for_directory_and_file(relative: str) -> None:
    directory_matches = check_no_legacy._path_rule_matches(relative, directory=True)
    file_matches = check_no_legacy._path_rule_matches(
        f"{relative}/old.py",
        directory=False,
    )

    assert directory_matches == file_matches


@pytest.mark.parametrize(
    ("relative", "rule"),
    [
        ("vendor/src/docgen", "src-docgen"),
        ("foo/src/autooffice/legacy", "src-autooffice-legacy"),
    ],
)
def test_nested_legacy_directory_in_worktree_fails(
    tmp_path: Path,
    relative: str,
    rule: str,
) -> None:
    path = tmp_path / relative
    path.mkdir(parents=True)
    (path / "old.py").write_text("", encoding="utf-8")

    findings = _violations(tmp_path)

    matches = [item for item in findings if item.file == relative]
    assert len(matches) == 1
    assert matches[0].rule == rule


@pytest.mark.parametrize(
    ("relative", "rule"),
    [
        ("vendor/src/docgen", "src-docgen"),
        ("foo/src/autooffice/legacy", "src-autooffice-legacy"),
    ],
)
def test_nested_legacy_directory_tracked_then_deleted_fails(
    tmp_path: Path,
    relative: str,
    rule: str,
) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / relative / "old.py"
    path.parent.mkdir(parents=True)
    path.write_text("", encoding="utf-8")
    subprocess.run(
        ["git", "add", "-f", path.relative_to(tmp_path).as_posix()],
        cwd=tmp_path,
        check=True,
    )
    path.unlink()
    path.parent.rmdir()

    findings = _violations(tmp_path)

    matches = [item for item in findings if item.file == relative]
    assert len(matches) == 1
    assert matches[0].rule == rule
    assert "masih dilacak git" in matches[0].message


def test_tracked_deleted_nested_package_json_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "docs/site/package.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "-f", "docs/site/package.json"],
        cwd=tmp_path,
        check=True,
    )
    path.unlink()

    findings = _violations(tmp_path)

    matches = [
        item
        for item in findings
        if item.rule == "package-json" and item.file == "docs/site/package.json"
    ]
    assert len(matches) == 1
    assert "masih dilacak git" in matches[0].message


def test_tracked_deleted_nested_node_modules_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "vendor/node_modules/x.js"
    path.parent.mkdir(parents=True)
    path.write_text("module.exports = {};\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "-f", "vendor/node_modules/x.js"],
        cwd=tmp_path,
        check=True,
    )
    path.unlink()
    path.parent.rmdir()

    findings = _violations(tmp_path)

    matches = [item for item in findings if item.rule == "node-modules"]
    assert len(matches) == 1
    assert matches[0].file == "vendor/node_modules"
    assert "masih dilacak git" in matches[0].message


def test_similar_absent_paths_pass(tmp_path: Path) -> None:
    rules = {item.rule for item in _violations(tmp_path)}
    assert not rules & {"package-json", "node-modules"}


def test_tracked_deleted_legacy_file_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "src/docgen/old.py"
    path.parent.mkdir(parents=True)
    path.write_text("", encoding="utf-8")
    relative = path.relative_to(tmp_path).as_posix()
    subprocess.run(["git", "add", "-f", relative], cwd=tmp_path, check=True)
    path.unlink()
    path.parent.rmdir()

    findings = _violations(tmp_path)

    matches = [item for item in findings if item.rule == "src-docgen" and item.file == "src/docgen"]
    assert len(matches) == 1
    assert "masih dilacak git" in matches[0].message


def test_tracked_deleted_package_json_fails(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "package.json"
    path.write_text("{}\n", encoding="utf-8")
    subprocess.run(["git", "add", "-f", "package.json"], cwd=tmp_path, check=True)
    path.unlink()

    findings = _violations(tmp_path)

    matches = [item for item in findings if item.rule == "package-json"]
    assert len(matches) == 1
    assert "masih dilacak git" in matches[0].message


def test_tracked_legacy_cache_path_is_read_from_git_index(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git tidak tersedia")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    cache = tmp_path / "src/docgen/__pycache__"
    cache.mkdir(parents=True)
    artifact = cache / "x.cpython-315.pyc"
    artifact.write_bytes(b"cache")
    subprocess.run(
        ["git", "add", "-f", artifact.relative_to(tmp_path).as_posix()],
        cwd=tmp_path,
        check=True,
    )

    findings = _violations(tmp_path)

    assert "src/docgen/__pycache__/x.cpython-315.pyc" in check_no_legacy._tracked_files(tmp_path)
    assert [item.rule for item in findings] == ["src-docgen"]
    assert findings[0].file == "src/docgen"
    assert "masih dilacak git" in findings[0].message


@pytest.mark.parametrize(
    "relative",
    [
        "AUTO_OFFICE_PLAN.md",
        "AUTO_OFFICE_EXECUTION_LOG.md",
        "archive/autooffice-history/lessons.jsonl",
        "archive/autooffice-history/eval-cases.md",
        "docs/dev/archive/lama.md",
        "docs/dev/decisions/0001-lama.md",
        "docs/decisions/0011-f3-cleanup.md",
        "docs/contracts/cli.md",
        "docs/dev/f3-cleanup.md",
        "tests/fixtures/golden/baseline.json",
        "tests/cli/test_cli.py",
        "tests/packaging/test_autooffice_package.py",
        "tests/packaging/test_wheel_contents.py",
        "tests/tools/test_no_legacy.py",
        "tests/tools/test_quality_tools.py",
        "tools/quality/check_no_legacy.py",
    ],
)
def test_historical_and_guard_paths_are_allowed(tmp_path: Path, relative: str) -> None:
    _write(
        tmp_path,
        relative,
        "from docgen import build\njalankan `docgen build`\nscripts/word.ps1\n",
    )

    assert _violations(tmp_path) == ()


@pytest.mark.parametrize(
    "relative",
    [
        "archive/lama.md",
        "archive/other/eval-cases.md",
        "archive/autooffice-history-lama/lessons.jsonl",
        "archives/autooffice-history/lessons.jsonl",
    ],
)
def test_history_allowance_is_scoped_to_one_archive_directory(
    tmp_path: Path, relative: str
) -> None:
    _write(tmp_path, relative, "from docgen import build\n")

    assert {item.rule for item in _violations(tmp_path)} == {"docgen-import"}


def test_one_finding_per_line(tmp_path: Path) -> None:
    _write(tmp_path, "docs/aktif.md", "src/docgen dan docgen build\n")

    assert len(_violations(tmp_path)) == 1


@pytest.mark.parametrize("module", check_no_legacy.REMOVED_MODULES)
def test_removed_module_reference_in_code_fails(tmp_path: Path, module: str) -> None:
    _write(tmp_path, "src/autooffice/consumer.py", f"import {module}\n")

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-module"]
    assert module in findings[0].message
    assert check_no_legacy.main([str(tmp_path)]) == 1


@pytest.mark.parametrize("module", check_no_legacy.REMOVED_MODULES)
def test_removed_module_reference_in_tests_and_tools_fails(
    tmp_path: Path,
    module: str,
) -> None:
    _write(tmp_path, "tests/test_consumer.py", f"import {module}\n")
    _write(tmp_path, "tools/consumer.py", f"import {module}\n")

    findings = _violations(tmp_path)

    assert {item.file for item in findings} == {"tests/test_consumer.py", "tools/consumer.py"}
    assert {item.rule for item in findings} == {"removed-module"}


def test_removed_module_reference_in_pyproject_fails(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "pyproject.toml",
        '[tool.setuptools.packages.find]\nexclude = ["autooffice/google/slides"]\n',
    )

    findings = _violations(tmp_path)

    assert [item.rule for item in findings] == ["removed-module"]
    assert "autooffice.google.slides" in findings[0].message


@pytest.mark.parametrize(
    "relative",
    [
        "docs/user/note.md",
        "AUTO_OFFICE_PLAN.md",
        "AUTO_OFFICE_EXECUTION_LOG.md",
    ],
)
def test_removed_module_reference_in_documents_passes(tmp_path: Path, relative: str) -> None:
    _write(tmp_path, relative, "Modul `autooffice.google.slides` sudah dihapus.\n")

    assert _violations(tmp_path) == ()


def test_repository_is_clean() -> None:
    result = check_no_legacy.check()

    assert result.file_count > 0
    assert result.violations == ()


def test_list_prints_all_targets(capsys: pytest.CaptureFixture[str]) -> None:
    code = check_no_legacy.main(["--list"])

    output = capsys.readouterr().out
    assert code == 0
    for target in (
        "src/docgen",
        "src/autooffice/legacy",
        "from docgen / import docgen",
        "docgen.<module>",
        "word.ps1",
        "package.json",
        "node_modules",
        "PptxGenJS",
        "Reveal",
    ):
        assert target in output
    for module in check_no_legacy.REMOVED_MODULES:
        assert module in output


def test_missing_root_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_no_legacy.main([str(tmp_path / "tidak-ada")])

    assert code == 2
    assert "akar repo tidak ditemukan" in capsys.readouterr().err
