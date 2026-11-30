"""Tes checker kontrak memuat kontrak DOCX dan deck v2."""

import re
from dataclasses import replace
from pathlib import Path

from autooffice.deck.contracts import chart as deck_chart
from autooffice.deck.contracts import schema as deck_schema
from autooffice.deck.contracts import state as deck_state
from autooffice.deck.contracts import template as deck_template
from autooffice.docx.contracts import Invariant, run_cases
from tools.quality import check_contracts

ROOT = Path(__file__).resolve().parents[2]
DECK_LANE = "deck-v2"
DECK_MODULES = (deck_schema, deck_template, deck_chart, deck_state)
DECK_CASE_COUNTS = {
    "DECK-SCHEMA": 29,
    "DECK-TEMPLATE": 8,
    "DECK-CHART": 8,
    "DECK-STATE": 8,
}
CASE_ID_PATTERN = re.compile(r"^(DECK-(?:SCHEMA|TEMPLATE|CHART|STATE)-\d{2}): ")


def _deck_contracts():
    return [
        contract for contract in check_contracts.load_contracts(ROOT) if contract.lane == DECK_LANE
    ]


def test_checker_loads_both_contract_directories() -> None:
    result = check_contracts.check(ROOT)
    contracts = check_contracts.load_contracts(ROOT)
    deck = _deck_contracts()

    assert result.problems == ()
    assert result.contract_count == len(contracts) == 14
    assert result.case_count == sum(len(contract.cases) for contract in contracts) == 143
    assert len(deck) == 4
    docx_lanes = {contract.lane for contract in contracts if contract.lane != DECK_LANE}
    assert len(docx_lanes) == 10


def test_deck_contract_case_counts_are_stable() -> None:
    counts: dict[str, int] = {}
    for contract in _deck_contracts():
        for case in contract.cases:
            match = CASE_ID_PATTERN.match(case.name)
            assert match is not None, case.name
            prefix = match.group(1).rsplit("-", 1)[0]
            counts[prefix] = counts.get(prefix, 0) + 1

    assert counts == DECK_CASE_COUNTS


def test_deck_case_ids_are_unique() -> None:
    names = [case.name for contract in _deck_contracts() for case in contract.cases]
    identifiers = [name.split(":", 1)[0] for name in names]

    assert len(identifiers) == len(set(identifiers))
    assert sum(DECK_CASE_COUNTS.values()) == 53


def test_all_deck_contract_cases_pass() -> None:
    deck = [module.CONTRACT for module in DECK_MODULES]

    assert deck
    for contract in deck:
        assert run_cases(contract) == [], contract.lane


def test_deck_contract_invariants_hold() -> None:
    """Setiap invariant deck benar-benar dipanggil dan bernilai benar."""
    for contract in _deck_contracts():
        for invariant in contract.invariants:
            assert invariant.check() is True, f"{contract.lane}/{invariant.name}"


def test_checker_executes_false_invariant() -> None:
    """Checker contracts menggagalkan invariant yang bernilai salah."""
    broken = replace(
        deck_template.CONTRACT,
        invariants=(Invariant("layout_catalog", lambda: False),),
    )

    problems = check_contracts._validate_invariants(broken, "template.py")

    assert any("invariant gagal: layout_catalog" in problem.message for problem in problems)


def test_deck_lane_counts_match_document_matrix() -> None:
    deck = _deck_contracts()
    lane_cases = sum(len(contract.cases) for contract in deck)
    text = (ROOT / "docs" / "dev" / "lanes" / f"{DECK_LANE}.md").read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.lstrip().startswith("| DECK-")]

    assert len(rows) == lane_cases
