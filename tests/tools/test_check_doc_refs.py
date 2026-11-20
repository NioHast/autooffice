"""Tes pemeriksa path repo dan kode error pada dokumentasi AutoOffice."""

from pathlib import Path

import pytest

from tools.quality import check_doc_refs, gate

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_repository_documentation_has_no_dead_references() -> None:
    result = check_doc_refs.check(REPO_ROOT)

    assert result.file_count > 0
    assert result.violations == ()
    assert check_doc_refs.main([str(REPO_ROOT)]) == 0


def test_valid_paths_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name, text in (
        ("README.md", "# Akar\n"),
        ("pyproject.toml", "[project]\n"),
        ("pytest.ini", "[pytest]\n"),
        ("LICENSE", "MIT\n"),
        ("AUTO_OFFICE_PLAN.md", "# Rencana\n"),
        ("AUTO_OFFICE_EXECUTION_LOG.md", "# Log\n"),
        ("docs/README.md", "# Indeks\n"),
        ("src/autooffice/module.py", ""),
    ):
        _write(tmp_path, name, text)
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n"
        "\n"
        "Lihat `docs/README.md`, `src/autooffice/module.py`, `README.md`, "
        "`pyproject.toml`, `pytest.ini`, `LICENSE`, `AUTO_OFFICE_PLAN.md`, "
        "dan `AUTO_OFFICE_EXECUTION_LOG.md`.\n",
    )

    code = check_doc_refs.main([str(tmp_path)])

    assert code == 0
    assert "Referensi mati: 0" in capsys.readouterr().out


def test_path_relative_to_document_directory_passes(tmp_path: Path) -> None:
    _write(tmp_path, "docs/docs/README.md", "# Indeks lain\n")
    _write(tmp_path, "docs/guide.md", "Lihat `docs/README.md`.\n")

    assert check_doc_refs.main([str(tmp_path)]) == 0


def test_missing_path_fails_with_file_and_line(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n\nLihat `docs/hilang.md`.\n",
    )

    code = check_doc_refs.main([str(tmp_path)])

    output = capsys.readouterr().out
    assert code == 1
    assert "docs/guide.md:3:" in output
    assert "docs/hilang.md" in output


def test_anchor_suffix_is_removed_before_prefix_check(tmp_path: Path) -> None:
    _write(tmp_path, "docs/guide.md", "Lihat `README.md#bagian`.\n")

    code = check_doc_refs.main([str(tmp_path)])

    assert code == 1


def test_pytest_node_suffix_is_removed_before_resolution(tmp_path: Path) -> None:
    _write(tmp_path, "tests/sample/test_module.py", "")
    _write(
        tmp_path,
        "docs/guide.md",
        "Lihat `tests/sample/test_module.py::test_sesuatu`.\n",
    )

    assert check_doc_refs.main([str(tmp_path)]) == 0


def test_path_inside_fence_is_ignored(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n"
        "\n"
        "```text\n"
        "`docs/hilang.md`\n"
        "```\n"
        "\n"
        "Contoh biasa: `gambar/logo.png` dan `out/Tugas.docx`.\n",
    )

    assert check_doc_refs.main([str(tmp_path)]) == 0


def test_known_error_code_passes(tmp_path: Path) -> None:
    _write(tmp_path, "src/autooffice/errors.py", 'TOC_CODE = "TOC-MARKER-MISSING"\n')
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n\nKode `TOC-MARKER-MISSING` dipakai saat marker hilang.\n",
    )

    assert check_doc_refs.main([str(tmp_path)]) == 0


def test_unknown_error_code_fails_with_file_and_line(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n\nKode `FIKTIF-KODE-BARU` tidak ada di kode.\n",
    )

    code = check_doc_refs.main([str(tmp_path)])

    output = capsys.readouterr().out
    assert code == 1
    assert "docs/guide.md:3:" in output
    assert "FIKTIF-KODE-BARU" in output


def test_error_code_inside_fence_is_ignored(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "docs/guide.md",
        "# Panduan\n\n```text\n`FIKTIF-KODE-BARU`\n```\n",
    )

    assert check_doc_refs.main([str(tmp_path)]) == 0


def test_missing_root_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_doc_refs.main([str(tmp_path / "tidak-ada")])

    assert code == 2
    assert "akar repo tidak ditemukan" in capsys.readouterr().err


def test_gate_runs_documentation_reference_checker_before_tests() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert steps["doc-refs"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_doc_refs.py",
    )
    assert steps["doc-refs"].blocking is True
    assert names.index("doc-refs") < names.index("tests")
    assert names.index("removed-features") < names.index("tests")
