"""Tes generator tabel dokumentasi AutoOffice."""

import re
import shutil
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from tools.quality import gate, gen_docs

DOCUMENTS = (
    "docs/user/cli.md",
    "docs/user/document-format.md",
    "docs/dev/quality-gates.md",
    "docs/dev/error-codes.md",
)
ABSOLUTE_PATH_PATTERN = re.compile(
    r"(?<![\w.])[A-Za-z]:[\\/]|(?<![\w.])/(?:home|Users|root|tmp|usr)/"
)
SHA256_LITERAL_PATTERN = re.compile(r"\b[0-9a-f]{64}\b")


@pytest.fixture
def error_registry(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Registry ERROR_CODES palsu untuk menguji blok error-codes."""
    module = ModuleType("autooffice.errors")
    module.ERROR_CODES = {
        "TEST-ERROR": "Kesalahan uji.",
        "TEST-WARNING": "Peringatan uji.",
    }
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)
    return module


def _copy_documents(root: Path) -> Path:
    """Salin empat dokumen target ke direktori sementara."""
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
    assert "Blok generated sinkron: 6" in output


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
def test_generated_block_has_no_absolute_path(
    block: gen_docs.GeneratedBlock,
    error_registry: ModuleType,
) -> None:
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


def test_deck_catalog_lists_layouts_and_slots() -> None:
    table = gen_docs.deck_catalog_table()

    assert "Spec versi" in table
    assert "| `cover` | frame |" in table
    assert "`title` (0.90, 1.28, 10.90, 2.20)" in table
    assert "| `body` | `text`, `code`, `quote` | ya | - |" in table
    assert "| `group1` | `toc_group` | tidak | `toc` |" in table
    assert "| `items` | `list_items` | ya | - |" in table
    assert "| `list` | frame |" in table


def test_deck_catalog_changes_when_spec_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = gen_docs.deck_catalog_table()
    spec = gen_docs._deck_spec()
    cover = spec.layout("cover")
    changed_area = replace(cover.areas[0], rect=(914400, 502920, 457200, 219456))
    changed_cover = replace(cover, areas=(changed_area, *cover.areas[1:]))
    changed_spec = replace(
        spec,
        layouts=tuple(
            changed_cover if layout.layout_id == "cover" else layout for layout in spec.layouts
        ),
    )
    monkeypatch.setattr(gen_docs, "_deck_spec", lambda: changed_spec)

    assert gen_docs.deck_catalog_table() != original


def test_baseline_hashes_reads_manifest_baseline_and_pin() -> None:
    from autooffice.docx.contracts.package import REFERENCE_SHA256

    table = gen_docs.baseline_hashes_table()
    for name, digest in gen_docs._template_hashes().items():
        assert f"| `{name}` | `{digest}` |" in table
    for entry in gen_docs._deck_baseline_entries().values():
        assert f"| `{entry['source']}` | `{entry['sha256']}` |" in table
    assert f"`{REFERENCE_SHA256}`" in table
    assert "c17cd412a6da2a6115933b2bab77d66c9b385fb1195994c67e2ca537d3f448bf" not in table


def test_baseline_hashes_changes_when_manifest_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = gen_docs.baseline_hashes_table()
    hashes = dict(gen_docs._template_hashes())
    name = sorted(hashes)[0]
    first = hashes[name][0]
    hashes[name] = ("0" if first != "0" else "1") + hashes[name][1:]
    monkeypatch.setattr(gen_docs, "_template_hashes", lambda: hashes)

    assert gen_docs.baseline_hashes_table() != original


def test_generator_contains_no_sha256_literal() -> None:
    source = Path(gen_docs.__file__).read_text(encoding="utf-8")

    assert SHA256_LITERAL_PATTERN.findall(source) == []


def test_cli_surface_matches_parser_and_target_constants() -> None:
    from autooffice.cli.targets import DECK_TARGETS, DOCTOR_TARGETS, MD_TARGETS

    parser = gen_docs._cli_parser()
    table = gen_docs.cli_surface_table()
    for command, subparser in gen_docs._command_parsers(parser):
        assert f"| `{command}` |" in table
        for action in subparser._actions:
            if action.option_strings and type(action).__name__ not in gen_docs.AUTOMATIC_ACTIONS:
                assert gen_docs._flag_label(action) in table
    for target in (*MD_TARGETS, *DECK_TARGETS, *DOCTOR_TARGETS):
        assert f"`{target}`" in table
    assert "`0`, `1`, `2`, `130`" in table
    assert "| `CLI-COMMAND` | `2` |" in table


def test_cli_surface_changes_when_parser_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parser = gen_docs._cli_parser()
    build = next(
        subparser for command, subparser in gen_docs._command_parsers(parser) if command == "build"
    )
    build.add_argument("--probe", action="store_true", help="Flag uji.")
    original = gen_docs.cli_surface_table()
    monkeypatch.setattr(gen_docs, "_cli_parser", lambda: parser)

    assert gen_docs.cli_surface_table() != original


def test_error_codes_requires_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    module = ModuleType("autooffice.errors")
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    with pytest.raises(
        gen_docs.BlockError,
        match=r"ERROR_CODES.*iter_error_codes",
    ):
        gen_docs.error_codes_table()


def test_error_codes_changes_when_registry_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")
    module.ERROR_CODES = {"TEST-B": "Kedua.", "TEST-A": "Pertama."}
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)
    first = gen_docs.error_codes_table()

    assert first.index("`TEST-A`") < first.index("`TEST-B`")
    module.ERROR_CODES = {"TEST-A": "Diubah."}
    assert gen_docs.error_codes_table() != first


def test_error_codes_reads_iter_codes_without_error_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")

    def iter_error_codes():
        yield "TEST-B", "Kedua."
        yield "TEST-A", "Pertama."

    module.iter_error_codes = iter_error_codes
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    table = gen_docs.error_codes_table()

    assert table.index("`TEST-A`") < table.index("`TEST-B`")
    assert "Pertama." in table
    assert "Kedua." in table


def test_error_codes_rejects_empty_iter_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")

    def iter_error_codes():
        return iter(())

    module.iter_error_codes = iter_error_codes
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    with pytest.raises(gen_docs.BlockError, match="kosong"):
        gen_docs.error_codes_table()


def test_error_codes_rejects_duplicate_iter_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")

    def iter_error_codes():
        yield "TEST-A", "Pertama."
        yield "TEST-A", "Kedua."

    module.iter_error_codes = iter_error_codes
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    with pytest.raises(gen_docs.BlockError, match="duplikat"):
        gen_docs.error_codes_table()


def test_error_codes_rejects_blank_iter_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")

    def iter_error_codes():
        yield "", "Tanpa kode."

    module.iter_error_codes = iter_error_codes
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    with pytest.raises(gen_docs.BlockError, match="tanpa kode"):
        gen_docs.error_codes_table()


def test_error_codes_rejects_whitespace_only_iter_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("autooffice.errors")

    def iter_error_codes():
        yield "   ", "Kode berisi spasi."

    module.iter_error_codes = iter_error_codes
    monkeypatch.setattr(gen_docs, "_error_codes_module", lambda: module)

    with pytest.raises(gen_docs.BlockError, match="tanpa kode"):
        gen_docs.error_codes_table()


def test_error_codes_reads_real_registry_when_available() -> None:
    from autooffice import errors

    real = tuple(errors.iter_error_codes())
    registry = gen_docs._error_codes_registry()
    table = gen_docs.error_codes_table()

    assert real
    assert registry == tuple(sorted(real))
    for code, description in real:
        assert f"`{code}`" in table
        assert description in table


@pytest.mark.parametrize(
    "name",
    ("deck-catalog", "baseline-hashes", "cli-surface", "error-codes"),
)
def test_new_block_is_deterministic(name: str, error_registry: ModuleType) -> None:
    block = next(item for item in gen_docs.BLOCKS if item.name == name)

    assert block.table() == block.table()


def _snapshot(root: Path) -> dict[str, bytes]:
    """Isi semua berkas relatif untuk mendeteksi penulisan tak terduga."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def test_print_outputs_block_without_writing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _copy_documents(tmp_path)
    before = _snapshot(root)

    code = gen_docs.main(["--print", "deck-catalog", "--root", str(root)])
    output = capsys.readouterr().out

    assert code == 0
    assert "<!-- generated: deck-catalog -->" in output
    assert "| `cover` |" in output
    assert _snapshot(root) == before


def test_print_unknown_block_is_clear(capsys: pytest.CaptureFixture[str]) -> None:
    code = gen_docs.main(["--print", "tidak-ada"])
    error = capsys.readouterr().err

    assert code == 1
    assert "blok tidak dikenal" in error
    assert "deck-catalog" in error


def test_check_skips_optional_block_without_marker(tmp_path: Path) -> None:
    block = next(item for item in gen_docs.BLOCKS if item.name == "deck-catalog")
    path = tmp_path / str(block.document)
    path.parent.mkdir(parents=True)
    path.write_text("tanpa penanda\n", encoding="utf-8")

    problems = gen_docs.check_documents(tmp_path)

    assert all(problem.block != block.name for problem in problems)


def test_check_accepts_integrated_optional_block(tmp_path: Path) -> None:
    block = next(item for item in gen_docs.BLOCKS if item.name == "deck-catalog")
    path = tmp_path / str(block.document)
    path.parent.mkdir(parents=True)
    path.write_text(f"{gen_docs.render_block(block)}\n", encoding="utf-8")

    problems = gen_docs.check_documents(tmp_path)

    assert all(problem.block != block.name for problem in problems)


def test_check_reports_optional_block_with_marker(tmp_path: Path) -> None:
    block = next(item for item in gen_docs.BLOCKS if item.name == "deck-catalog")
    path = tmp_path / str(block.document)
    path.parent.mkdir(parents=True)
    path.write_text(
        f"<!-- generated: {block.name} -->\n| rusak |\n<!-- /generated -->\n",
        encoding="utf-8",
    )

    problems = gen_docs.check_documents(tmp_path)
    problem = next(item for item in problems if item.block == block.name)

    assert "tidak sinkron" in problem.detail


def test_check_reports_optional_source_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = next(item for item in gen_docs.BLOCKS if item.name == "deck-catalog")
    path = tmp_path / str(block.document)
    path.parent.mkdir(parents=True)
    path.write_text(
        f"<!-- generated: {block.name} -->\n<!-- /generated -->\n",
        encoding="utf-8",
    )

    def raise_source_error() -> None:
        raise gen_docs.BlockError("spec uji hilang")

    monkeypatch.setattr(gen_docs, "_deck_spec", raise_source_error)
    problems = gen_docs.check_documents(tmp_path)
    problem = next(item for item in problems if item.block == block.name)

    assert "spec uji hilang" in problem.detail
