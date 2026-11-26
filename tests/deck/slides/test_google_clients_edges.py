"""Tes edge adapter Google deck v2 tanpa panggilan jaringan."""

from pathlib import Path

import pytest

from autooffice.deck.errors import DeckError
from autooffice.deck.slides import google_clients
from autooffice.deck.slides.google_clients import (
    GoogleSheetsClient,
    GoogleSlidesClient,
    _cached_slide_id,
    _first_reply,
    _mapping,
    _require_identifier,
    _slide_id_at,
    _slide_id_for_shape,
    _validated_page_index,
    _validated_pptx,
)


def test_sheets_client_rejects_blank_spreadsheet_title() -> None:
    client = GoogleSheetsClient(object())

    with pytest.raises(DeckError, match="judul"):
        client.create_spreadsheet(" ")


def test_sheets_client_rejects_blank_sheet_title_and_identifier() -> None:
    client = GoogleSheetsClient(object())

    with pytest.raises(DeckError, match="judul"):
        client.add_sheet("spreadsheet-1", " ")
    with pytest.raises(DeckError, match="spreadsheetId"):
        client.add_sheet(" ", "Sheet")


def test_sheets_client_rejects_invalid_values_arguments() -> None:
    client = GoogleSheetsClient(object())

    with pytest.raises(DeckError, match="spreadsheetId"):
        client.update_values(" ", "A1:B2", [["a"]])
    with pytest.raises(DeckError, match="range A1"):
        client.update_values("spreadsheet-1", " ", [["a"]])
    with pytest.raises(DeckError, match="matriks"):
        client.update_values("spreadsheet-1", "A1", [])
    with pytest.raises(DeckError, match="matriks"):
        client.update_values("spreadsheet-1", "A1", [[]])


def test_sheets_client_rejects_invalid_chart_arguments() -> None:
    client = GoogleSheetsClient(object())

    with pytest.raises(DeckError, match="spreadsheetId"):
        client.add_chart(" ", 1, {"a": 1})
    with pytest.raises(DeckError, match="sheetId"):
        client.add_chart("spreadsheet-1", -1, {"a": 1})
    with pytest.raises(DeckError, match="sheetId"):
        client.add_chart("spreadsheet-1", True, {"a": 1})
    with pytest.raises(DeckError, match="spec"):
        client.add_chart("spreadsheet-1", 1, {})


def test_sheets_client_rejects_invalid_update_chart_arguments() -> None:
    client = GoogleSheetsClient(object())

    with pytest.raises(DeckError, match="spreadsheetId"):
        client.update_chart(" ", 1, {"a": 1})
    with pytest.raises(DeckError, match="chartId"):
        client.update_chart("spreadsheet-1", 0, {"a": 1})
    with pytest.raises(DeckError, match="chartId"):
        client.update_chart("spreadsheet-1", True, {"a": 1})
    with pytest.raises(DeckError, match="spec"):
        client.update_chart("spreadsheet-1", 1, {})


@pytest.mark.parametrize("suffix", [".txt", ".pptx.txt", ""])
def test_validated_pptx_rejects_non_pptx_suffix(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"deck{suffix}"
    path.write_bytes(b"x")

    with pytest.raises(DeckError, match=r"\.pptx"):
        _validated_pptx(path)


def test_validated_pptx_rejects_missing_and_empty(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak menemukan"):
        _validated_pptx(tmp_path / "missing.pptx")
    empty = tmp_path / "empty.pptx"
    empty.write_bytes(b"")
    with pytest.raises(DeckError, match="kosong"):
        _validated_pptx(empty)


def test_mapping_and_reply_helpers_reject_non_json() -> None:
    with pytest.raises(DeckError, match="objek JSON"):
        _mapping([], operation="Uji")
    with pytest.raises(DeckError, match="reply"):
        _first_reply({"replies": []}, operation="Uji")
    with pytest.raises(DeckError, match="reply"):
        _first_reply({"replies": [1]}, operation="Uji")


def test_require_identifier_rejects_blank() -> None:
    with pytest.raises(DeckError, match="non-kosong"):
        _require_identifier(" ", field="sheetId", operation="Uji")


@pytest.mark.parametrize("value", [True, "1", 1.5])
def test_validated_page_index_rejects_non_integer(value: object) -> None:
    with pytest.raises(DeckError, match="page_index"):
        _validated_page_index(value, "Uji")  # type: ignore[arg-type]


def test_validated_page_index_accepts_none_and_integer() -> None:
    assert _validated_page_index(None, "Uji") is None
    assert _validated_page_index(2, "Uji") == 2


def test_cached_slide_id_handles_missing_and_out_of_range() -> None:
    assert _cached_slide_id(None, 0) is None
    assert _cached_slide_id(("s1",), None) is None
    assert _cached_slide_id(("s1",), 2) is None
    assert _cached_slide_id(("s1",), 0) == "s1"


def test_slide_id_at_rejects_range_and_shape() -> None:
    with pytest.raises(DeckError, match="di luar rentang"):
        _slide_id_at([], 0, "Uji")
    with pytest.raises(DeckError, match="bukan objek JSON"):
        _slide_id_at([1], 0, "Uji")
    with pytest.raises(DeckError, match="objectId"):
        _slide_id_at([{}], 0, "Uji")
    assert _slide_id_at([{"objectId": "s1"}], 0, "Uji") == "s1"


def test_slide_id_for_shape_skips_invalid_entries_and_reports_missing() -> None:
    raw = [
        1,
        {"objectId": "s1"},
        {"objectId": "s2", "pageElements": 1},
        {"objectId": "s3", "pageElements": [1, {"objectId": "other"}]},
    ]

    with pytest.raises(DeckError, match="tidak ditemukan"):
        _slide_id_for_shape(raw, "shape-1", "Uji")
    assert (
        _slide_id_for_shape([{"objectId": "s1", "pageElements": [{"objectId": "x"}]}], "x", "U")
        == "s1"
    )
    with pytest.raises(DeckError, match="tidak memiliki objectId"):
        _slide_id_for_shape([{"pageElements": [{"objectId": "x"}]}], "x", "U")


def test_cache_slide_ids_clears_cache_for_invalid_payloads() -> None:
    client = GoogleSlidesClient(object())
    client._cache_slide_ids("p", {"slides": [{"objectId": "s1"}]})
    assert client._slide_ids["p"] == ("s1",)

    for payload in ({"slides": 1}, {"slides": [1]}, {"slides": [{}]}):
        client._cache_slide_ids("p", payload)
        assert "p" not in client._slide_ids


def test_call_wraps_unexpected_error_and_reraises_domain_error() -> None:
    def fail() -> None:
        raise RuntimeError("rusak")

    def domain_fail() -> None:
        raise google_clients.SlidesError("domain")

    with pytest.raises(DeckError, match="Uji gagal: rusak"):
        google_clients._call("Uji", fail)
    with pytest.raises(DeckError, match="domain"):
        google_clients._call("Uji", domain_fail)
