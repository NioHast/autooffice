"""Tipe kontrak deck v2 dan fixture bersama untuk kasus kontrak.

Tipe ``Case``, ``Contract``, dan ``Invariant`` dipakai ulang dari paket
kontrak DOCX agar kedua domain memakai runner dan checker yang sama. Helper di
modul ini hanya membangun payload YAML kecil dan memeriksa kode error beserta
path field, sehingga setiap kasus kontrak tetap ringkas.
"""

from collections.abc import Callable, Mapping

from autooffice.deck.config.schema import SCHEMA_ID
from autooffice.deck.errors import DeckError
from autooffice.docx.contracts import Case, Contract, Invariant

__all__ = [
    "Case",
    "Contract",
    "Invariant",
    "chart_payload",
    "deck_payload",
    "expect_deck_error",
    "slide_payload",
]


def deck_payload(
    slides: list[dict[str, object]],
    *,
    theme: str = "indigo",
    meta: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Bangun payload deck minimal yang dapat divalidasi tanpa berkas."""
    return {
        "schema": SCHEMA_ID,
        "meta": dict(meta or {"title": "Laporan", "author": "Penulis"}),
        "theme": {"name": theme},
        "slides": slides,
    }


def slide_payload(
    layout: str,
    *,
    slide_id: str = "s01",
    **fields: object,
) -> dict[str, object]:
    """Bangun satu slide dengan field slot sesuai layout."""
    payload: dict[str, object] = {"id": slide_id, "layout": layout}
    if layout != "cover":
        payload["kicker"] = "KONTEKS"
    payload.update(fields)
    return payload


def chart_payload(
    *,
    kind: str = "bar",
    categories: tuple[str, ...] = ("Jan", "Feb"),
    series: tuple[tuple[str, tuple[float, ...]], ...] = (("A", (1.0, 2.0)),),
    **extra: object,
) -> dict[str, object]:
    """Bangun payload chart native untuk kasus batas seri dan kategori."""
    payload: dict[str, object] = {
        "kind": kind,
        "alt": "Grafik tren",
        "categories": list(categories),
        "series": [{"name": name, "values": list(values)} for name, values in series],
    }
    payload.update(extra)
    return payload


def expect_deck_error(
    action: Callable[[], object],
    code: str,
    *,
    path: str = "$",
    message: str | None = None,
) -> None:
    """Pastikan ``action`` gagal dengan kode, path, dan pesan yang diminta.

    Error yang cocok dilempar ulang agar runner kontrak tetap melihat tipe
    exception yang diharapkan. Ketidakcocokan kode atau path menghasilkan
    ``AssertionError`` sehingga kasus kontrak gagal.
    """
    try:
        action()
    except DeckError as error:
        if error.code != code:
            raise AssertionError(
                f"kode error {error.code!r}, diharapkan {code!r}: {error}"
            ) from error
        if error.path != path:
            raise AssertionError(
                f"path error {error.path!r}, diharapkan {path!r}: {error}"
            ) from error
        if message is not None and message not in error.message:
            raise AssertionError(
                f"pesan error tidak memuat {message!r}: {error.message}"
            ) from error
        raise
    raise AssertionError("aksi tidak melempar DeckError")
