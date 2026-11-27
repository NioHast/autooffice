"""Tes registry kode error lintas domain AutoOffice."""

import ast
import re
from pathlib import Path

import pytest

from autooffice import errors as combined
from autooffice.cli import errors as cli_errors
from autooffice.deck import errors as deck_errors
from autooffice.docx import errors as docx_errors

REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = REPO_ROOT / "src"
CODE_PATTERN = re.compile(r"[A-Z][A-Z0-9]*(-[A-Z0-9]+)+")
REGISTRIES = (cli_errors.ERROR_CODES, deck_errors.ERROR_CODES, docx_errors.ERROR_CODES)

# Literal huruf kapital bertanda hubung yang bukan kode error. Daftar ini
# sengaja pendek; tambahkan entri hanya bila literal tersebut memang bukan kode.
NON_ERROR_LITERALS = {
    "UTF-8": "nama encoding karakter",
    "SHA-256": "nama algoritma hash",
}


def _registry_constant_ids(tree: ast.Module) -> set[int]:
    """Kumpulkan id node string di dalam assignment ``ERROR_CODES``."""
    ignored: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
            value = node.value
        else:
            continue
        if value is None:
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "ERROR_CODES" for target in targets
        ):
            continue
        ignored.update(id(child) for child in ast.walk(value))
    return ignored


def _source_literals() -> set[str]:
    """Kumpulkan literal string di ``src`` di luar definisi registry."""
    literals: set[str] = set()
    for path in sorted(SOURCE_ROOT.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        ignored = _registry_constant_ids(tree)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in ignored
            ):
                literals.add(node.value)
    return literals


def _registered_codes() -> set[str]:
    return {code for registry in REGISTRIES for code in registry}


def test_all_source_error_codes_are_registered() -> None:
    literals = _source_literals()
    found = {literal for literal in literals if CODE_PATTERN.fullmatch(literal)}
    registered = _registered_codes()

    assert set(NON_ERROR_LITERALS) <= found
    assert found - set(NON_ERROR_LITERALS) == {
        code for code in registered if CODE_PATTERN.fullmatch(code)
    }
    assert registered <= literals


def test_error_codes_are_unique_across_domains() -> None:
    codes = [code for registry in REGISTRIES for code in registry]

    assert len(codes) == len(set(codes))


def test_error_code_descriptions_are_one_line_sentences() -> None:
    for registry in REGISTRIES:
        for code, meaning in registry.items():
            assert code.strip() == code
            assert meaning.strip() == meaning
            assert meaning
            assert "\n" not in meaning
            assert meaning.endswith(".")


def test_domain_iter_helpers_match_registries() -> None:
    assert dict(cli_errors.iter_error_codes()) == cli_errors.ERROR_CODES
    assert dict(deck_errors.iter_error_codes()) == deck_errors.ERROR_CODES
    assert dict(docx_errors.iter_error_codes()) == docx_errors.ERROR_CODES


def test_combined_iter_error_codes_covers_all_domains() -> None:
    expected = {code: meaning for registry in REGISTRIES for code, meaning in registry.items()}

    assert dict(combined.iter_error_codes()) == expected


def test_combined_iter_error_codes_filters_domain() -> None:
    assert dict(combined.iter_error_codes("deck")) == deck_errors.ERROR_CODES


def test_combined_iter_error_codes_rejects_unknown_domain() -> None:
    with pytest.raises(ValueError, match="domain error tidak dikenal"):
        list(combined.iter_error_codes("unknown"))
