"""Tes kontrak kode mesin DOCX, runner kasus, dan checker konsistensinya."""

import importlib
import pkgutil
from pathlib import Path

from autooffice.docx import contracts as contracts_package
from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant, run_cases
from tools.quality import check_contracts, gate

REPO_ROOT = Path(__file__).resolve().parents[2]


def _repository_contracts() -> tuple[Contract, ...]:
    """Muat semua modul kontrak tanpa daftar jalur kerja manual."""
    names = sorted(
        module.name
        for module in pkgutil.iter_modules(contracts_package.__path__)
        if module.name != "__init__"
    )
    return tuple(
        importlib.import_module(f"{contracts_package.__name__}.{name}").CONTRACT for name in names
    )


def _raise(error: Exception) -> object:
    """Lempar exception untuk kasus error sintetis."""
    raise error


def _synthetic_contract(
    cases: tuple[Case, ...],
    *,
    implemented: bool = True,
) -> Contract:
    """Bangun kontrak kecil untuk menguji runner tanpa menunggu implementasi."""
    return Contract(
        lane="synthetic",
        scope=("src/autooffice/__init__.py",),
        implemented=implemented,
        invariants=(Invariant("synthetic", lambda: None),),
        error_codes=("SYNTHETIC",),
        budget_ms=100,
        cases=cases,
    )


def _has_error_case(contract: Contract) -> bool:
    """True bila kontrak punya kasus exception atau kode error."""
    return any(
        (isinstance(case.expect, type) and issubclass(case.expect, Exception))
        or case.error_code is not None
        for case in contract.cases
    )


def test_run_cases_reports_value_and_error_mismatches() -> None:
    contract = _synthetic_contract(
        (
            Case("value_passes", lambda: 2, 2),
            Case("value_fails", lambda: 1, 2),
            Case("error_passes", lambda: _raise(ValueError("x")), ValueError),
            Case("error_missing", lambda: "ok", LookupError),
            Case("error_wrong_type", lambda: _raise(KeyError("x")), ValueError),
        )
    )

    violations = run_cases(contract)

    assert len(violations) == 3
    assert any("value_fails" in item for item in violations)
    assert any("error_missing" in item for item in violations)
    assert any("error_wrong_type" in item for item in violations)


def test_run_cases_skips_placeholders_before_implementation() -> None:
    contract = _synthetic_contract(
        (Case("would_fail", lambda: 1, 2, "SYNTHETIC"),),
        implemented=False,
    )

    assert run_cases(contract) == []


def test_repository_contracts_have_unique_lanes_and_complete_metadata() -> None:
    contracts = _repository_contracts()
    lanes = tuple(contract.lane for contract in contracts)

    assert contracts
    assert len(lanes) == len(set(lanes))
    for contract in contracts:
        assert contract.lane
        assert contract.scope
        assert contract.invariants
        assert contract.error_codes
        assert len(contract.cases) >= 6
        assert _has_error_case(contract)
        assert contract.budget_ms is None or (
            isinstance(contract.budget_ms, int) and contract.budget_ms > 0
        )


def test_all_repository_contract_cases_pass() -> None:
    contracts = _repository_contracts()

    assert contracts
    assert any(contract.implemented for contract in contracts)
    for contract in contracts:
        assert run_cases(contract) == [], contract.lane


def test_contract_checker_accepts_repository_contracts() -> None:
    result = check_contracts.check(REPO_ROOT)
    loaded = check_contracts.load_contracts(REPO_ROOT)

    assert result.problems == ()
    assert result.contract_count == len(loaded)
    assert result.case_count == sum(len(contract.cases) for contract in loaded)
    deck = [contract for contract in loaded if contract.lane == "deck-v2"]
    docx = [contract for contract in loaded if contract.lane != "deck-v2"]
    assert len(deck) == 4
    assert len({contract.lane for contract in docx}) == len(docx)


def test_contract_checker_rejects_module_without_contract(tmp_path: Path) -> None:
    contracts_dir = tmp_path / "src/autooffice/docx/contracts"
    contracts_dir.mkdir(parents=True)
    (contracts_dir / "__init__.py").write_text("", encoding="utf-8")
    (contracts_dir / "broken.py").write_text("VALUE = 1\n", encoding="utf-8")

    result = check_contracts.check(tmp_path)

    assert result.contract_count == 0
    assert any("CONTRACT" in problem.message for problem in result.problems)


def test_contract_checker_rejects_case_count_mismatch(tmp_path: Path) -> None:
    contracts_dir = tmp_path / "src/autooffice/docx/contracts"
    contracts_dir.mkdir(parents=True)
    (contracts_dir / "__init__.py").write_text("", encoding="utf-8")
    cases = ",\n        ".join(
        [
            'Case("case_1", lambda: None, ValueError, "SYNTHETIC")',
            *(f'Case("case_{index}", lambda: None, None)' for index in range(2, 8)),
        ]
    )
    source = (
        "from autooffice.docx.contracts import Case, Contract, Invariant\n\n"
        "CONTRACT = Contract(\n"
        '    lane="synthetic",\n'
        '    scope=("src/autooffice/__init__.py",),\n'
        "    implemented=False,\n"
        '    invariants=(Invariant("synthetic", lambda: None),),\n'
        '    error_codes=("SYNTHETIC",),\n'
        "    budget_ms=100,\n"
        f"    cases=({cases}),\n"
        ")\n"
    )
    (contracts_dir / "synthetic.py").write_text(source, encoding="utf-8")
    rows = "\n".join(f"| Kasus {index} | Lulus |" for index in range(1, 6))
    document = (
        f"# Kontrak synthetic\n\n## Matriks kasus\n\n| Kasus | Harapan |\n| --- | --- |\n{rows}\n"
    )
    document_path = tmp_path / "docs/dev/lanes/synthetic.md"
    document_path.parent.mkdir(parents=True)
    document_path.write_text(document, encoding="utf-8")

    result = check_contracts.check(tmp_path)

    assert result.contract_count == 1
    assert any("jumlah kasus dokumen" in problem.message for problem in result.problems)


def test_gate_contracts_step_is_blocking() -> None:
    steps = {step.name: step for step in gate.build_steps()}

    assert steps["contracts"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_contracts.py",
    )
    assert steps["contracts"].blocking is True


def test_gate_wires_schema_and_display_checkers_after_contracts() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert names.index("schema-symmetry") == names.index("contracts") + 1
    assert names.index("display-literals") == names.index("schema-symmetry") + 1
    assert names.index("display-literals") < names.index("lane-contracts")
    assert steps["schema-symmetry"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_schema_symmetry.py",
    )
    assert steps["display-literals"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_no_display_literals.py",
    )
    assert steps["schema-symmetry"].blocking is True
    assert steps["display-literals"].blocking is True


def _config_contract(config: tuple[ConfigKey, ...]) -> Contract:
    """Kontrak sintetis dengan kasus bernama tetap untuk uji ConfigKey."""
    return Contract(
        lane="synthetic",
        scope=("src/autooffice/__init__.py",),
        implemented=True,
        invariants=(Invariant("synthetic", lambda: None),),
        error_codes=("SYNTHETIC",),
        budget_ms=100,
        cases=(Case("missing_key_is_rejected", lambda: None, None),),
        config=config,
    )


def test_config_key_path_is_checked_against_schema() -> None:
    contract = _config_contract(
        (ConfigKey("lists", "document.md", "selalu", "missing_key_is_rejected"),)
    )

    problems = check_contracts._validate_config(contract, "synthetic.py")

    assert any("ConfigKey.path tidak ada di schema: lists" in item.message for item in problems)


def test_config_key_known_path_passes() -> None:
    contract = _config_contract(
        (ConfigKey("titles.toc", "document.md", "toc aktif", "missing_key_is_rejected"),)
    )

    assert check_contracts._validate_config(contract, "synthetic.py") == []


def test_config_key_negative_case_must_exist() -> None:
    contract = _config_contract(
        (ConfigKey("titles.toc", "document.md", "toc aktif", "case_tidak_ada"),)
    )

    problems = check_contracts._validate_config(contract, "synthetic.py")

    assert any("negative_case tidak ada di cases" in item.message for item in problems)


def test_literal_without_reason_is_rejected() -> None:
    contract = Contract(
        lane="synthetic",
        scope=("src/autooffice/__init__.py",),
        implemented=True,
        invariants=(Invariant("synthetic", lambda: None),),
        error_codes=("SYNTHETIC",),
        budget_ms=100,
        cases=(Case("case_1", lambda: None, None),),
        literals=("DAFTAR TABEL",),
    )

    problems = check_contracts._validate_literals(contract, "synthetic.py")

    assert any("literal tanpa alasan" in item.message for item in problems)


def test_literal_with_reason_passes() -> None:
    contract = Contract(
        lane="synthetic",
        scope=("src/autooffice/__init__.py",),
        implemented=True,
        invariants=(Invariant("synthetic", lambda: None),),
        error_codes=("SYNTHETIC",),
        budget_ms=100,
        cases=(Case("case_1", lambda: None, None),),
        literals=("DAFTAR TABEL",),
        literal_reasons={"DAFTAR TABEL": "judul fixture kontrak"},
    )

    assert check_contracts._validate_literals(contract, "synthetic.py") == []
