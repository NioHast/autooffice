"""Tes adapter Google deck v2 dengan service palsu tanpa panggilan jaringan."""

import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from autooffice.deck.errors import DECK_SLIDES, DeckError
from autooffice.deck.model.ir import DeckIR
from autooffice.deck.slides import google_clients
from autooffice.deck.slides.charts import SheetsClient
from autooffice.deck.slides.google_clients import (
    GoogleDriveClient,
    GoogleSheetsClient,
    GoogleSlidesClient,
    build_google_clients,
)
from autooffice.deck.slides.publish import (
    ChartTarget,
    DriveClient,
    Placeholder,
    PublishClients,
    Rect,
    SlidesClient,
    publish,
)

PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
SLIDES_MIME = "application/vnd.google-apps.presentation"


class FakeMediaFileUpload:
    """Media upload palsu yang mencatat berkas dan MIME yang dikirim adapter."""

    def __init__(self, filename: str, *, mimetype: str, resumable: bool) -> None:
        self.filename = filename
        self.mimetype = mimetype
        self.resumable = resumable


class FakeRequest:
    """Request palsu yang mengembalikan payload atau melempar error yang disiapkan."""

    def __init__(self, result: object) -> None:
        self._result = result

    def execute(self) -> object:
        if isinstance(self._result, BaseException):
            raise self._result
        return self._result


class FakeDriveService:
    """Service Drive minimal: ``files().create(...).execute()``."""

    def __init__(self, result: object) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def files(self) -> FakeDriveService:
        return self

    def create(self, **kwargs: object) -> FakeRequest:
        self.calls.append(kwargs)
        return FakeRequest(self.result)


class FakeSheetsService:
    """Service Sheets minimal yang mengembalikan hasil berurutan."""

    def __init__(self, results: list[object]) -> None:
        self._results = list(results)
        self.calls: list[tuple[str, dict[str, object]]] = []

    def spreadsheets(self) -> FakeSheetsService:
        return self

    def values(self) -> FakeSheetsService:
        return self

    def create(self, **kwargs: object) -> FakeRequest:
        return self._record("create", kwargs)

    def batchUpdate(self, **kwargs: object) -> FakeRequest:
        return self._record("batchUpdate", kwargs)

    def update(self, **kwargs: object) -> FakeRequest:
        return self._record("values.update", kwargs)

    def _record(self, name: str, kwargs: dict[str, object]) -> FakeRequest:
        self.calls.append((name, kwargs))
        return FakeRequest(self._results.pop(0))


class FakeSlidesService:
    """Service Slides minimal yang mengembalikan hasil berurutan."""

    def __init__(self, results: list[object]) -> None:
        self._results = list(results)
        self.calls: list[tuple[str, dict[str, object]]] = []

    def presentations(self) -> FakeSlidesService:
        return self

    def get(self, **kwargs: object) -> FakeRequest:
        return self._record("get", kwargs)

    def batchUpdate(self, **kwargs: object) -> FakeRequest:
        return self._record("batchUpdate", kwargs)

    def _record(self, name: str, kwargs: dict[str, object]) -> FakeRequest:
        self.calls.append((name, kwargs))
        return FakeRequest(self._results.pop(0))


@pytest.fixture
def fake_googleapiclient(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ganti googleapiclient dengan media upload dan discovery palsu."""
    parent = ModuleType("googleapiclient")
    parent.__path__ = []
    http_module = ModuleType("googleapiclient.http")
    http_module.MediaFileUpload = FakeMediaFileUpload
    monkeypatch.setitem(sys.modules, "googleapiclient", parent)
    monkeypatch.setitem(sys.modules, "googleapiclient.http", http_module)


@pytest.fixture
def fake_discovery(
    fake_googleapiclient: None,
    monkeypatch: pytest.MonkeyPatch,
) -> list[tuple[str, str, dict[str, object]]]:
    """Discovery palsu yang mencatat service, versi, dan argumen build."""
    calls: list[tuple[str, str, dict[str, object]]] = []

    def build(service: str, version: str, **kwargs: object) -> object:
        calls.append((service, version, kwargs))
        return object()

    module = ModuleType("googleapiclient.discovery")
    module.build = build
    monkeypatch.setitem(sys.modules, "googleapiclient.discovery", module)
    return calls


def _pptx(tmp_path: Path, payload: bytes = b"PK\x03\x04fake-pptx") -> Path:
    target = tmp_path / "deck.pptx"
    target.write_bytes(payload)
    return target


def _presentation() -> dict[str, object]:
    return {
        "presentationId": "presentation-1",
        "slides": [
            {
                "objectId": "slide-1",
                "pageElements": [{"objectId": "shape-1"}],
            },
            {
                "objectId": "slide-2",
                "pageElements": [{"objectId": "shape-2"}],
            },
        ],
    }


def _placeholder(
    *,
    shape_id: str = "shape-1",
    name: str = "autooffice-chart:s01.chart1",
    page_index: int | None = 0,
) -> Placeholder:
    return Placeholder(
        shape_id=shape_id,
        name=name,
        rect=Rect(left=100, top=200, width=3000, height=2000),
        page_index=page_index,
    )


def _chart_target(placeholder: Placeholder) -> ChartTarget:
    return ChartTarget(spreadsheet_id="spreadsheet-1", chart_id=42, rect=placeholder.rect)


def test_drive_upload_converts_to_slides(
    tmp_path: Path,
    fake_googleapiclient: None,
) -> None:
    staging = _pptx(tmp_path)
    service = FakeDriveService({"id": "presentation-1"})

    presentation_id = GoogleDriveClient(service).upload(staging, "Deck Slides")

    assert presentation_id == "presentation-1"
    assert len(service.calls) == 1
    call = service.calls[0]
    assert call["body"] == {"name": "Deck Slides", "mimeType": SLIDES_MIME}
    assert call["fields"] == "id"
    media = call["media_body"]
    assert isinstance(media, FakeMediaFileUpload)
    assert media.filename == str(staging)
    assert media.mimetype == PPTX_MIME
    assert media.resumable is True


def test_drive_upload_wraps_api_error(
    tmp_path: Path,
    fake_googleapiclient: None,
) -> None:
    service = FakeDriveService(RuntimeError("quota habis"))

    with pytest.raises(DeckError) as caught:
        GoogleDriveClient(service).upload(_pptx(tmp_path), "Deck")

    assert caught.value.code == DECK_SLIDES
    assert "Upload PPTX" in caught.value.message


def test_drive_upload_falls_back_to_stem_and_reports_empty_title(
    tmp_path: Path,
    fake_googleapiclient: None,
) -> None:
    staging = _pptx(tmp_path)
    service = FakeDriveService({"id": "presentation-1"})

    with pytest.warns(UserWarning, match="Judul deck kosong"):
        GoogleDriveClient(service).upload(staging, "   ")

    assert service.calls[0]["body"] == {"name": "deck", "mimeType": SLIDES_MIME}


def test_sheets_create_spreadsheet_returns_id() -> None:
    service = FakeSheetsService([{"spreadsheetId": "spreadsheet-1"}])

    spreadsheet_id = GoogleSheetsClient(service).create_spreadsheet("AutoOffice Charts - Deck")

    assert spreadsheet_id == "spreadsheet-1"
    name, call = service.calls[0]
    assert name == "create"
    assert call["body"] == {"properties": {"title": "AutoOffice Charts - Deck"}}
    assert call["fields"] == "spreadsheetId"


def test_sheets_add_sheet_returns_sheet_id() -> None:
    service = FakeSheetsService([{"replies": [{"addSheet": {"properties": {"sheetId": 7}}}]}])

    sheet_id = GoogleSheetsClient(service).add_sheet("spreadsheet-1", "s01.chart1")

    assert sheet_id == 7
    name, call = service.calls[0]
    assert name == "batchUpdate"
    assert call["spreadsheetId"] == "spreadsheet-1"
    assert call["body"] == {"requests": [{"addSheet": {"properties": {"title": "s01.chart1"}}}]}


def test_sheets_update_values_writes_raw_matrix() -> None:
    service = FakeSheetsService([{"updatedRange": "'s01.chart1'!A1:B2"}])
    values = (("Category", "Series"), ("Jan", 10))

    GoogleSheetsClient(service).update_values(
        "spreadsheet-1",
        "'s01.chart1'!A1:B2",
        values,
    )

    name, call = service.calls[0]
    assert name == "values.update"
    assert call["spreadsheetId"] == "spreadsheet-1"
    assert call["range"] == "'s01.chart1'!A1:B2"
    assert call["valueInputOption"] == "RAW"
    assert call["body"] == {"values": [["Category", "Series"], ["Jan", 10]]}


def test_sheets_add_chart_returns_chart_id() -> None:
    spec = {"basicChart": {"chartType": "COLUMN"}}
    service = FakeSheetsService([{"replies": [{"addChart": {"chart": {"chartId": 42}}}]}])

    chart_id = GoogleSheetsClient(service).add_chart("spreadsheet-1", 7, spec)

    assert chart_id == 42
    name, call = service.calls[0]
    assert name == "batchUpdate"
    assert call["spreadsheetId"] == "spreadsheet-1"
    body = call["body"]
    assert isinstance(body, dict)
    requests = body["requests"]
    assert isinstance(requests, list)
    added = requests[0]["addChart"]["chart"]
    assert added["spec"] == spec
    assert added["position"]["overlayPosition"]["anchorCell"]["sheetId"] == 7


def test_sheets_update_chart_sends_update_chart_spec() -> None:
    spec = {"basicChart": {"chartType": "LINE"}}
    service = FakeSheetsService([{"replies": []}])

    GoogleSheetsClient(service).update_chart("spreadsheet-1", 42, spec)

    name, call = service.calls[0]
    assert name == "batchUpdate"
    assert call["spreadsheetId"] == "spreadsheet-1"
    assert call["body"] == {"requests": [{"updateChartSpec": {"chartId": 42, "spec": spec}}]}


@pytest.mark.parametrize(
    ("operation", "invoke"),
    [
        ("Pembuatan spreadsheet", lambda client: client.create_spreadsheet("Deck")),
        ("Penambahan sheet", lambda client: client.add_sheet("spreadsheet-1", "tab")),
        (
            "Penulisan nilai",
            lambda client: client.update_values(
                "spreadsheet-1",
                "A1:B2",
                (("Category", "Value"), ("Jan", 10)),
            ),
        ),
        (
            "Pembuatan chart",
            lambda client: client.add_chart("spreadsheet-1", 7, {"basicChart": {}}),
        ),
        (
            "Pembaruan spec chart",
            lambda client: client.update_chart("spreadsheet-1", 42, {"basicChart": {}}),
        ),
    ],
)
def test_sheets_api_errors_are_deck_slides(
    operation: str,
    invoke: Callable[[GoogleSheetsClient], object],
) -> None:
    service = FakeSheetsService([RuntimeError("boom")])

    with pytest.raises(DeckError) as caught:
        invoke(GoogleSheetsClient(service))

    assert caught.value.code == DECK_SLIDES
    assert operation in caught.value.message


def test_slides_get_presentation_returns_api_payload() -> None:
    payload = _presentation()
    service = FakeSlidesService([payload])

    result = GoogleSlidesClient(service).get_presentation("presentation-1")

    assert result is payload
    assert service.calls == [("get", {"presentationId": "presentation-1"})]


def test_slides_replace_chart_placeholder_creates_linked_chart_and_deletes() -> None:
    service = FakeSlidesService([_presentation(), {"replies": []}])
    placeholder = _placeholder()

    GoogleSlidesClient(service).replace_chart_placeholder(
        "presentation-1",
        placeholder,
        _chart_target(placeholder),
    )

    assert [name for name, _ in service.calls] == ["get", "batchUpdate"]
    batch = service.calls[1][1]
    assert batch["presentationId"] == "presentation-1"
    assert batch["body"] == {
        "requests": [
            {
                "createSheetsChart": {
                    "spreadsheetId": "spreadsheet-1",
                    "chartId": 42,
                    "linkingMode": "LINKED",
                    "elementProperties": {
                        "pageObjectId": "slide-1",
                        "size": {
                            "width": {"magnitude": 3000, "unit": "EMU"},
                            "height": {"magnitude": 2000, "unit": "EMU"},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": 100,
                            "translateY": 200,
                            "unit": "EMU",
                        },
                    },
                }
            },
            {"deleteObject": {"objectId": "shape-1"}},
        ]
    }


def test_slides_replace_resolves_slide_from_shape_when_page_index_missing() -> None:
    service = FakeSlidesService([_presentation(), {"replies": []}])
    placeholder = _placeholder(
        shape_id="shape-2",
        name="autooffice-chart:s02.chart1",
        page_index=None,
    )

    GoogleSlidesClient(service).replace_chart_placeholder(
        "presentation-1",
        placeholder,
        _chart_target(placeholder),
    )

    batch = service.calls[1][1]
    body = batch["body"]
    assert isinstance(body, dict)
    requests = body["requests"]
    assert isinstance(requests, list)
    create = requests[0]["createSheetsChart"]
    assert create["elementProperties"]["pageObjectId"] == "slide-2"


def test_slides_delete_shape_sends_delete_object() -> None:
    service = FakeSlidesService([{"replies": []}])

    GoogleSlidesClient(service).delete_shape("presentation-1", "shape-1")

    assert service.calls == [
        (
            "batchUpdate",
            {
                "presentationId": "presentation-1",
                "body": {"requests": [{"deleteObject": {"objectId": "shape-1"}}]},
            },
        )
    ]


def test_slides_delete_shape_skips_placeholder_deleted_by_replacement() -> None:
    service = FakeSlidesService([_presentation(), {"replies": []}])
    client = GoogleSlidesClient(service)
    placeholder = _placeholder()
    client.replace_chart_placeholder(
        "presentation-1",
        placeholder,
        _chart_target(placeholder),
    )

    client.delete_shape("presentation-1", placeholder.shape_id)

    assert [name for name, _ in service.calls] == ["get", "batchUpdate"]


def test_slides_get_presentation_wraps_api_error() -> None:
    service = FakeSlidesService([RuntimeError("boom")])

    with pytest.raises(DeckError) as caught:
        GoogleSlidesClient(service).get_presentation("presentation-1")

    assert caught.value.code == DECK_SLIDES
    assert "Pembacaan presentasi" in caught.value.message


def test_slides_replace_wraps_api_error() -> None:
    service = FakeSlidesService([_presentation(), RuntimeError("boom")])
    placeholder = _placeholder()

    with pytest.raises(DeckError) as caught:
        GoogleSlidesClient(service).replace_chart_placeholder(
            "presentation-1",
            placeholder,
            _chart_target(placeholder),
        )

    assert caught.value.code == DECK_SLIDES
    assert "Replacement chart" in caught.value.message


def test_slides_delete_wraps_api_error() -> None:
    service = FakeSlidesService([RuntimeError("boom")])

    with pytest.raises(DeckError) as caught:
        GoogleSlidesClient(service).delete_shape("presentation-1", "shape-1")

    assert caught.value.code == DECK_SLIDES
    assert "Penghapusan shape" in caught.value.message


def test_google_clients_satisfy_publish_protocols() -> None:
    drive = GoogleDriveClient(FakeDriveService({"id": "presentation-1"}))
    sheets = GoogleSheetsClient(FakeSheetsService([]))
    slides = GoogleSlidesClient(FakeSlidesService([]))

    assert isinstance(drive, DriveClient)
    assert isinstance(sheets, SheetsClient)
    assert isinstance(slides, SlidesClient)


def test_publish_runs_with_google_adapters_without_duplicate_delete(
    deck: DeckIR,
    tmp_path: Path,
    fake_googleapiclient: None,
) -> None:
    pptx = tmp_path / "deck.pptx"
    pptx.write_bytes(b"pptx")
    drive_service = FakeDriveService({"id": "presentation-1"})
    sheets_service = FakeSheetsService(
        [
            {"spreadsheetId": "spreadsheet-1"},
            {"replies": [{"addSheet": {"properties": {"sheetId": 7}}}]},
            {"updatedRange": "'s01.chart1'!A1:B5"},
            {"replies": [{"addChart": {"chart": {"chartId": 42}}}]},
        ]
    )
    slides_service = FakeSlidesService(
        [
            {
                "presentationId": "presentation-1",
                "slides": [
                    {
                        "objectId": "slide-1",
                        "pageElements": [
                            {
                                "objectId": "placeholder-1",
                                "title": "autooffice-chart:s01.chart1",
                                "rect": {
                                    "left": 100,
                                    "top": 200,
                                    "width": 3000,
                                    "height": 2000,
                                },
                            }
                        ],
                    },
                    {"objectId": "slide-2", "pageElements": []},
                ],
            },
            {"replies": []},
        ]
    )
    clients = PublishClients(
        drive=GoogleDriveClient(drive_service),
        sheets=GoogleSheetsClient(sheets_service),
        slides=GoogleSlidesClient(slides_service),
    )

    state = publish(pptx, deck, None, clients)

    assert state.presentation_id == "presentation-1"
    assert state.spreadsheet_id == "spreadsheet-1"
    assert state.charts["s01.chart1"].chart_id == 42
    assert [name for name, _ in slides_service.calls] == ["get", "batchUpdate"]
    assert [name for name, _ in sheets_service.calls] == [
        "create",
        "batchUpdate",
        "values.update",
        "batchUpdate",
    ]


def test_build_google_clients_uses_discovery_build(
    fake_discovery: list[tuple[str, str, dict[str, object]]],
) -> None:
    credentials = object()

    clients = build_google_clients(credentials)

    assert isinstance(clients, PublishClients)
    assert isinstance(clients.drive, GoogleDriveClient)
    assert isinstance(clients.sheets, GoogleSheetsClient)
    assert isinstance(clients.slides, GoogleSlidesClient)
    assert [(service, version) for service, version, _ in fake_discovery] == [
        ("drive", "v3"),
        ("sheets", "v4"),
        ("slides", "v1"),
    ]
    assert all(
        kwargs["credentials"] is credentials and kwargs["cache_discovery"] is False
        for _, _, kwargs in fake_discovery
    )


def test_build_google_clients_loads_stored_credentials(
    tmp_path: Path,
    fake_discovery: list[tuple[str, str, dict[str, object]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = google_clients.TokenStore(tmp_path / "token.json")
    credentials = object()
    captured: list[tuple[object, object]] = []

    def fake_load(settings: object, token_store: object) -> object:
        captured.append((settings, token_store))
        return credentials

    monkeypatch.setattr(google_clients, "load_credentials", fake_load)

    build_google_clients(token_store=store)

    assert captured == [(None, store)]
    assert len(fake_discovery) == 3
