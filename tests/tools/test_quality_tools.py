"""Tes checker dokumentasi, checker test, checker kontrak, dan parser gate AutoOffice."""

import subprocess
from pathlib import Path

import pytest

from tools.quality import (
    check_docs,
    check_lane_contracts,
    check_no_legacy,
    check_removed_features,
    check_tests,
    gate,
)

REMOVED_CUTOVER_MODULES = frozenset(
    {
        "autooffice.deck_next",
        "autooffice.google.charts",
        "autooffice.google.extract",
        "autooffice.google.slides",
        "autooffice.google.sync",
        "autooffice.google.state",
        "autooffice.google.sheets",
        "autooffice.google.fake",
        "autooffice.common.zip",
    }
)
REGISTRY_VALID = """# Referensi

| Label | URL | Dipakai untuk |
| --- | --- | --- |
| Python 3.15 | https://docs.python.org/3.15/ | Bahasa. |
| Ruff | https://docs.astral.sh/ruff/ | Lint. |
"""


def _write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _docs_clean(root: Path) -> None:
    _write(root, "README.md", "# Repo\n")
    _write(
        root,
        "docs/README.md",
        "# Dokumentasi\n\n[Panduan](panduan.md)\n[Referensi](dev/references.md)\n",
    )
    _write(root, "docs/panduan.md", "# Panduan\n")
    _write(root, "docs/dev/references.md", REGISTRY_VALID)


def _run_tests(root: Path, source: str) -> check_tests.Result:
    _write(root, "tests/test_contoh.py", source)
    return check_tests.check([str(root / "tests")])


def test_docs_clean_tree_exits_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _docs_clean(tmp_path)

    result = check_docs.check(tmp_path)
    code = check_docs.main([str(tmp_path)])

    assert result.problems == ()
    assert result.file_count == 4
    assert result.entry_count == 2
    assert code == 0
    assert "Broken: 0" in capsys.readouterr().out


def test_docs_scans_autooffice_package_readmes(tmp_path: Path) -> None:
    _docs_clean(tmp_path)
    _write(
        tmp_path,
        "src/autooffice/docx/README.md",
        "# DOCX\n\n[Hilang](hilang.md)\n",
    )

    result = check_docs.check_documents(tmp_path)

    assert any(
        problem.file == "src/autooffice/docx/README.md" and "tautan rusak" in problem.message
        for problem in result.problems
    )


def test_docs_ignores_deleted_module_readmes(tmp_path: Path) -> None:
    _docs_clean(tmp_path)
    _write(tmp_path, "scripts/README.md", "# Scripts\n\n[Hilang](hilang.md)\n")
    _write(tmp_path, "src/docgen/README.md", "# Lama\n\n[Hilang](hilang.md)\n")

    result = check_docs.check_documents(tmp_path)

    assert result.problems == ()


def test_docs_scans_tools_readme(tmp_path: Path) -> None:
    _docs_clean(tmp_path)
    _write(tmp_path, "tools/README.md", "# Tools\n\n[Hilang](hilang.md)\n")

    result = check_docs.check_documents(tmp_path)

    assert any(
        problem.file == "tools/README.md" and "tautan rusak" in problem.message
        for problem in result.problems
    )


def test_docs_detects_broken_link(tmp_path: Path) -> None:
    _write(tmp_path, "docs/README.md", "# Dokumentasi\n\n[Hilang](hilang.md)\n")

    result = check_docs.check_documents(tmp_path)

    assert len(result.problems) == 1
    assert result.problems[0].file == "docs/README.md"
    assert "tautan rusak" in result.problems[0].message
    assert result.problems[0].line == 3


def test_docs_detects_heading_and_fence_violations(tmp_path: Path) -> None:
    _write(tmp_path, "docs/README.md", "# Dokumentasi\n\n[Contoh](contoh.md)\n")
    _write(tmp_path, "docs/contoh.md", "# Satu\n\n# Dua\n\n```\nkode\n```\n")

    result = check_docs.check_documents(tmp_path)

    message = " ".join(problem.message for problem in result.problems)
    assert "judul level 1" in message
    assert "code fence tanpa bahasa" in message


def test_docs_detects_unreachable_page(tmp_path: Path) -> None:
    _write(tmp_path, "docs/README.md", "# Dokumentasi\n\n[Panduan](panduan.md)\n")
    _write(tmp_path, "docs/panduan.md", "# Panduan\n")
    _write(tmp_path, "docs/yatim.md", "# Yatim\n")

    result = check_docs.check_documents(tmp_path)

    assert len(result.problems) == 1
    assert "tidak terjangkau" in result.problems[0].message


def test_docs_detects_invalid_toc_anchor(tmp_path: Path) -> None:
    content = "# Panjang\n\n## Daftar Isi\n\n- [Hilang](#bagian-hilang)\n\n## Bagian\n\n"
    _write(tmp_path, "docs/README.md", "# Dokumentasi\n\n[Panjang](panjang.md)\n")
    _write(tmp_path, "docs/panjang.md", content + "Isi paragraf.\n" * 160)

    result = check_docs.check_documents(tmp_path)

    assert len(result.problems) == 1
    assert "anchor daftar isi tidak valid" in result.problems[0].message


def test_docs_registry_rejects_duplicate_and_invalid_url(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        "docs/dev/references.md",
        "| Label | URL | Dipakai untuk |\n"
        "| --- | --- | --- |\n"
        "| Python | https://docs.python.org/3.15/ | Bahasa. |\n"
        "| Python lagi | https://docs.python.org/3.15/ | Duplikat. |\n"
        "| mypy | ftp://example.com/mypy | Salah. |\n",
    )

    result = check_docs.check_registry(path)

    assert len(result.problems) == 2
    message = " ".join(problem.message for problem in result.problems)
    assert "URL duplikat" in message
    assert "URL tidak valid" in message


def test_docs_main_returns_nonzero_on_violation(tmp_path: Path) -> None:
    _write(tmp_path, "docs/README.md", "# Dokumentasi\n\n[Hilang](hilang.md)\n")

    assert check_docs.main([str(tmp_path)]) == 1


def test_test_checker_clean_file_exits_zero(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "def test_tambah():\n    assert 2 + 2 == 4\n",
    )

    assert result.file_count == 1
    assert result.test == 1
    assert result.violations == ()
    assert check_tests.main([str(tmp_path / "tests")]) == 0


def test_test_checker_detects_assert_true(tmp_path: Path) -> None:
    result = _run_tests(tmp_path, "def test_tautologi():\n    assert True\n")

    assert [violation.kind for violation in result.violations] == ["assert_true"]
    assert check_tests.main([str(tmp_path / "tests")]) == 1


def test_test_checker_detects_sleep(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "import time\n\ndef test_tunggu():\n    time.sleep(1)\n    assert 2 + 2 == 4\n",
    )

    assert "sleep" in {violation.kind for violation in result.violations}


def test_test_checker_detects_requests_network(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "import requests\n\ndef test_jaringan():\n"
        '    respons = requests.get("https://example.com")\n'
        "    assert respons.status_code == 200\n",
    )

    assert "network" in {violation.kind for violation in result.violations}


def test_test_checker_detects_urllib_network(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "import urllib.request\n\ndef test_jaringan():\n"
        '    respons = urllib.request.urlopen("https://example.com")\n'
        "    assert respons.status == 200\n",
    )

    assert "network" in {violation.kind for violation in result.violations}


def test_test_checker_detects_write_outside_tmp_path(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "from pathlib import Path\n\ndef test_tulis():\n"
        '    path = Path("keluaran.txt")\n'
        '    path.write_text("isi", encoding="utf-8")\n'
        '    assert path.name == "keluaran.txt"\n',
    )

    assert "write" in {violation.kind for violation in result.violations}


def test_test_checker_accepts_write_inside_tmp_path(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "def test_tulis(tmp_path):\n"
        '    path = tmp_path / "keluaran.txt"\n'
        '    path.write_text("isi", encoding="utf-8")\n'
        '    assert path.read_text(encoding="utf-8") == "isi"\n',
    )

    assert result.violations == ()


def test_test_checker_detects_missing_assertion(tmp_path: Path) -> None:
    result = _run_tests(tmp_path, "def test_kosong():\n    pass\n")

    assert [violation.kind for violation in result.violations] == ["no_assert"]


def test_test_checker_accepts_local_assertion_helper(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "def _cek(nilai):\n    assert nilai == 4\n\ndef test_lewat_helper():\n    _cek(2 + 2)\n",
    )

    assert result.violations == ()


def test_test_checker_detects_skip_without_reason(tmp_path: Path) -> None:
    result = _run_tests(
        tmp_path,
        "import pytest\n\n@pytest.mark.skip\ndef test_lewati():\n    assert 2 + 2 == 4\n",
    )

    assert [violation.kind for violation in result.violations] == ["skip_without_reason"]


REGISTER_CONTRACT = """# Register audit

| ID | Rubrik | Temuan |
| --- | --- | --- |
| E-05 | Salah | Tabel header-only. |
| B-11 | Lemah | Mutasi lolos. |
| D-11 + F15 | Timpa | Paragraf kosong dan footer. |
| T-05 | Lemah | Mutation score DOCX. |
"""

INDEX_HEADER = """# Indeks kontrak

| Lane | File kontrak | Status |
| --- | --- | --- |
"""


def _contract_text(
    *,
    drop: str | None = None,
    empty: str | None = None,
    cases: int = 6,
    ownership: str = "- `src/autooffice/docx/stages/validate.py`",
    identifier: str = "E-05",
    failure: bool = True,
    matrix: str | None = None,
) -> str:
    rows = "\n".join(
        f"| Kasus {index} | {'Gagal' if failure and index == cases else 'Lulus'} |"
        for index in range(1, cases + 1)
    )
    matrix = matrix or f"| Kasus | Harapan |\n| --- | --- |\n{rows}"
    sections = {
        "Tujuan": f"| ID register | Ringkasan |\n| --- | --- |\n| {identifier} | Perbaiki. |",
        "Input": "Markdown.",
        "Output": "DOCX.",
        "Jaminan": "- Perilaku benar.",
        "Error mode": "| Kondisi | Pesan |\n| --- | --- |\n| invalid | error |",
        "Matriks kasus": matrix,
        "Acceptance": "- Test lulus.",
        "Kepemilikan": ownership,
        "Di luar scope": "- Tidak ada.",
    }
    lines = ["# Kontrak uji", ""]
    for title in check_lane_contracts.REQUIRED_SECTIONS:
        if title == drop:
            continue
        body = "" if title == empty else sections[title]
        lines.extend([f"## {title}", "", body, ""])
    return "\n".join(lines)


def _contract_repo(
    root: Path,
    text: str | None,
    *,
    status: str = "aktif",
    write_contract: bool = True,
    extra_paths: tuple[str, ...] = (),
    index_reference: str | None = None,
    register_path: str | None = "docs/dev/audit-register.md",
) -> Path:
    if register_path is not None:
        _write(root, register_path, REGISTER_CONTRACT)
    reference = index_reference if index_reference is not None else "`e05.md`"
    _write(
        root,
        "docs/dev/lanes/README.md",
        INDEX_HEADER + f"| Uji | {reference} | {status} |\n",
    )
    if write_contract and text is not None:
        _write(root, "docs/dev/lanes/e05.md", text)
    _write(root, "src/autooffice/docx/stages/validate.py", "")
    _write(root, "tests/docx/test_validate_captions.py", "")
    for path in extra_paths:
        _write(root, path, "")
    return root


def test_contracts_clean_tree_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _contract_repo(tmp_path, _contract_text())

    result = check_lane_contracts.check(repo)
    code = check_lane_contracts.main([str(repo)])

    assert result.problems == ()
    assert result.file_count == 1
    assert result.case_count == 6
    assert code == 0
    assert "Pelanggaran: 0" in capsys.readouterr().out


def test_contracts_accept_active_lane_with_archived_register(tmp_path: Path) -> None:
    repo = _contract_repo(
        tmp_path,
        _contract_text(),
        register_path="docs/dev/archive/audit-register.md",
    )

    result = check_lane_contracts.check(repo)

    assert result.problems == ()
    assert result.file_count == 1


def test_contracts_reject_missing_register_and_report_searched_paths(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _contract_repo(tmp_path, _contract_text(), register_path=None)

    result = check_lane_contracts.check(repo)
    code = check_lane_contracts.main([str(repo)])
    output = capsys.readouterr().out

    assert code == 1
    assert len(result.problems) == 1
    assert "register audit tidak ditemukan" in result.problems[0].message
    assert "docs/dev/audit-register.md" in result.problems[0].message
    assert "docs/dev/archive/audit-register.md" in result.problems[0].message
    assert "register audit tidak ditemukan" in output


def test_contracts_reject_missing_heading(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(drop="Output"))

    result = check_lane_contracts.check(repo)

    assert any(
        "heading wajib tidak ditemukan: ## Output" in problem.message for problem in result.problems
    )


def test_contracts_accept_indented_heading_with_closing_marks(tmp_path: Path) -> None:
    text = _contract_text().replace("## Tujuan", " ## Tujuan ##", 1)
    repo = _contract_repo(tmp_path, text)

    assert check_lane_contracts.check(repo).problems == ()


def test_contracts_ignore_heading_inside_code_fence(tmp_path: Path) -> None:
    text = _contract_text().replace(
        "## Input\n\nMarkdown.",
        "```text\n## Input\n```\n",
    )
    repo = _contract_repo(tmp_path, text)

    result = check_lane_contracts.check(repo)

    assert any(
        "heading wajib tidak ditemukan: ## Input" in problem.message for problem in result.problems
    )


def test_contracts_reject_too_few_cases(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(cases=5))

    result = check_lane_contracts.check(repo)

    message = " ".join(problem.message for problem in result.problems)
    assert "memuat 5 baris" in message
    assert "minimal 6 baris" in message


def test_contracts_count_numbered_and_plus_items(tmp_path: Path) -> None:
    matrix = "\n".join(
        [
            "+ Kasus 1 gagal",
            "1. Kasus 2",
            "2) Kasus 3",
            "* Kasus 4",
            "- Kasus 5",
            "+ Kasus 6",
        ]
    )
    repo = _contract_repo(tmp_path, _contract_text(matrix=matrix))

    result = check_lane_contracts.check(repo)

    assert result.problems == ()
    assert result.case_count == 6


@pytest.mark.parametrize(
    "matrix",
    [
        "Kasus | Harapan\n-- | --\nA | gagal\nB | x\nC | x\nD | x\nE | x\nF | x",
        "| Kasus | Harapan |\n|--|--|\n| A | gagal |\n| B | x |\n| C | x |\n"
        "| D | x |\n| E | x |\n| F | x |",
    ],
    ids=["tanpa-pipe-tepi", "separator-dua-hubung"],
)
def test_contracts_count_table_variants(tmp_path: Path, matrix: str) -> None:
    repo = _contract_repo(tmp_path, _contract_text(matrix=matrix))

    result = check_lane_contracts.check(repo)

    assert result.problems == ()
    assert result.case_count == 6


def test_contracts_reject_missing_failure_keyword(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(failure=False))

    result = check_lane_contracts.check(repo)

    message = " ".join(problem.message for problem in result.problems)
    assert "memuat 6 baris" in message
    assert "gagal" in message


def test_contracts_reject_empty_input_section(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(empty="Input"))

    result = check_lane_contracts.check(repo)

    assert any("bagian Input wajib memuat isi" in problem.message for problem in result.problems)


def test_contracts_reject_empty_ownership_section(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(empty="Kepemilikan"))

    result = check_lane_contracts.check(repo)

    assert any("bagian Kepemilikan wajib memuat" in problem.message for problem in result.problems)


def test_contracts_reject_ownership_without_path(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(ownership="- Hanya prosa tanpa path."))

    result = check_lane_contracts.check(repo)

    assert any(
        "bagian Kepemilikan wajib memuat minimal satu path" in problem.message
        for problem in result.problems
    )


def test_contracts_reject_missing_ownership_path(tmp_path: Path) -> None:
    repo = _contract_repo(
        tmp_path,
        _contract_text(ownership="- `src/autooffice/docx/tidak-ada.py`"),
    )

    result = check_lane_contracts.check(repo)

    assert any(
        "path kepemilikan tidak ditemukan: src/autooffice/docx/tidak-ada.py" in problem.message
        and "tambahkan (baru)" in problem.message
        and "(dihapus)" in problem.message
        for problem in result.problems
    )


def test_contracts_ignore_new_and_deleted_marker_existence(tmp_path: Path) -> None:
    ownership = (
        "- `src/autooffice/docx/stages/baru.py` (baru)\n"
        "- `src/autooffice/docx/stages/lama.py` (dihapus)"
    )
    before = _contract_repo(tmp_path / "before", _contract_text(ownership=ownership))
    after = _contract_repo(
        tmp_path / "after",
        _contract_text(ownership=ownership),
        extra_paths=(
            "src/autooffice/docx/stages/baru.py",
            "src/autooffice/docx/stages/lama.py",
        ),
    )

    assert check_lane_contracts.check(before).problems == ()
    assert check_lane_contracts.check(after).problems == ()


def test_contracts_accept_path_suffix_glob_and_root_file(tmp_path: Path) -> None:
    ownership = (
        "- `src/autooffice/docx/stages/validate.py:12`\n"
        "- `tests/docx/test_validate_captions.py::test_nama`\n"
        "- `src/autooffice/docx/**/*.py`\n"
        "- `README.md`"
    )
    repo = _contract_repo(
        tmp_path,
        _contract_text(ownership=ownership),
        extra_paths=("README.md",),
    )

    result = check_lane_contracts.check(repo)

    assert result.problems == ()


def test_contracts_reject_duplicate_ownership_across_active_contracts(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text())
    _write(
        repo,
        "docs/dev/lanes/README.md",
        INDEX_HEADER + "| Uji A | `e05.md` | aktif |\n| Uji B | `e06.md` | aktif |\n",
    )
    _write(repo, "docs/dev/lanes/e06.md", _contract_text())

    result = check_lane_contracts.check(repo)

    message = " ".join(problem.message for problem in result.problems)
    assert "kepemilikan ganda" in message
    assert "e05.md" in message
    assert "e06.md" in message


def test_contracts_reject_unknown_register_id(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text(identifier="E-99"))

    result = check_lane_contracts.check(repo)

    message = " ".join(problem.message for problem in result.problems)
    assert "ID register tidak dikenal: E-99" in message
    assert "dikenal di register" in message
    assert "E-05" in message


def test_contracts_ignore_prose_id_when_table_id_is_unknown(tmp_path: Path) -> None:
    text = _contract_text(identifier="E-99").replace("Perbaiki.", "E-05 di prosa.")
    repo = _contract_repo(tmp_path, text)

    result = check_lane_contracts.check(repo)

    assert any("ID register tidak dikenal: E-99" in problem.message for problem in result.problems)


def test_contracts_accept_table_id_when_prose_id_is_unknown(tmp_path: Path) -> None:
    text = _contract_text(identifier="E-05").replace("Perbaiki.", "E-05 di prosa, E-99 juga.")
    repo = _contract_repo(tmp_path, text)

    assert check_lane_contracts.check(repo).problems == ()


def test_contracts_reject_duplicate_or_misordered_headings(tmp_path: Path) -> None:
    duplicate = _contract_repo(
        tmp_path / "duplicate",
        _contract_text() + "\n## Input\n\nTambahan.\n",
    )
    duplicate_problems = check_lane_contracts.check(duplicate).problems

    text = _contract_text().replace(
        "## Input\n\nMarkdown.\n\n## Output\n\nDOCX.",
        "## Output\n\nDOCX.\n\n## Input\n\nMarkdown.",
    )
    misordered = _contract_repo(tmp_path / "misordered", text)
    misordered_problems = check_lane_contracts.check(misordered).problems

    assert any("heading ganda: ## Input" in problem.message for problem in duplicate_problems)
    assert any("urutan heading wajib salah" in problem.message for problem in misordered_problems)


def test_contracts_accept_combined_and_test_register_ids(tmp_path: Path) -> None:
    combined = _contract_repo(tmp_path, _contract_text(identifier="D-11 + F15"))
    assert check_lane_contracts.check(combined).problems == ()

    test_id = _contract_repo(tmp_path / "id-test", _contract_text(identifier="T-05"))
    assert check_lane_contracts.check(test_id).problems == ()


def test_contracts_reject_missing_id_register_column(tmp_path: Path) -> None:
    text = _contract_text().replace("| ID register | Ringkasan |", "| ID | Ringkasan |")
    repo = _contract_repo(tmp_path, text)

    result = check_lane_contracts.check(repo)

    assert any("kolom ID register" in problem.message for problem in result.problems)


def test_contracts_skip_template_and_reject_unlisted_file(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, _contract_text())
    _write(repo, "docs/dev/lanes/_template.md", "# Templat\n\n## Input\n")
    assert check_lane_contracts.check(repo).problems == ()

    _write(repo, "docs/dev/lanes/orphan.md", _contract_text())
    result = check_lane_contracts.check(repo)

    assert any("tidak terdaftar di indeks" in problem.message for problem in result.problems)


def test_contracts_reject_missing_active_file(tmp_path: Path) -> None:
    repo = _contract_repo(tmp_path, None, write_contract=False)

    result = check_lane_contracts.check(repo)

    assert any("kontrak aktif tidak ditemukan" in problem.message for problem in result.problems)


def test_contracts_allow_finished_lane_without_file(tmp_path: Path) -> None:
    repo = _contract_repo(
        tmp_path,
        None,
        status="selesai",
        write_contract=False,
        index_reference="main @ 0d95bc4",
    )

    result = check_lane_contracts.check(repo)

    assert result.problems == ()
    assert result.file_count == 0


def test_contracts_accept_finished_lane_with_stored_file_and_sha(tmp_path: Path) -> None:
    repo = _contract_repo(
        tmp_path,
        _contract_text(),
        status="selesai",
        index_reference="`e05.md` main @ 0d95bc4",
    )

    result = check_lane_contracts.check(repo)

    assert result.problems == ()
    assert result.file_count == 0


def test_contracts_reject_finished_lane_without_sha(tmp_path: Path) -> None:
    repo = _contract_repo(
        tmp_path,
        None,
        status="selesai",
        write_contract=False,
        index_reference="tanpa commit",
    )

    result = check_lane_contracts.check(repo)

    assert any("commit merge" in problem.message for problem in result.problems)


def test_repository_contracts_are_valid() -> None:
    result = check_lane_contracts.check(Path(__file__).resolve().parents[2])

    assert result.problems == ()


def test_index_helpers_agree_on_repository() -> None:
    root = Path(__file__).resolve().parents[2]

    removed = check_removed_features._read_tracked_index(root)
    legacy = check_no_legacy._read_tracked_index(root)

    assert check_removed_features.GIT_TIMEOUT_SECONDS == check_no_legacy.GIT_TIMEOUT_SECONDS
    assert removed.files == legacy.files
    assert removed.error == legacy.error
    assert removed.skipped == legacy.skipped
    assert removed.files


def test_index_helpers_share_skip_and_failure_behavior(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    removed = check_removed_features._read_tracked_index(tmp_path)
    legacy = check_no_legacy._read_tracked_index(tmp_path)

    assert removed.skipped is legacy.skipped is True
    assert removed.error is None
    assert legacy.error is None

    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(check_removed_features.shutil, "which", lambda name: None)
    removed_failure = check_removed_features._read_tracked_index(tmp_path)
    legacy_failure = check_no_legacy._read_tracked_index(tmp_path)

    assert removed_failure.files == legacy_failure.files == frozenset()
    assert removed_failure.error == legacy_failure.error == "git tidak ditemukan"


def test_removed_module_guards_match_cutover_set() -> None:
    assert check_removed_features.REMOVED_MODULES == check_no_legacy.REMOVED_MODULES
    assert set(check_removed_features.REMOVED_MODULES) == REMOVED_CUTOVER_MODULES
    assert set(check_removed_features.REMOVED_MODULE_PATHS) <= set(
        check_removed_features.FORBIDDEN_PATHS
    )


def test_gate_runs_contract_checker() -> None:
    steps = {step.name: step for step in gate.build_steps()}

    assert steps["lane-contracts"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_lane_contracts.py",
    )
    assert steps["lane-contracts"].blocking is True


def test_gate_runs_deck_template_checker_before_tests() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert steps["deck-template"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_deck_template.py",
    )
    assert steps["deck-template"].blocking is True
    assert names.index("deck-template") < names.index("tests")
    assert names.index("deck-template") > names.index("removed-features")


def test_gate_runs_deck_corpus_checker_after_deck_template() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert steps["deck-corpus"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_deck_corpus.py",
    )
    assert steps["deck-corpus"].blocking is True
    assert names.index("deck-corpus") == names.index("deck-template") + 1
    assert names.index("deck-corpus") < names.index("tests")


def test_gate_parser_defaults_to_all_steps() -> None:
    args = gate.build_parser().parse_args([])

    assert args.steps == []
    assert args.list_steps is False
    assert args.dry_run is False
    assert args.keep_going is False
    assert gate.select_steps(args.steps) == gate.build_steps()


def test_gate_step_order_matches_documented_gate() -> None:
    assert gate.step_names() == (
        "format",
        "lint",
        "types",
        "imports",
        "gen-docs",
        "doc-refs",
        "removed-features",
        "figures-check",
        "deck-template",
        "deck-corpus",
        "tests",
        "coverage-policy",
        "lock",
        "docs",
        "test-quality",
        "no-legacy",
        "python-style",
        "identifiers",
        "source-style",
        "contracts",
        "schema-symmetry",
        "display-literals",
        "complexity",
        "filter-contract",
        "lane-contracts",
    )


def test_gate_coverage_steps_use_risk_based_policy() -> None:
    steps = {step.name: step for step in gate.build_steps()}

    assert "--cov-fail-under=90" in steps["tests"].command
    assert steps["coverage-policy"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_coverage.py",
    )
    assert steps["coverage-policy"].blocking is True
    assert steps["no-legacy"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_no_legacy.py",
    )
    assert steps["no-legacy"].blocking is True
    assert steps["python-style"].blocking is True
    assert steps["identifiers"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_identifiers.py",
    )
    assert steps["identifiers"].blocking is True
    assert steps["source-style"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_source_style.py",
    )
    assert steps["source-style"].blocking is True


def test_gate_select_steps_preserves_gate_order() -> None:
    steps = gate.select_steps(["docs", "lint"])

    assert gate.step_names(steps) == ("lint", "docs")


def test_gate_parser_rejects_unknown_step() -> None:
    with pytest.raises(SystemExit) as error:
        gate.build_parser().parse_args(["tidak-ada"])

    assert error.value.code == 2


def test_gate_list_prints_steps(capsys: pytest.CaptureFixture[str]) -> None:
    code = gate.main(["--list", "docs"])

    assert code == 0
    assert "docs" in capsys.readouterr().out


def test_gate_list_includes_lock_and_no_legacy(capsys: pytest.CaptureFixture[str]) -> None:
    code = gate.main(["--list"])

    names = [line.split()[0] for line in capsys.readouterr().out.splitlines()]
    assert code == 0
    assert "lock" in names
    assert "no-legacy" in names


def test_gate_list_and_dry_run_include_identifier_and_source_style(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert gate.main(["--list"]) == 0
    listed = capsys.readouterr().out
    assert "identifiers" in listed
    assert "source-style" in listed

    assert gate.main(["--dry-run"]) == 0
    dry_run = capsys.readouterr().out
    assert "tools/quality/check_identifiers.py" in dry_run
    assert "tools/quality/check_source_style.py" in dry_run


def test_gate_dry_run_does_not_execute(capsys: pytest.CaptureFixture[str]) -> None:
    code = gate.main(["--dry-run", "docs"])

    output = capsys.readouterr().out
    assert code == 0
    assert "tools/quality/check_docs.py" in output
    assert "pytest" not in output


def test_gate_stops_on_first_failure(tmp_path: Path) -> None:
    calls: list[tuple[str, ...]] = []

    def runner(command: tuple[str, ...], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 1 if len(calls) == 1 else 0)

    code = gate.run_steps(gate.select_steps(["lint", "docs"]), tmp_path, runner=runner)

    assert code == 1
    assert len(calls) == 1
    assert calls[0] == ("uv", "run", "ruff", "check", ".")


def test_gate_keep_going_returns_nonzero_when_a_step_fails(tmp_path: Path) -> None:
    calls: list[tuple[str, ...]] = []

    def runner(command: tuple[str, ...], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 1 if len(calls) == 1 else 0)

    code = gate.run_steps(
        gate.select_steps(["lint", "docs"]),
        tmp_path,
        runner=runner,
        keep_going=True,
    )

    assert code == 1
    assert len(calls) == 2
    assert calls[0] == ("uv", "run", "ruff", "check", ".")
    assert calls[1] == ("uv", "run", "python", "tools/quality/check_docs.py")


def test_gate_keep_going_returns_zero_when_all_steps_pass(tmp_path: Path) -> None:
    calls: list[tuple[str, ...]] = []

    def runner(command: tuple[str, ...], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    code = gate.run_steps(
        gate.select_steps(["lint", "docs"]),
        tmp_path,
        runner=runner,
        keep_going=True,
    )

    assert code == 0
    assert len(calls) == 2


def test_gate_commands_never_call_live_office_or_google() -> None:
    command = " ".join(gate.format_command(step) for step in gate.build_steps()).lower()

    assert "autooffice doctor" not in command
    assert "autooffice build" not in command
    assert "google" not in command
    assert "word" not in command
    assert "powerpoint" not in command
