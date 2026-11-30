"""Kontrak schema deck v2: field lama, layout, chart, tabel, image, dan math.

Setiap kasus negatif memeriksa kode error sekaligus path field yang dilaporkan
validator. Kasus sengaja berupa subset terkurasi: aturan yang sama juga diuji
lebih rinci oleh suite pytest, tetapi kontrak ini menjadi invarian yang harus
tetap benar saat gate dijalankan.
"""

from collections.abc import Callable
from dataclasses import replace
from types import MappingProxyType

from autooffice.deck.config.schema import LAYOUT_NAMES, LAYOUT_RULES, validate_deck
from autooffice.deck.contracts import (
    Case,
    Contract,
    Invariant,
    chart_payload,
    deck_payload,
    expect_deck_error,
    slide_payload,
)
from autooffice.deck.errors import DECK_SCHEMA, DECK_UNKNOWN_KEY, DeckError
from autooffice.deck.template.spec import Spec, default_spec

SCHEMA = DECK_SCHEMA
UNKNOWN = DECK_UNKNOWN_KEY


def _content(**extra: object) -> dict[str, object]:
    """Payload slide content minimal dengan field tambahan."""
    slide = slide_payload("content")
    slide["title"] = "Isi"
    slide["points"] = ["Satu"]
    slide.update(extra)
    return deck_payload([slide])


def _chart(payload: dict[str, object]) -> dict[str, object]:
    """Payload slide chart dengan isi chart yang diberikan."""
    return deck_payload([slide_payload("chart", title="Grafik", chart1=payload)])


def _table(payload: dict[str, object]) -> dict[str, object]:
    """Payload slide table dengan isi tabel yang diberikan."""
    return deck_payload([slide_payload("table", title="Tabel", table1=payload)])


def _image(payload: dict[str, object]) -> dict[str, object]:
    """Payload slide image-full dengan isi gambar yang diberikan."""
    return deck_payload([slide_payload("image-full", title="Gambar", image1=payload)])


def _kpi(payload: dict[str, object]) -> dict[str, object]:
    """Payload slide kpi dengan satu metric yang diberikan."""
    return deck_payload([slide_payload("kpi", title="KPI", kpi1=payload)])


def _toc_deck(**fields: object) -> dict[str, object]:
    """Payload slide toc dengan grup yang diberikan."""
    slide = slide_payload("toc", title="Daftar Isi")
    slide.update(fields)
    return deck_payload([slide])


def _list_deck(**fields: object) -> dict[str, object]:
    """Payload slide list dengan isi yang diberikan."""
    slide = slide_payload("list", title="Daftar Butir")
    slide.update(fields)
    return deck_payload([slide])


def _spec_with_body_kind(kind: str) -> Spec:
    """Spec bawaan dengan area body berubah menjadi kind yang diuji."""
    base = default_spec()
    slots = dict(base.slots)
    slots["body"] = replace(base.slots["body"], kind=kind, kinds=(kind,))
    return Spec(
        version=base.version,
        columns=base.columns,
        layouts=base.layouts,
        slots=MappingProxyType(slots),
    )


def _prose_body(body: object) -> dict[str, object]:
    """Payload slide prose dengan body yang diberikan."""
    return deck_payload(
        [slide_payload("prose", title="Prosa", body=body)],
    )


def _valid(action: Callable[[], object]) -> bool:
    """True bila aksi selesai tanpa error."""
    action()
    return True


def _error_case(
    number: int,
    description: str,
    action: Callable[[], object],
    code: str,
    path: str,
) -> Case:
    """Bangun kasus error yang memeriksa kode dan path field."""

    def given() -> None:
        expect_deck_error(action, code, path=path)

    return Case(f"DECK-SCHEMA-{number:02d}: {description}", given, DeckError, code)


def _one_value_series() -> tuple[tuple[str, tuple[float, ...]], ...]:
    """Satu seri dengan nilai lebih sedikit daripada kategori."""
    return (("A", (1.0,)),)


def _five_series() -> tuple[tuple[str, tuple[float, ...]], ...]:
    """Lima seri untuk menguji batas maksimum seri chart."""
    return tuple((f"S{index}", (1.0, 2.0)) for index in range(5))


def _thirteen_columns() -> list[str]:
    """Tiga belas kolom untuk menguji batas maksimum kolom tabel."""
    return [f"c{index}" for index in range(13)]


def _thirty_one_rows() -> list[object]:
    """Tiga puluh satu baris tabel dengan dua sel per baris."""
    return [["a", "b"] for _ in range(31)]


def _layout_catalog_is_complete() -> bool:
    """Katalog layout schema memuat seluruh nama sesuai urutan template."""
    return tuple(LAYOUT_RULES) == LAYOUT_NAMES


def _legacy_block_field(field: str) -> dict[str, object]:
    """Payload content dengan satu field blok lama."""
    return _content(**{field: []})


def _unknown_root_key() -> None:
    """Kunci root di luar kontrak ditolak."""
    payload = _content()
    payload["defaults"] = {}
    validate_deck(payload)


def _chart_series_bound() -> None:
    """Chart bar dengan lima seri ditolak."""
    validate_deck(_chart(chart_payload(series=_five_series())))


def _chart_value_count() -> None:
    """Jumlah nilai seri wajib sama dengan jumlah kategori."""
    validate_deck(_chart(chart_payload(series=_one_value_series())))


def _table_ragged_row() -> None:
    """Baris tabel yang jumlah selnya berbeda dari kolom ditolak."""
    validate_deck(_table({"columns": ["A", "B"], "rows": [["a", "b"], ["c"]]}))


def _diagram_kind_rejected() -> None:
    """Kind diagram lama ditolak dengan arahan pengganti image."""
    expect_deck_error(
        lambda: validate_deck(
            _image({"kind": "diagram", "source": "assets/foto.png", "alt": "Foto"})
        ),
        SCHEMA,
        path="slides[0].image1.kind",
        message="image",
    )


def _math_display_unpaired() -> None:
    """Dolar display yang tidak berpasangan ditolak."""
    validate_deck(deck_payload([slide_payload("prose", title="Prosa", body="$$x")]))


CONTRACT = Contract(
    lane="deck-v2",
    shared_lane=True,
    scope=(
        "src/autooffice/deck/config/schema.py",
        "src/autooffice/deck/model/ir.py",
        "tests/deck/test_schema.py",
    ),
    implemented=True,
    invariants=(Invariant("layout_catalog_is_complete", _layout_catalog_is_complete),),
    error_codes=(SCHEMA, UNKNOWN),
    budget_ms=500,
    cases=(
        _error_case(
            1,
            "kunci root asing ditolak",
            _unknown_root_key,
            UNKNOWN,
            "defaults",
        ),
        _error_case(
            2,
            "field blocks lama ditolak",
            lambda: validate_deck(_legacy_block_field("blocks")),
            UNKNOWN,
            "slides[0].blocks",
        ),
        _error_case(
            3,
            "field type lama ditolak",
            lambda: validate_deck(_legacy_block_field("type")),
            UNKNOWN,
            "slides[0].type",
        ),
        _error_case(
            4,
            "field span lama ditolak",
            lambda: validate_deck(_legacy_block_field("span")),
            UNKNOWN,
            "slides[0].span",
        ),
        _error_case(
            5,
            "field code lama ditolak",
            lambda: validate_deck(_legacy_block_field("code")),
            UNKNOWN,
            "slides[0].code",
        ),
        _error_case(
            6,
            "field image lama ditolak",
            lambda: validate_deck(_legacy_block_field("image")),
            UNKNOWN,
            "slides[0].image",
        ),
        _error_case(
            7,
            "layout tidak dikenal ditolak",
            lambda: validate_deck(deck_payload([slide_payload("hero", title="Judul")])),
            SCHEMA,
            "slides[0].layout",
        ),
        _error_case(
            8,
            "ID slide salah ditolak",
            lambda: validate_deck(
                deck_payload(
                    [slide_payload("content", slide_id="s1", title="Isi", points=["Satu"])]
                )
            ),
            SCHEMA,
            "slides[0].id",
        ),
        _error_case(
            9,
            "jumlah seri chart melebihi batas",
            _chart_series_bound,
            SCHEMA,
            "slides[0].chart1.series",
        ),
        _error_case(
            10,
            "kategori chart kurang dari dua",
            lambda: validate_deck(
                _chart(chart_payload(categories=("Jan",), series=(("A", (1.0,)),)))
            ),
            SCHEMA,
            "slides[0].chart1.categories",
        ),
        _error_case(
            11,
            "jumlah nilai chart tidak sama dengan kategori",
            _chart_value_count,
            SCHEMA,
            "slides[0].chart1.series[0].values",
        ),
        _error_case(
            12,
            "baris tabel tidak persegi",
            _table_ragged_row,
            SCHEMA,
            "slides[0].table1.rows[1]",
        ),
        _error_case(
            13,
            "kolom tabel melebihi batas",
            lambda: validate_deck(
                _table({"columns": _thirteen_columns(), "rows": [_thirteen_columns()]})
            ),
            SCHEMA,
            "slides[0].table1.columns",
        ),
        _error_case(
            14,
            "baris tabel melebihi batas",
            lambda: validate_deck(_table({"columns": ["A", "B"], "rows": _thirty_one_rows()})),
            SCHEMA,
            "slides[0].table1.rows",
        ),
        _error_case(
            15,
            "path gambar absolut ditolak",
            lambda: validate_deck(_image({"source": "/tmp/foto.png", "alt": "Foto"})),
            SCHEMA,
            "slides[0].image1.source",
        ),
        _error_case(
            16,
            "alt gambar kosong ditolak",
            lambda: validate_deck(_image({"source": "assets/foto.png", "alt": ""})),
            SCHEMA,
            "slides[0].image1.alt",
        ),
        _error_case(
            17,
            "status metric tidak dikenal ditolak",
            lambda: validate_deck(_kpi({"value": "1", "label": "Satu", "status": "naik"})),
            SCHEMA,
            "slides[0].kpi1.status",
        ),
        Case(
            "DECK-SCHEMA-18: kind diagram ditolak dengan arahan image",
            _diagram_kind_rejected,
            DeckError,
            SCHEMA,
        ),
        _error_case(
            19,
            "dolar inline tidak berpasangan ditolak",
            lambda: validate_deck(_content(points=["Harga $5"])),
            SCHEMA,
            "slides[0].points[0]",
        ),
        _error_case(
            20,
            "dolar display tidak berpasangan ditolak",
            _math_display_unpaired,
            SCHEMA,
            "slides[0].body",
        ),
        Case(
            "DECK-SCHEMA-21: blok code diterima area body",
            lambda: _valid(
                lambda: validate_deck(_prose_body({"kind": "code", "text": "print('halo')"}))
            ),
            True,
        ),
        Case(
            "DECK-SCHEMA-22: blok quote diterima area body",
            lambda: _valid(
                lambda: validate_deck(_prose_body({"text": "Kutipan uji", "source": "Wawancara"}))
            ),
            True,
        ),
        _error_case(
            23,
            "teks code kosong ditolak",
            lambda: validate_deck(
                _prose_body({"kind": "code", "text": ""}),
                spec=_spec_with_body_kind("code"),
            ),
            SCHEMA,
            "slides[0].body.text",
        ),
        _error_case(
            24,
            "ukuran tabel asing ditolak",
            lambda: validate_deck(_table({"columns": ["A"], "rows": [["a"]], "size": "xl"})),
            SCHEMA,
            "slides[0].table1.size",
        ),
        _error_case(
            25,
            "grup toc lebih dari lima label ditolak",
            lambda: validate_deck(_toc_deck(group1=[f"Butir {index}" for index in range(6)])),
            SCHEMA,
            "slides[0].group1",
        ),
        _error_case(
            26,
            "layout list tanpa items ditolak",
            lambda: validate_deck(_list_deck(items=[])),
            SCHEMA,
            "slides[0].items",
        ),
        _error_case(
            27,
            "layout list lebih dari tujuh items ditolak",
            lambda: validate_deck(_list_deck(items=[f"Butir {index}" for index in range(8)])),
            SCHEMA,
            "slides[0].items",
        ),
        _error_case(
            28,
            "kunci items pada toc ditolak",
            lambda: validate_deck(_toc_deck(group1=["Satu"], items=["Salah"])),
            UNKNOWN,
            "slides[0].items",
        ),
        _error_case(
            29,
            "kunci group pada list ditolak",
            lambda: validate_deck(_list_deck(items=["Satu"], group1=["Salah"])),
            UNKNOWN,
            "slides[0].group1",
        ),
    ),
)
