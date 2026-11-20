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
