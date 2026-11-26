"""Adapter Google nyata untuk protokol Slides deck v2.

Modul ini menjembatani protokol sempit di :mod:`autooffice.deck.slides.publish`
dan :mod:`autooffice.deck.slides.charts` ke Google Drive v3, Sheets v4,
dan Slides v1. ``googleapiclient`` hanya dimuat di dalam fungsi sehingga import
modul tidak membutuhkan extra ``google``.

Kredensial OAuth tidak pernah dibaca, ditulis, atau direpr di modul ini;
:func:`build_google_clients` memakai :mod:`autooffice.google.auth` sebagai satu-
satunya sumber token pengguna.
"""

import warnings
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

from autooffice.google.auth import TokenStore, load_credentials
from autooffice.google.drive import PPTX_MIME_TYPE, SLIDES_MIME_TYPE

from .charts import CellValue
from .errors import SlidesError
from .publish import ChartTarget, Placeholder, PublishClients

LINKED_MODE = "LINKED"
EMU_UNIT = "EMU"
CHART_ANCHOR_ROW_INDEX = 7
CHART_WIDTH_PIXELS = 640
CHART_HEIGHT_PIXELS = 360


class GoogleDriveClient:
    """Upload PPTX ke Drive dan konversi langsung menjadi Google Slides."""

    def __init__(self, service: Any) -> None:
        self._service = service

    def upload(self, pptx_path: Path, title: str) -> str:
        """Upload satu PPTX sebagai presentasi Google Slides dan kembalikan ID.

        Nama presentasi memakai ``title`` dari ``meta.title`` deck. Bila judul
        kosong, adapter kembali ke nama berkas dan melaporkan fallback tersebut
        lewat ``UserWarning``.
        """
        source = _validated_pptx(pptx_path)
        name = title.strip() if isinstance(title, str) else ""
        if not name:
            name = source.stem
            warnings.warn(
                f"Judul deck kosong; nama presentasi memakai nama berkas '{source.stem}'.",
                UserWarning,
                stacklevel=2,
            )
        media = _media_upload(source)
        operation = f"Upload PPTX '{source.name}' ke Google Drive"

        def create() -> str:
            payload = (
                self._service.files()
                .create(
                    body={"name": name, "mimeType": SLIDES_MIME_TYPE},
                    media_body=media,
                    fields="id",
                )
                .execute()
            )
            data = _mapping(payload, operation=operation)
            file_id = data.get("id")
            if not isinstance(file_id, str) or not file_id.strip():
                raise SlidesError(f"{operation} tidak mengembalikan file ID.")
            return file_id

        return _call(operation, create)


class GoogleSheetsClient:
    """Adapter tipis Google Sheets untuk workbook, tab, nilai, dan chart."""

    def __init__(self, service: Any) -> None:
        self._service = service

    def create_spreadsheet(self, title: str) -> str:
        """Buat spreadsheet baru dan kembalikan ``spreadsheetId``."""
        if not title.strip():
            raise SlidesError("Pembuatan spreadsheet memerlukan judul non-kosong.")
        operation = f"Pembuatan spreadsheet '{title}'"

        def create() -> str:
            payload = (
                self._service.spreadsheets()
                .create(
                    body={"properties": {"title": title}},
                    fields="spreadsheetId",
                )
                .execute()
            )
            data = _mapping(payload, operation=operation)
            spreadsheet_id = data.get("spreadsheetId")
            if not isinstance(spreadsheet_id, str) or not spreadsheet_id.strip():
                raise SlidesError(f"{operation} tidak mengembalikan spreadsheetId.")
            return spreadsheet_id

        return _call(operation, create)

    def add_sheet(self, spreadsheet_id: str, title: str) -> int:
        """Tambah satu tab baru dan kembalikan ``sheetId`` dari reply."""
        _require_identifier(spreadsheet_id, field="spreadsheetId", operation="Penambahan sheet")
        if not title.strip():
            raise SlidesError("Penambahan sheet memerlukan judul non-kosong.")
        operation = f"Penambahan sheet '{title}' pada spreadsheet '{spreadsheet_id}'"

        def add() -> int:
            payload = (
                self._service.spreadsheets()
                .batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body={"requests": [{"addSheet": {"properties": {"title": title}}}]},
                )
                .execute()
            )
            reply = _first_reply(payload, operation=operation)
            added = _mapping(reply.get("addSheet"), operation=operation)
            properties = _mapping(added.get("properties"), operation=operation)
            sheet_id = properties.get("sheetId")
            if isinstance(sheet_id, bool) or not isinstance(sheet_id, int) or sheet_id < 0:
                raise SlidesError(f"{operation} tidak mengembalikan sheetId valid.")
            return sheet_id

        return _call(operation, add)

    def update_values(
        self,
        spreadsheet_id: str,
        range: str,
        values: Sequence[Sequence[CellValue]],
    ) -> None:
        """Tulis matriks nilai mentah ke satu range A1."""
        _require_identifier(spreadsheet_id, field="spreadsheetId", operation="Penulisan nilai")
        if not range.strip():
            raise SlidesError("Penulisan nilai memerlukan range A1 non-kosong.")
        matrix = [list(row) for row in values]
        if not matrix or any(not row for row in matrix):
            raise SlidesError("Penulisan nilai memerlukan matriks nilai tidak kosong.")
        operation = f"Penulisan nilai range '{range}' pada spreadsheet '{spreadsheet_id}'"

        def update() -> None:
            (
                self._service.spreadsheets()
                .values()
                .update(
                    spreadsheetId=spreadsheet_id,
                    range=range,
                    valueInputOption="RAW",
                    body={"values": matrix},
                )
                .execute()
            )

        _call(operation, update)

    def add_chart(self, spreadsheet_id: str, sheet_id: int, spec: Mapping[str, object]) -> int:
        """Buat chart object Sheets dan kembalikan ``chartId``."""
        _require_identifier(spreadsheet_id, field="spreadsheetId", operation="Pembuatan chart")
        if isinstance(sheet_id, bool) or not isinstance(sheet_id, int) or sheet_id < 0:
            raise SlidesError("Pembuatan chart memerlukan sheetId integer non-negatif.")
        if not spec:
            raise SlidesError("Pembuatan chart memerlukan spec tidak kosong.")
        operation = f"Pembuatan chart pada sheet {sheet_id} spreadsheet '{spreadsheet_id}'"
        chart = {
            "spec": dict(spec),
            "position": {
                "overlayPosition": {
                    "anchorCell": {
                        "sheetId": sheet_id,
                        "rowIndex": CHART_ANCHOR_ROW_INDEX,
                        "columnIndex": 0,
                    },
                    "widthPixels": CHART_WIDTH_PIXELS,
                    "heightPixels": CHART_HEIGHT_PIXELS,
                }
            },
        }

        def add() -> int:
            payload = (
                self._service.spreadsheets()
                .batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body={"requests": [{"addChart": {"chart": chart}}]},
                )
                .execute()
            )
            reply = _first_reply(payload, operation=operation)
            added = _mapping(reply.get("addChart"), operation=operation)
            chart_payload = _mapping(added.get("chart"), operation=operation)
            chart_id = chart_payload.get("chartId")
            if isinstance(chart_id, bool) or not isinstance(chart_id, int) or chart_id <= 0:
                raise SlidesError(f"{operation} tidak mengembalikan chartId valid.")
            return chart_id

        return _call(operation, add)

    def update_chart(
        self,
        spreadsheet_id: str,
        chart_id: int,
        spec: Mapping[str, object],
    ) -> None:
        """Ganti spec chart yang sudah ada tanpa mengubah ``chartId``."""
        _require_identifier(
            spreadsheet_id,
            field="spreadsheetId",
            operation="Pembaruan spec chart",
        )
        if isinstance(chart_id, bool) or not isinstance(chart_id, int) or chart_id <= 0:
            raise SlidesError("Pembaruan spec chart memerlukan chartId integer positif.")
        if not spec:
            raise SlidesError("Pembaruan spec chart memerlukan spec tidak kosong.")
        operation = f"Pembaruan spec chart {chart_id} pada spreadsheet '{spreadsheet_id}'"

        def update() -> None:
            (
                self._service.spreadsheets()
                .batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body={
                        "requests": [
                            {
                                "updateChartSpec": {
                                    "chartId": chart_id,
                                    "spec": dict(spec),
                                }
                            }
                        ]
                    },
                )
                .execute()
            )

        _call(operation, update)


class GoogleSlidesClient:
    """Adapter Slides untuk snapshot, replacement linked chart, dan hapus shape."""

    def __init__(self, service: Any) -> None:
        self._service = service
        self._slide_ids: dict[str, tuple[str, ...]] = {}
        # Publisher memanggil delete_shape setelah replacement; catat shape yang
        # sudah ikut terhapus agar batchUpdate kedua tidak gagal.
        self._deleted_shapes: set[tuple[str, str]] = set()

    def get_presentation(self, presentation_id: str) -> object:
        """Ambil presentasi dan simpan urutan slide ID untuk replacement."""
        _require_identifier(
            presentation_id,
            field="presentationId",
            operation="Pembacaan presentasi",
        )
        operation = f"Pembacaan presentasi '{presentation_id}'"

        def get() -> object:
            payload = self._service.presentations().get(presentationId=presentation_id).execute()
            if isinstance(payload, Mapping):
                self._cache_slide_ids(
                    presentation_id,
                    cast("Mapping[str, object]", payload),
                )
            return payload

        return _call(operation, get)

    def replace_chart_placeholder(
        self,
        presentation_id: str,
        placeholder: Placeholder,
        target: ChartTarget,
    ) -> None:
        """Buat linked Sheets chart pada rect placeholder lalu hapus placeholder."""
        spreadsheet_id = target.spreadsheet_id
        chart_id = target.chart_id
        rect = target.rect
        _require_identifier(
            presentation_id,
            field="presentationId",
            operation="Replacement chart",
        )
        _require_identifier(
            placeholder.shape_id,
            field="shapeId",
            operation="Replacement chart",
        )
        _require_identifier(
            spreadsheet_id,
            field="spreadsheetId",
            operation="Replacement chart",
        )
        if isinstance(chart_id, bool) or not isinstance(chart_id, int) or chart_id <= 0:
            raise SlidesError("Replacement chart memerlukan chartId integer positif.")
        operation = f"Replacement chart '{placeholder.name}' pada presentasi '{presentation_id}'"
        page_object_id = self._page_object_id(presentation_id, placeholder, operation=operation)
        requests = [
            {
                "createSheetsChart": {
                    "spreadsheetId": spreadsheet_id,
                    "chartId": chart_id,
                    "linkingMode": LINKED_MODE,
                    "elementProperties": {
                        "pageObjectId": page_object_id,
                        "size": {
                            "width": {"magnitude": rect.width, "unit": EMU_UNIT},
                            "height": {"magnitude": rect.height, "unit": EMU_UNIT},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": rect.left,
                            "translateY": rect.top,
                            "unit": EMU_UNIT,
                        },
                    },
                }
            },
            {"deleteObject": {"objectId": placeholder.shape_id}},
        ]

        def replace() -> None:
            (
                self._service.presentations()
                .batchUpdate(
                    presentationId=presentation_id,
                    body={"requests": requests},
                )
                .execute()
            )

        _call(operation, replace)
        self._deleted_shapes.add((presentation_id, placeholder.shape_id))

    def delete_shape(self, presentation_id: str, shape_id: str) -> None:
        """Hapus satu page element; shape yang sudah dihapus adapter ini dilewati."""
        _require_identifier(
            presentation_id,
            field="presentationId",
            operation="Penghapusan shape",
        )
        _require_identifier(shape_id, field="shapeId", operation="Penghapusan shape")
        key = (presentation_id, shape_id)
        if key in self._deleted_shapes:
            return
        operation = f"Penghapusan shape '{shape_id}' pada presentasi '{presentation_id}'"

        def delete() -> None:
            (
                self._service.presentations()
                .batchUpdate(
                    presentationId=presentation_id,
                    body={"requests": [{"deleteObject": {"objectId": shape_id}}]},
                )
                .execute()
            )

        _call(operation, delete)
        self._deleted_shapes.add(key)

    def _cache_slide_ids(
        self,
        presentation_id: str,
        payload: Mapping[str, object],
    ) -> None:
        raw_slides = payload.get("slides")
        if not isinstance(raw_slides, list):
            self._slide_ids.pop(presentation_id, None)
            return
        ids: list[str] = []
        for raw_slide in raw_slides:
            if not isinstance(raw_slide, Mapping):
                self._slide_ids.pop(presentation_id, None)
                return
            slide = cast("Mapping[str, object]", raw_slide)
            object_id = slide.get("objectId")
            if not isinstance(object_id, str) or not object_id.strip():
                self._slide_ids.pop(presentation_id, None)
                return
            ids.append(object_id)
        self._slide_ids[presentation_id] = tuple(ids)

    def _page_object_id(
        self,
        presentation_id: str,
        placeholder: Placeholder,
        *,
        operation: str,
    ) -> str:
        page_index = _validated_page_index(placeholder.page_index, operation)
        cached = _cached_slide_id(self._slide_ids.get(presentation_id), page_index)
        if cached is not None:
            return cached
        payload = _mapping(self.get_presentation(presentation_id), operation=operation)
        raw_slides = payload.get("slides")
        if not isinstance(raw_slides, list):
            raise SlidesError(f"{operation}: presentasi tidak mengembalikan array slides.")
        if page_index is not None:
            return _slide_id_at(raw_slides, page_index, operation)
        return _slide_id_for_shape(raw_slides, placeholder.shape_id, operation)


def _validated_page_index(page_index: int | None, operation: str) -> int | None:
    """Validasi page_index placeholder sebelum dipakai mengindeks slide."""
    if page_index is None:
        return None
    if isinstance(page_index, bool) or not isinstance(page_index, int):
        raise SlidesError(f"{operation} memerlukan page_index integer atau null.")
    return page_index


def _cached_slide_id(
    cached: tuple[str, ...] | None,
    page_index: int | None,
) -> str | None:
    """Ambil slide ID dari cache bila page_index valid dan tersedia."""
    if cached is None or page_index is None:
        return None
    if not 0 <= page_index < len(cached):
        return None
    return cached[page_index]


def _slide_id_at(raw_slides: list[object], page_index: int, operation: str) -> str:
    """Ambil objectId slide pada page_index yang diminta."""
    if page_index < 0 or page_index >= len(raw_slides):
        raise SlidesError(
            f"{operation}: page_index {page_index} di luar rentang 0..{len(raw_slides) - 1}."
        )
    raw_slide = raw_slides[page_index]
    if not isinstance(raw_slide, Mapping):
        raise SlidesError(f"{operation}: slide index {page_index} bukan objek JSON.")
    slide = cast("Mapping[str, object]", raw_slide)
    object_id = slide.get("objectId")
    if not isinstance(object_id, str) or not object_id.strip():
        raise SlidesError(f"{operation}: slide index {page_index} tidak memiliki objectId.")
    return object_id


def _slide_id_for_shape(raw_slides: list[object], shape_id: str, operation: str) -> str:
    """Cari slide yang memuat shape placeholder lalu kembalikan objectId-nya."""
    for index, raw_slide in enumerate(raw_slides):
        if not isinstance(raw_slide, Mapping):
            continue
        slide = cast("Mapping[str, object]", raw_slide)
        raw_elements = slide.get("pageElements")
        if not isinstance(raw_elements, list):
            continue
        for raw_element in raw_elements:
            if not isinstance(raw_element, Mapping):
                continue
            element = cast("Mapping[str, object]", raw_element)
            if element.get("objectId") != shape_id:
                continue
            object_id = slide.get("objectId")
            if not isinstance(object_id, str) or not object_id.strip():
                raise SlidesError(f"{operation}: slide index {index} tidak memiliki objectId.")
            return object_id
    raise SlidesError(
        f"{operation}: shape placeholder '{shape_id}' tidak ditemukan pada presentasi."
    )


def build_google_clients(
    credentials: object | None = None,
    *,
    token_store: TokenStore | None = None,
) -> PublishClients:
    """Bangun adapter Drive/Sheets/Slides dari kredensial OAuth pengguna.

    Bila ``credentials`` tidak diberikan, token dimuat lewat
    :func:`autooffice.google.auth.load_credentials` dari ``token_store`` atau
    :meth:`TokenStore.from_environment`.
    """
    resolved = credentials
    if resolved is None:
        store = TokenStore.from_environment() if token_store is None else token_store
        resolved = load_credentials(None, store)
    try:
        from googleapiclient.discovery import build
    except ImportError as error:  # pragma: no cover - extra google belum terpasang
        raise SlidesError(
            "Pembuatan client Google API memerlukan extra 'google'; "
            "jalankan uv sync --extra google."
        ) from error

    def build_services() -> tuple[Any, Any, Any]:
        drive = build("drive", "v3", credentials=resolved, cache_discovery=False)
        sheets = build("sheets", "v4", credentials=resolved, cache_discovery=False)
        slides = build("slides", "v1", credentials=resolved, cache_discovery=False)
        return drive, sheets, slides

    drive_service, sheets_service, slides_service = _call(
        "Pembuatan client Google API",
        build_services,
    )
    return PublishClients(
        drive=GoogleDriveClient(drive_service),
        sheets=GoogleSheetsClient(sheets_service),
        slides=GoogleSlidesClient(slides_service),
    )


def _call[T](operation: str, function: Callable[[], T]) -> T:
    try:
        return function()
    except SlidesError:
        raise
    except Exception as error:
        raise SlidesError(f"{operation} gagal: {error}") from error


def _validated_pptx(pptx_path: Path) -> Path:
    source = Path(pptx_path)
    operation = f"Upload PPTX '{source.name}' ke Google Drive"
    if source.suffix.lower() != ".pptx":
        raise SlidesError(f"{operation} memerlukan berkas .pptx, bukan '{source.name}'.")
    try:
        if not source.is_file():
            raise SlidesError(f"{operation} tidak menemukan berkas: {source}.")
        if source.stat().st_size <= 0:
            raise SlidesError(f"{operation} menerima berkas kosong: {source}.")
    except OSError as error:
        raise SlidesError(f"{operation} tidak dapat membaca berkas: {source}: {error}") from error
    return source


def _media_upload(source: Path) -> object:
    try:
        from googleapiclient.http import MediaFileUpload
    except ImportError as error:  # pragma: no cover - extra google belum terpasang
        raise SlidesError(
            "Upload PPTX ke Google Drive memerlukan extra 'google'; "
            "jalankan uv sync --extra google."
        ) from error
    return _call(
        f"Menyiapkan media upload '{source.name}'",
        lambda: MediaFileUpload(str(source), mimetype=PPTX_MIME_TYPE, resumable=True),
    )


def _mapping(value: object, *, operation: str) -> Mapping[str, object]:
    if isinstance(value, Mapping):
        return cast("Mapping[str, object]", value)
    raise SlidesError(f"{operation} tidak mengembalikan objek JSON.")


def _first_reply(payload: object, *, operation: str) -> Mapping[str, object]:
    data = _mapping(payload, operation=operation)
    replies = data.get("replies")
    if not isinstance(replies, list) or not replies:
        raise SlidesError(f"{operation} tidak mengembalikan reply.")
    first = replies[0]
    if not isinstance(first, Mapping):
        raise SlidesError(f"{operation} mengembalikan reply yang bukan objek JSON.")
    return cast("Mapping[str, object]", first)


def _require_identifier(value: str, *, field: str, operation: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise SlidesError(f"{operation} memerlukan {field} non-kosong.")


__all__ = [
    "CHART_ANCHOR_ROW_INDEX",
    "CHART_HEIGHT_PIXELS",
    "CHART_WIDTH_PIXELS",
    "EMU_UNIT",
    "LINKED_MODE",
    "PPTX_MIME_TYPE",
    "SLIDES_MIME_TYPE",
    "GoogleDriveClient",
    "GoogleSheetsClient",
    "GoogleSlidesClient",
    "build_google_clients",
]
