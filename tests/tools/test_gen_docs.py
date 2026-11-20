"""Tes generator tabel dokumentasi AutoOffice."""

import re
import shutil
from pathlib import Path

import pytest

from tools.quality import gate, gen_docs

DOCUMENTS = (
    "docs/user/cli.md",
    "docs/user/document-format.md",
    "docs/dev/quality-gates.md",
)
ABSOLUTE_PATH_PATTERN = re.compile(
    r"(?<![\w.])[A-Za-z]:[\\/]|(?<![\w.])/(?:home|Users|root|tmp|usr)/"
)


def _copy_documents(root: Path) -> Path:
    """Salin tiga dokumen target ke direktori sementara."""
    for name in DOCUMENTS:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gen_docs.REPO_ROOT / name, target)
    return root


def _block_span(text: str, block: str) -> tuple[int, int]:
    """Rentang penanda blok dari pembuka sampai penutup."""
    start = text.index(f"<!-- generated: {block} -->")
    end = text.index("<!-- /generated -->", start) + len("<!-- /generated -->")
    return start, end


def _remove_block(text: str, block: str) -> str:
    start, end = _block_span(text, block)
    return text[:start] + text[end:]


def _duplicate_block(text: str, block: str) -> str:
    start, end = _block_span(text, block)
    return f"{text[:end]}\n\n{text[start:end]}{text[end:]}"


def test_generator_is_deterministic(tmp_path: Path) -> None:
    root = _copy_documents(tmp_path)
    path = root / "docs/user/cli.md"
    text = path.read_text(encoding="utf-8")
    assert "| `build` |" in text
    path.write_text(text.replace("| `build` |", "| `build`  |", 1), encoding="utf-8")

    assert gen_docs.main(["--root", str(root)]) == 0
    first = {name: (root / name).read_bytes() for name in DOCUMENTS}
    assert gen_docs.main(["--root", str(root)]) == 0
    second = {name: (root / name).read_bytes() for name in DOCUMENTS}

    assert first == second
    assert "| `build`  |" not in (root / "docs/user/cli.md").read_text(encoding="utf-8")


def test_check_passes_on_repository(capsys: pytest.CaptureFixture[str]) -> None:
    code = gen_docs.main(["--check"])
    output = capsys.readouterr().out

    assert code == 0
    assert "Blok generated sinkron: 3" in output


@pytest.mark.parametrize(
    ("document", "block"),
    (
        ("docs/user/cli.md", "cli-flags"),
        ("docs/user/document-format.md", "config-keys"),
        ("docs/dev/quality-gates.md", "gate-steps"),
    ),
)
def test_check_fails_and_names_changed_block(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    document: str,
    block: str,
) -> None:
    root = _copy_documents(tmp_path)
    path = root / document
    text = path.read_text(encoding="utf-8")
    marker = f"<!-- generated: {block} -->\n"
    position = text.index(marker) + len(marker)
    changed = text[:position] + "| rusak | - | - |\n" + text[position:]
    path.write_text(changed, encoding="utf-8")

    code = gen_docs.main(["--check", "--root", str(root)])
    output = capsys.readouterr().out

    assert code == 1
    assert document in output
    assert block in output


@pytest.mark.parametrize("mode", ("missing", "duplicate"))
def test_check_fails_when_block_marker_missing_or_duplicated(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    root = _copy_documents(tmp_path)
    document = "docs/dev/quality-gates.md"
    path = root / document
    text = path.read_text(encoding="utf-8")
    changed = (
        _remove_block(text, "gate-steps")
        if mode == "missing"
        else _duplicate_block(text, "gate-steps")
    )
    path.write_text(changed, encoding="utf-8")

    code = gen_docs.main(["--check", "--root", str(root)])
    output = capsys.readouterr().out

    assert code == 1
    assert document in output
    assert "gate-steps" in output
    if mode == "missing":
        assert "tidak ditemukan" in output
    else:
        assert "2 kali" in output


@pytest.mark.parametrize("mode", ("missing", "duplicate"))
def test_write_documents_validates_all_before_writing(tmp_path: Path, mode: str) -> None:
    root = _copy_documents(tmp_path)
    stale_path = root / "docs/user/cli.md"
    stale_text = stale_path.read_text(encoding="utf-8")
    stale = stale_text.replace(
        "| `build` | `--out OUT` | Direktori output final. |",
        "| `build` | `--out OUT` | Diubah manual. |",
    )
    assert stale != stale_text
    stale_path.write_text(stale, encoding="utf-8")

    broken_path = root / "docs/dev/quality-gates.md"
    broken_text = broken_path.read_text(encoding="utf-8")
    broken = (
        _remove_block(broken_text, "gate-steps")
        if mode == "missing"
        else _duplicate_block(broken_text, "gate-steps")
    )
    broken_path.write_text(broken, encoding="utf-8")

    before = {name: (root / name).read_bytes() for name in DOCUMENTS}
    with pytest.raises(gen_docs.BlockError):
        gen_docs.write_documents(root)
    after = {name: (root / name).read_bytes() for name in DOCUMENTS}

    assert after == before


def test_config_table_uses_effective_defaults() -> None:
    table = gen_docs.config_keys_table()
    expected = {
        "glossary": "`terms.txt`",
        "format": "`undip-msi`",
        "bibliography": "`references.bib`",
        "csl": "`citation.csl`",
    }

    for key, default in expected.items():
        assert any(
            line.startswith(f"| `{key}` ") and default in line for line in table.splitlines()
        )


@pytest.mark.parametrize("block", gen_docs.BLOCKS, ids=lambda item: item.name)
def test_generated_block_has_no_absolute_path(block: gen_docs.GeneratedBlock) -> None:
    text = block.table()

    assert str(gen_docs.REPO_ROOT) not in text
    assert gen_docs.REPO_ROOT.as_posix() not in text
    assert ABSOLUTE_PATH_PATTERN.search(text) is None


def test_gate_checks_generated_docs_before_tests() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert steps["gen-docs"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/gen_docs.py",
        "--check",
    )
    assert names.index("gen-docs") < names.index("tests")
