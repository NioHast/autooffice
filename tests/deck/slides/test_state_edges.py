"""Tes edge state Slides deck v2."""

from pathlib import Path

import pytest

from autooffice.deck.errors import DeckError
from autooffice.deck.slides import state as state_module
from autooffice.deck.slides.state import (
    ChartState,
    SlidesState,
    atomic_write_json,
    deck_sha256,
    load_state,
    save_state,
    state_path,
)

HASH = "a" * 64


def _chart(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "tab": "s01.chart1",
        "sheet_id": 1,
        "chart_id": 2,
        "data_sha256": HASH,
    }
    values.update(overrides)
    return values


@pytest.mark.parametrize(
    "overrides",
    [
        {"tab": ""},
        {"tab": "/escape"},
        {"sheet_id": -1},
        {"sheet_id": True},
        {"chart_id": 0},
        {"chart_id": "2"},
        {"data_sha256": "short"},
        {"data_sha256": "g" * 64},
    ],
)
def test_chart_state_rejects_invalid_fields(overrides: dict[str, object]) -> None:
    with pytest.raises(DeckError):
        ChartState(**_chart(**overrides))  # type: ignore[arg-type]


def test_chart_state_from_dict_rejects_shape_unknown_and_missing_fields() -> None:
    with pytest.raises(DeckError, match="objek JSON"):
        ChartState.from_dict([], chart_key="c")
    with pytest.raises(DeckError, match="tidak dikenal"):
        ChartState.from_dict({**_chart(), "extra": 1}, chart_key="c")
    with pytest.raises(DeckError, match="kehilangan field"):
        ChartState.from_dict({"tab": "c"}, chart_key="c")


def test_slides_state_rejects_schema_and_hash() -> None:
    with pytest.raises(DeckError, match="schema"):
        SlidesState(deck_sha256=HASH, schema="other")
    with pytest.raises(DeckError, match="SHA-256"):
        SlidesState(deck_sha256="short")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"presentation_id": "/escape"},
        {"spreadsheet_id": "/absolute"},
    ],
)
def test_slides_state_rejects_absolute_optional_ids(kwargs: dict[str, object]) -> None:
    with pytest.raises(DeckError, match="path absolut"):
        SlidesState(deck_sha256=HASH, **kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "charts",
    [
        {"": ChartState(**_chart())},  # type: ignore[arg-type]
        {"../escape": ChartState(**_chart())},  # type: ignore[arg-type]
        {"c": {"tab": "c"}},  # type: ignore[dict-item]
        {"c": ChartState(**_chart(tab="other"))},  # type: ignore[arg-type]
    ],
)
def test_slides_state_rejects_invalid_chart_map(charts: object) -> None:
    with pytest.raises(DeckError):
        SlidesState(deck_sha256=HASH, charts=charts)  # type: ignore[arg-type]


def test_slides_state_from_dict_rejects_shape_and_fields() -> None:
    valid = {
        "schema": state_module.STATE_SCHEMA,
        "deck_sha256": HASH,
        "presentation_id": None,
        "spreadsheet_id": None,
        "charts": {},
    }

    with pytest.raises(DeckError, match="objek JSON"):
        SlidesState.from_dict([])
    with pytest.raises(DeckError, match="tidak dikenal"):
        SlidesState.from_dict({**valid, "extra": 1})
    with pytest.raises(DeckError, match="kehilangan field"):
        SlidesState.from_dict({"schema": state_module.STATE_SCHEMA})
    with pytest.raises(DeckError, match="charts"):
        SlidesState.from_dict({**valid, "charts": []})
    with pytest.raises(DeckError, match="chart key"):
        SlidesState.from_dict({**valid, "charts": {"": _chart()}})
    with pytest.raises(DeckError, match="path absolut"):
        SlidesState.from_dict({**valid, "charts": {"/escape": _chart()}})


def test_state_path_and_hash_errors(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="stem"):
        state_path(".")
    assert state_path(tmp_path / "deck.yaml").name == "deck.json"
    with pytest.raises(DeckError, match="tidak dapat dibaca"):
        deck_sha256(tmp_path / "missing.yaml")


def test_load_state_reports_missing_and_invalid_json(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="belum ada"):
        load_state(tmp_path / "missing.json")

    invalid = tmp_path / "invalid.json"
    invalid.write_text("{", encoding="utf-8")
    with pytest.raises(DeckError, match="bukan JSON valid"):
        load_state(invalid)


def test_save_state_requires_destination() -> None:
    with pytest.raises(DeckError, match="path tujuan"):
        save_state(SlidesState(deck_sha256=HASH))


def test_atomic_write_json_wraps_directory_and_replace_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    blocking = tmp_path / "blocked"
    blocking.write_text("file", encoding="utf-8")

    with pytest.raises(DeckError, match="Direktori state"):
        atomic_write_json(blocking / "state.json", {"a": 1})

    def fail_replace(*_args: object, **_kwargs: object) -> None:
        raise OSError("gagal ganti")

    monkeypatch.setattr(state_module.os, "replace", fail_replace)
    with pytest.raises(DeckError, match="tidak dapat ditulis"):
        atomic_write_json(tmp_path / "state.json", {"a": 1})
