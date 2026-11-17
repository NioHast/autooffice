"""Tes kontrak kode mesin DOCX, runner kasus, dan checker konsistensinya."""

from pathlib import Path

from autooffice.docx_next.contracts import Case, Contract, Invariant, run_cases
from autooffice.docx_next.contracts import cli as cli_contract
from autooffice.docx_next.contracts import manifest as manifest_contract
from autooffice.docx_next.contracts import package as package_contract
from autooffice.docx_next.contracts import reference as reference_contract
from autooffice.docx_next.contracts import skeleton as skeleton_contract
from tools.quality import check_contracts, gate

REPO_ROOT = Path(__file__).resolve().parents[2]

CONTRACTS = (
    skeleton_contract.CONTRACT,
    package_contract.CONTRACT,
    cli_contract.CONTRACT,
    reference_contract.CONTRACT,
    manifest_contract.CONTRACT,
)

EXPECTED = {
    "1.1-filter-skeleton": (
        {"stdout_json_only", "no_filesystem", "deterministic"},
        100,
        True,
    ),
    "1.2-package-layer": ({"roundtrip_stable", "atomic_write"}, 200, True),
    "1.3-cli-engine": ({"no_unknown_flag_silent"}, None, False),
    "1.4-reference-final": ({"rebuild_identical", "drift_detected"}, 500, True),
    "1.5-manifest": ({"schema_stable", "hash_matches"}, None, False),
}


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


def test_five_contracts_are_declared_with_required_metadata() -> None:
    assert {contract.lane for contract in CONTRACTS} == set(EXPECTED)
    for contract in CONTRACTS:
        names, budget, implemented = EXPECTED[contract.lane]
        assert contract.implemented is implemented
        assert contract.scope
        assert {invariant.name for invariant in contract.invariants} == names
        assert contract.budget_ms == budget
        assert contract.error_codes
        assert len(contract.cases) == 7
        assert _has_error_case(contract)


def test_reference_contract_has_real_cases() -> None:
    contract = reference_contract.CONTRACT

    assert contract.implemented is True
    assert run_cases(contract) == []


def test_contract_checker_accepts_repository_contracts() -> None:
    result = check_contracts.check(REPO_ROOT)
    loaded = check_contracts.load_contracts(REPO_ROOT)

    assert result.problems == ()
    assert result.contract_count == len(CONTRACTS)
    assert result.case_count == sum(len(contract.cases) for contract in CONTRACTS)
    assert {contract.lane for contract in loaded} == set(EXPECTED)


def test_contract_checker_rejects_module_without_contract(tmp_path: Path) -> None:
    contracts_dir = tmp_path / "src/autooffice/docx_next/contracts"
    contracts_dir.mkdir(parents=True)
    (contracts_dir / "__init__.py").write_text("", encoding="utf-8")
    (contracts_dir / "broken.py").write_text("VALUE = 1\n", encoding="utf-8")

    result = check_contracts.check(tmp_path)

    assert result.contract_count == 0
    assert any("CONTRACT" in problem.message for problem in result.problems)


def test_contract_checker_rejects_case_count_mismatch(tmp_path: Path) -> None:
    contracts_dir = tmp_path / "src/autooffice/docx_next/contracts"
    contracts_dir.mkdir(parents=True)
    (contracts_dir / "__init__.py").write_text("", encoding="utf-8")
    cases = ",\n        ".join(
        [
            'Case("case_1", lambda: None, ValueError, "SYNTHETIC")',
            *(f'Case("case_{index}", lambda: None, None)' for index in range(2, 8)),
        ]
    )
    source = (
        "from autooffice.docx_next.contracts import Case, Contract, Invariant\n\n"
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
