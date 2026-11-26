"""Tes state JSON strict dan atomik adapter Slides."""

import json
import os
from pathlib import Path

import pytest

import autooffice.deck.slides.state as state_module
from autooffice.deck.errors import DECK_SLIDES, DeckError
from autooffice.deck.slides.state import (
    STATE_SCHEMA,
    ChartState,
    SlidesState,
    load_state,
    save_state,
)

HASH_A = "a" * 64
HASH_B = "b" * 64


def _state(path: Path | None = None) -> SlidesState:
    return SlidesState(
        deck_sha256=HASH_A,
        presentation_id="presentation-1",
        spreadsheet_id="spreadsheet-1",
        charts={
            "s06.chart1": ChartState(
                tab="s06.chart1",
                sheet_id=1,
                chart_id=2,
                data_sha256=HASH_B,
            )
        },
        path=path,
    )


def test_state_roundtrip_has_exact_schema(tmp_path: Path) -> None:
    state_file = tmp_path / "state.json"

    save_state(_state(), state_file)
    loaded = load_state(state_file)

    assert loaded == _state(state_file)
    assert loaded.to_dict() == {
        "schema": STATE_SCHEMA,
        "deck_sha256": HASH_A,
        "presentation_id": "presentation-1",
        "spreadsheet_id": "spreadsheet-1",
        "charts": {
            "s06.chart1": {
                "tab": "s06.chart1",
                "sheet_id": 1,
                "chart_id": 2,
                "data_sha256": HASH_B,
                "spec_sha256": None,
            }
        },
    }
    raw = json.loads(state_file.read_text(encoding="utf-8"))
    assert list(raw) == [
        "schema",
        "deck_sha256",
        "presentation_id",
        "spreadsheet_id",
        "charts",
    ]


def test_state_reads_legacy_chart_without_spec_hash() -> None:
    payload = _state().to_dict()
    del payload["charts"]["s06.chart1"]["spec_sha256"]

    loaded = SlidesState.from_dict(payload)

    assert loaded.charts["s06.chart1"].spec_sha256 is None


def test_state_rejects_invalid_spec_hash() -> None:
    payload = _state().to_dict()
    payload["charts"]["s06.chart1"]["spec_sha256"] = "short"

    with pytest.raises(DeckError) as caught:
        SlidesState.from_dict(payload)

    assert "spec_sha256" in caught.value.message


def test_state_rejects_unknown_field() -> None:
    payload = _state().to_dict()
    payload["token"] = "secret"

    with pytest.raises(DeckError) as caught:
        SlidesState.from_dict(payload)

    assert caught.value.code == DECK_SLIDES
    assert "tidak dikenal" in caught.value.message


def test_state_rejects_wrong_chart_type() -> None:
    payload = _state().to_dict()
    payload["charts"]["s06.chart1"]["sheet_id"] = "1"

    with pytest.raises(DeckError) as caught:
        SlidesState.from_dict(payload)

    assert caught.value.code == DECK_SLIDES
    assert "integer" in caught.value.message


def test_state_rejects_absolute_path_values() -> None:
    payload = _state().to_dict()
    payload["presentation_id"] = "C:\\secret\\presentation"

    with pytest.raises(DeckError) as caught:
        SlidesState.from_dict(payload)

    assert caught.value.code == DECK_SLIDES
    assert "path absolut" in caught.value.message


def test_atomic_write_keeps_previous_file_on_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_file = tmp_path / "state.json"
    save_state(_state(), state_file)
    before = state_file.read_bytes()

    def fail_replace(source: object, destination: object) -> None:
        raise OSError("disk penuh")

    monkeypatch.setattr(state_module.os, "replace", fail_replace)
    with pytest.raises(DeckError) as caught:
        save_state(_state(path=state_file), state_file)

    assert caught.value.code == DECK_SLIDES
    assert state_file.read_bytes() == before
    assert not list(tmp_path.glob("*.tmp"))


def test_state_never_writes_token(tmp_path: Path) -> None:
    state_file = tmp_path / "state.json"
    save_state(_state(), state_file)
    text = state_file.read_text(encoding="utf-8")

    assert "token" not in text.lower()
    assert "secret" not in text.lower()
    assert os.fspath(state_file) not in text
