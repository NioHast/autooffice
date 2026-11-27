"""Tes pendaftaran langkah gate yang memeriksa figures tanpa render."""

from tools.quality import gate


def test_gate_registers_figures_check_between_removed_features_and_deck_template() -> None:
    steps = {step.name: step for step in gate.build_steps()}
    names = gate.step_names()

    assert steps["figures-check"].command == (
        "uv",
        "run",
        "python",
        "tools/quality/check_figures.py",
    )
    assert steps["figures-check"].description == (
        "Pemeriksa hash source/output figures tanpa render"
    )
    assert steps["figures-check"].blocking is True
    assert names.index("removed-features") < names.index("figures-check")
    assert names.index("figures-check") < names.index("deck-template")
