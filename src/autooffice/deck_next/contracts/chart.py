"""Kontrak batas chart deck v2: bar, line, dan donut.

Kasus menetapkan batas seri dan kategori yang harus sama antara validator YAML
dan adapter chart. Kontrak ini tidak menggantikan suite pytest; ia menjaga
batas paling berisiko tetap terkunci saat gate berjalan.
"""

from collections.abc import Callable

from autooffice.deck_next.config.schema import CHART_KINDS, validate_deck
from autooffice.deck_next.contracts import (
    Case,
    Contract,
    Invariant,
    chart_payload,
    deck_payload,
    expect_deck_error,
    slide_payload,
)
from autooffice.deck_next.errors import DECK_SCHEMA, DeckError

SCHEMA = DECK_SCHEMA
Series = tuple[tuple[str, tuple[float, ...]], ...]


def _deck(
    kind: str,
    *,
    categories: tuple[str, ...] = ("A", "B"),
    series: Series = (("A", (1.0, 2.0)),),
) -> dict[str, object]:
    """Payload deck satu slide chart dengan batas yang diberikan."""
    return deck_payload(
        [
            slide_payload(
                "chart",
                title="Grafik",
                chart1=chart_payload(kind=kind, categories=categories, series=series),
            )
        ]
    )


def _series(count: int, values: tuple[float, ...]) -> Series:
    """Bangun sejumlah seri dengan panjang nilai tetap."""
    return tuple((f"S{index}", values) for index in range(count))


def _valid(action: Callable[[], object]) -> bool:
    """True bila validasi deck selesai tanpa error."""
    action()
    return True


def _error_case(
    number: int,
    description: str,
    action: Callable[[], object],
    path: str,
) -> Case:
    """Bangun kasus error chart dengan kode dan path field tetap."""

    def given() -> None:
        expect_deck_error(action, SCHEMA, path=path)

    return Case(f"DECK-CHART-{number:02d}: {description}", given, DeckError, SCHEMA)


CONTRACT = Contract(
    lane="deck-v2",
    shared_lane=True,
    scope=(
        "src/autooffice/deck_next/config/schema.py",
        "src/autooffice/deck_next/slides/charts.py",
        "tests/deck_next/test_schema.py",
    ),
    implemented=True,
    invariants=(Invariant("three_chart_kinds", lambda: CHART_KINDS == ("bar", "line", "donut")),),
    error_codes=(SCHEMA,),
    budget_ms=500,
    cases=(
        Case(
            "DECK-CHART-01: bar menerima empat seri",
            lambda: _valid(
                lambda: validate_deck(
                    _deck("bar", categories=("A", "B"), series=_series(4, (1.0, 2.0)))
                )
            ),
            True,
        ),
        _error_case(
            2,
            "bar menolak lima seri",
            lambda: validate_deck(
                _deck("bar", categories=("A", "B"), series=_series(5, (1.0, 2.0)))
            ),
            "slides[0].chart1.series",
        ),
        Case(
            "DECK-CHART-03: line menerima satu seri",
            lambda: _valid(
                lambda: validate_deck(
                    _deck("line", categories=("A", "B"), series=(("A", (1.0, 2.0)),))
                )
            ),
            True,
        ),
        _error_case(
            4,
            "line menolak lima seri",
            lambda: validate_deck(
                _deck("line", categories=("A", "B"), series=_series(5, (1.0, 2.0)))
            ),
            "slides[0].chart1.series",
        ),
        Case(
            "DECK-CHART-05: donut menerima empat kategori satu seri",
            lambda: _valid(
                lambda: validate_deck(
                    _deck(
                        "donut",
                        categories=("A", "B", "C", "D"),
                        series=(("A", (1.0, 2.0, 3.0, 4.0)),),
                    )
                )
            ),
            True,
        ),
        _error_case(
            6,
            "donut menolak lima kategori",
            lambda: validate_deck(
                _deck(
                    "donut",
                    categories=("A", "B", "C", "D", "E"),
                    series=(("A", (1.0, 2.0, 3.0, 4.0, 5.0)),),
                )
            ),
            "slides[0].chart1.categories",
        ),
        _error_case(
            7,
            "donut menolak dua seri",
            lambda: validate_deck(
                _deck(
                    "donut",
                    categories=("A", "B"),
                    series=_series(2, (1.0, 2.0)),
                )
            ),
            "slides[0].chart1.series",
        ),
        _error_case(
            8,
            "bar menolak nilai tidak sepanjang kategori",
            lambda: validate_deck(_deck("bar", categories=("A", "B"), series=(("A", (1.0,)),))),
            "slides[0].chart1.series[0].values",
        ),
    ),
)
