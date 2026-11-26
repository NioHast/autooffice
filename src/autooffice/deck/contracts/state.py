"""Kontrak state Slides deck v2: field strict, hash, dan path absolut.

State adalah satu-satunya berkas adapter yang menyimpan identitas remote.
Karena itu kontrak menolak field asing, field wajib yang hilang, hash yang
bukan SHA-256, serta nilai atau kunci chart yang berupa path absolut.
"""

from collections.abc import Callable

from autooffice.deck.contracts import Case, Contract, Invariant, expect_deck_error
from autooffice.deck.errors import DECK_SLIDES
from autooffice.deck.slides.errors import SlidesError
from autooffice.deck.slides.state import STATE_SCHEMA, SlidesState

HASH_A = "a" * 64
HASH_B = "b" * 64


def _payload() -> dict[str, object]:
    """Payload state valid dengan satu chart remote."""
    return {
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
                "spec_sha256": HASH_B,
            }
        },
    }


def _chart(payload: dict[str, object]) -> dict[str, object]:
    """Ambil satu chart dari payload state sebagai mapping terpisah."""
    charts = payload["charts"]
    if not isinstance(charts, dict):
        raise AssertionError("charts bukan mapping")
    chart = charts["s06.chart1"]
    if not isinstance(chart, dict):
        raise AssertionError("chart bukan mapping")
    return chart


def _roundtrip() -> bool:
    """State valid bertahan melalui serialisasi dan pembacaan ulang."""
    return SlidesState.from_dict(_payload()).to_dict() == _payload()


def _unknown_field() -> None:
    """Field top-level asing ditolak."""
    payload = _payload()
    payload["token"] = "secret"
    SlidesState.from_dict(payload)


def _missing_field() -> None:
    """Field top-level wajib yang hilang ditolak."""
    payload = _payload()
    del payload["deck_sha256"]
    SlidesState.from_dict(payload)


def _absolute_presentation() -> None:
    """ID presentasi berupa path absolut ditolak."""
    payload = _payload()
    payload["presentation_id"] = "C:\\secret\\presentation"
    SlidesState.from_dict(payload)


def _absolute_chart_key() -> None:
    """Kunci chart berupa path absolut ditolak."""
    payload = _payload()
    payload["charts"] = {"C:\\deck\\s06.chart1": _chart(_payload())}
    SlidesState.from_dict(payload)


def _unknown_chart_field() -> None:
    """Field asing di dalam chart ditolak."""
    payload = _payload()
    _chart(payload)["token"] = "secret"
    SlidesState.from_dict(payload)


def _invalid_hash() -> None:
    """Hash yang bukan SHA-256 heksadesimal ditolak."""
    payload = _payload()
    payload["deck_sha256"] = "abc"
    SlidesState.from_dict(payload)


def _tab_mismatch() -> None:
    """Tab chart wajib sama dengan kunci chart."""
    payload = _payload()
    _chart(payload)["tab"] = "lain"
    SlidesState.from_dict(payload)


def _error_case(
    number: int,
    description: str,
    action: Callable[[], object],
    *,
    message: str,
) -> Case:
    """Bangun kasus error state dengan kode dan pesan yang diperiksa."""

    def given() -> None:
        expect_deck_error(action, DECK_SLIDES, path="$", message=message)

    return Case(f"DECK-STATE-{number:02d}: {description}", given, SlidesError, DECK_SLIDES)


CONTRACT = Contract(
    lane="deck-v2",
    shared_lane=True,
    scope=(
        "src/autooffice/deck/slides/state.py",
        "src/autooffice/deck/slides/errors.py",
        "tests/deck/slides/test_state.py",
    ),
    implemented=True,
    invariants=(
        Invariant(
            "state_schema_is_v1",
            lambda: STATE_SCHEMA == "autooffice.deck-slides-state/v1",
        ),
    ),
    error_codes=(DECK_SLIDES,),
    budget_ms=500,
    cases=(
        Case("DECK-STATE-01: state valid bertahan roundtrip", _roundtrip, True),
        _error_case(2, "field top-level asing ditolak", _unknown_field, message="tidak dikenal"),
        _error_case(3, "field wajib hilang ditolak", _missing_field, message="kehilangan field"),
        _error_case(
            4,
            "path absolut pada presentasi ditolak",
            _absolute_presentation,
            message="path absolut",
        ),
        _error_case(
            5,
            "path absolut pada kunci chart ditolak",
            _absolute_chart_key,
            message="path absolut",
        ),
        _error_case(
            6,
            "field chart asing ditolak",
            _unknown_chart_field,
            message="field tidak dikenal",
        ),
        _error_case(7, "hash bukan SHA-256 ditolak", _invalid_hash, message="SHA-256"),
        _error_case(
            8, "tab chart tidak sama dengan kunci", _tab_mismatch, message="tab wajib sama"
        ),
    ),
)
