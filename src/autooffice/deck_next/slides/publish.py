"""Publisher satu arah deck v2 ke Google Slides.

Alur publish: upload/conversion, preflight placeholder, workbook dan linked
chart Sheets, replacement chart di Slides, lalu simpan state. State tidak
pernah disimpan bila preflight atau salah satu panggilan API gagal.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from types import MappingProxyType
from typing import Protocol, cast, runtime_checkable

from ..model.ir import BlockIR, ChartIR, DeckIR
from .charts import (
    SheetsClient,
    ensure_chart,
    ensure_workbook,
    spreadsheet_title,
)
from .errors import SlidesError
from .state import ChartState, SlidesState, load_state, save_state

CHART_PLACEHOLDER_PREFIX = "autooffice-chart:"


@dataclass(frozen=True, slots=True)
class Rect:
    """Rect page element dalam EMU."""

    left: int
    top: int
    width: int
    height: int

    def __post_init__(self) -> None:
        for name in ("left", "top", "width", "height"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise SlidesError(f"Rect field '{name}' wajib berupa integer EMU.")
        if self.left < 0 or self.top < 0:
            raise SlidesError("Rect left/top tidak boleh negatif.")
        if self.width <= 0 or self.height <= 0:
            raise SlidesError("Rect width/height wajib positif.")


@dataclass(frozen=True, slots=True)
class ChartTarget:
    """Parameter linked chart Sheets yang dipasang pada satu placeholder."""

    spreadsheet_id: str
    chart_id: int
    rect: Rect


@dataclass(frozen=True, slots=True)
class Placeholder:
    """Satu placeholder chart yang ditemukan pada snapshot Slides."""

    shape_id: str
    name: str
    rect: Rect
    description: str = ""
    page_index: int | None = None

    def __post_init__(self) -> None:
        if not self.shape_id.strip():
            raise SlidesError("Placeholder wajib memiliki shape ID.")
        if not self.name.startswith(CHART_PLACEHOLDER_PREFIX):
            raise SlidesError(f"Placeholder '{self.name}' bukan placeholder chart AutoOffice.")


@dataclass(frozen=True, slots=True)
class SlideSnapshot:
    """Satu slide snapshot dan placeholder chart-nya."""

    object_id: str
    index: int
    placeholders: tuple[Placeholder, ...] = ()


@dataclass(frozen=True, slots=True)
class PresentationSnapshot:
    """Snapshot read-only presentasi Slides untuk preflight."""

    presentation_id: str
    slides: tuple[SlideSnapshot, ...] = ()

    def placeholders(self) -> tuple[Placeholder, ...]:
        """Seluruh placeholder chart semua slide."""
        return tuple(placeholder for slide in self.slides for placeholder in slide.placeholders)


@dataclass(frozen=True, slots=True)
class ChartRequirement:
    """Satu chart logis yang wajib punya tepat satu placeholder."""

    chart_key: str
    slide_id: str
    slot: str
    slide_index: int
    chart: ChartIR

    @property
    def placeholder_name(self) -> str:
        """Nama rectangle yang dipasang ``variant.py``."""
        return f"{CHART_PLACEHOLDER_PREFIX}{self.chart_key}"


@runtime_checkable
class DriveClient(Protocol):
    """Kontrak upload Drive yang dipakai publisher."""

    def upload(self, pptx_path: Path) -> str:
        """Upload PPTX, konversi ke Slides, dan kembalikan presentation ID."""


@runtime_checkable
class SlidesClient(Protocol):
    """Kontrak Slides minimum yang dipakai publisher."""

    def get_presentation(self, presentation_id: str) -> object:
        """Ambil snapshot presentasi."""

    def replace_chart_placeholder(
        self,
        presentation_id: str,
        placeholder: Placeholder,
        target: ChartTarget,
    ) -> None:
        """Buat linked chart pada rect placeholder."""

    def delete_shape(self, presentation_id: str, shape_id: str) -> None:
        """Hapus satu shape placeholder."""


@dataclass(slots=True)
class PublishClients:
    """Kumpulan client yang dibutuhkan satu operasi publish."""

    drive: DriveClient
    slides: SlidesClient
    sheets: SheetsClient


def chart_requirements(deck: DeckIR) -> tuple[ChartRequirement, ...]:
    """Kumpulkan chart deck dalam urutan slide dan block."""
    requirements: list[ChartRequirement] = []
    seen: set[str] = set()
    for slide_index, slide in enumerate(deck.slides):
        for block in slide.blocks:
            if _block_kind(block) != "chart":
                continue
            chart = block.chart
            if chart is None:
                raise SlidesError(
                    f"Block chart '{block.slot}' pada slide '{slide.slide_id}' "
                    "tidak memiliki data chart.",
                    path=f"slides[{slide_index}].{block.slot}",
                )
            chart_key = f"{slide.slide_id}.{block.slot}"
            if chart_key in seen:
                raise SlidesError(
                    f"Chart key '{chart_key}' duplikat pada deck.",
                    path=chart_key,
                )
            seen.add(chart_key)
            requirements.append(
                ChartRequirement(
                    chart_key=chart_key,
                    slide_id=slide.slide_id,
                    slot=block.slot,
                    slide_index=slide_index,
                    chart=chart,
                )
            )
    return tuple(requirements)


def preflight(
    snapshot: PresentationSnapshot | object,
    requirements: Sequence[ChartRequirement],
) -> Mapping[str, Placeholder]:
    """Pastikan setiap chart punya tepat satu placeholder bernama benar."""
    current = (
        snapshot if isinstance(snapshot, PresentationSnapshot) else snapshot_from_api(snapshot)
    )
    by_name: dict[str, list[Placeholder]] = {}
    for placeholder in current.placeholders():
        by_name.setdefault(placeholder.name, []).append(placeholder)
    placements: dict[str, Placeholder] = {}
    for requirement in requirements:
        matches = by_name.get(requirement.placeholder_name, [])
        if not matches:
            raise SlidesError(
                f"Placeholder chart '{requirement.placeholder_name}' tidak ditemukan.",
                path=requirement.chart_key,
            )
        if len(matches) > 1:
            raise SlidesError(
                f"Placeholder chart '{requirement.placeholder_name}' ditemukan "
                f"{len(matches)} kali; wajib tepat satu.",
                path=requirement.chart_key,
            )
        placeholder = matches[0]
        if placeholder.page_index is not None and placeholder.page_index != requirement.slide_index:
            raise SlidesError(
                f"Placeholder chart '{requirement.placeholder_name}' berada di slide index "
                f"{placeholder.page_index}, bukan {requirement.slide_index}.",
                path=requirement.chart_key,
            )
        placements[requirement.chart_key] = placeholder
    return MappingProxyType(placements)


def snapshot_from_api(raw: object) -> PresentationSnapshot:
    """Ubah respons ``presentations.get`` atau fake snapshot menjadi tipe publisher."""
    if isinstance(raw, PresentationSnapshot):
        return raw
    if not isinstance(raw, Mapping):
        raise SlidesError("Slides tidak mengembalikan snapshot objek.")
    payload = cast("Mapping[str, object]", raw)
    presentation_id = _text_or_none(
        payload.get("presentationId", payload.get("presentation_id", payload.get("id")))
    )
    if presentation_id is None:
        raise SlidesError("Slides tidak mengembalikan presentationId.")
    slides_raw = payload.get("slides", ())
    if not isinstance(slides_raw, Sequence) or isinstance(slides_raw, bytes | str):
        raise SlidesError("Snapshot Slides field 'slides' harus berupa array.")
    slides: list[SlideSnapshot] = []
    for index, raw_slide in enumerate(slides_raw):
        slide_mapping = _mapping(raw_slide, context=f"slides[{index}]")
        object_id = _text_or_none(
            slide_mapping.get("objectId", slide_mapping.get("object_id", slide_mapping.get("id")))
        )
        if object_id is None:
            raise SlidesError(f"Slide index {index} tidak memiliki objectId.")
        placeholders = _placeholders_from_slide(slide_mapping, page_index=index)
        slides.append(
            SlideSnapshot(
                object_id=object_id,
                index=index,
                placeholders=placeholders,
            )
        )
    return PresentationSnapshot(presentation_id=presentation_id, slides=tuple(slides))


@dataclass(frozen=True, slots=True)
class _PublishContext:
    """Client dan identitas yang tetap selama satu operasi publish."""

    clients: PublishClients
    presentation_id: str
    spreadsheet_id: str
    existing_charts: Mapping[str, ChartState]


def _publish_chart(
    context: _PublishContext,
    requirement: ChartRequirement,
    placeholder: Placeholder,
) -> ChartState:
    """Buat linked chart dan hapus placeholder untuk satu requirement."""
    chart_state = _api_call(
        f"Siapkan chart '{requirement.chart_key}'",
        partial(
            ensure_chart,
            context.clients.sheets,
            context.spreadsheet_id,
            requirement.chart_key,
            requirement.chart,
            context.existing_charts,
        ),
    )
    _api_call(
        f"Buat linked chart '{requirement.chart_key}'",
        partial(
            context.clients.slides.replace_chart_placeholder,
            context.presentation_id,
            placeholder,
            ChartTarget(
                spreadsheet_id=context.spreadsheet_id,
                chart_id=chart_state.chart_id,
                rect=placeholder.rect,
            ),
        ),
    )
    _api_call(
        f"Hapus placeholder '{requirement.chart_key}'",
        partial(
            context.clients.slides.delete_shape,
            context.presentation_id,
            placeholder.shape_id,
        ),
    )
    return chart_state


def publish(
    pptx_path: str | Path,
    deck: DeckIR | str | Path,
    state: SlidesState | Mapping[str, object] | str | Path | None,
    clients: PublishClients | Mapping[str, object] | Sequence[object],
    *,
    state_path: str | Path | None = None,
) -> SlidesState:
    """Upload, preflight, linked chart, lalu simpan state secara atomik."""
    source = Path(pptx_path)
    deck_ir = _coerce_deck(deck)
    state_obj = _coerce_state(state, source)
    resolved = _resolve_clients(clients)
    presentation_id = _api_call(
        "Upload dan konversi PPTX",
        lambda: resolved.drive.upload(source),
    )
    if not isinstance(presentation_id, str) or not presentation_id.strip():
        raise SlidesError("Drive tidak mengembalikan presentation ID.")
    snapshot = snapshot_from_api(
        _api_call(
            "Ambil snapshot presentasi",
            lambda: resolved.slides.get_presentation(presentation_id),
        )
    )
    requirements = chart_requirements(deck_ir)
    placements = preflight(snapshot, requirements)
    deck_title = str(deck_ir.meta.get("title", ""))
    if not deck_title.strip():
        raise SlidesError("Deck tidak memiliki meta.title untuk nama spreadsheet.")
    spreadsheet_id = _api_call(
        "Siapkan workbook chart",
        lambda: ensure_workbook(
            resolved.sheets,
            state_obj,
            spreadsheet_title(deck_title),
        ),
    )
    existing_charts = state_obj.charts if state_obj.spreadsheet_id == spreadsheet_id else {}
    context = _PublishContext(
        clients=resolved,
        presentation_id=presentation_id,
        spreadsheet_id=spreadsheet_id,
        existing_charts=existing_charts,
    )
    pending = {
        requirement.chart_key: _publish_chart(
            context,
            requirement,
            placements[requirement.chart_key],
        )
        for requirement in requirements
    }
    state_obj.presentation_id = presentation_id
    state_obj.spreadsheet_id = spreadsheet_id
    state_obj.charts = dict(sorted(pending.items()))
    destination = Path(state_path) if state_path is not None else state_obj.path
    if destination is not None:
        save_state(state_obj, destination)
    return state_obj


def _block_kind(block: BlockIR) -> str:
    kind = getattr(block, "kind", None)
    if isinstance(kind, str):
        return kind
    legacy = getattr(block, "block_type", None)
    return legacy if isinstance(legacy, str) else ""


def _coerce_deck(deck: DeckIR | str | Path) -> DeckIR:
    if isinstance(deck, str | Path):
        from ..config.loader import load_deck

        return load_deck(Path(deck))
    return deck


def _coerce_state(
    state: SlidesState | Mapping[str, object] | str | Path | None,
    pptx_path: Path,
) -> SlidesState:
    if isinstance(state, SlidesState):
        return state
    if isinstance(state, Mapping):
        return SlidesState.from_dict(state)
    if isinstance(state, str | Path):
        path = Path(state)
        if path.exists():
            return load_state(path)
        return SlidesState(deck_sha256=_file_sha256(pptx_path), path=path)
    if state is None:
        return SlidesState(deck_sha256=_file_sha256(pptx_path))
    raise SlidesError("State publisher harus SlidesState atau path state.")


def _resolve_clients(
    clients: PublishClients | Mapping[str, object] | Sequence[object],
) -> PublishClients:
    if isinstance(clients, PublishClients):
        return clients
    if isinstance(clients, Mapping):
        try:
            drive = clients["drive"]
            slides = clients["slides"]
            sheets = clients["sheets"]
        except KeyError as error:
            raise SlidesError(f"Client bundle kehilangan '{error.args[0]}'.") from error
        return PublishClients(
            drive=cast("DriveClient", drive),
            slides=cast("SlidesClient", slides),
            sheets=cast("SheetsClient", sheets),
        )
    if isinstance(clients, Sequence) and not isinstance(clients, bytes | str):
        values = tuple(clients)
        if len(values) != 3:
            raise SlidesError("Client bundle posisional wajib berisi drive, slides, sheets.")
        return PublishClients(
            drive=cast("DriveClient", values[0]),
            slides=cast("SlidesClient", values[1]),
            sheets=cast("SheetsClient", values[2]),
        )
    raise SlidesError("Client bundle publisher tidak dikenali.")


def _api_call[T](operation: str, function: Callable[[], T]) -> T:
    try:
        return function()
    except SlidesError:
        raise
    except Exception as error:
        raise SlidesError(f"{operation} gagal: {error}") from error


def _placeholders_from_slide(
    slide: Mapping[str, object],
    *,
    page_index: int,
) -> tuple[Placeholder, ...]:
    raw_placeholders = slide.get("placeholders")
    if raw_placeholders is not None:
        return _placeholders_from_list(raw_placeholders, page_index=page_index)
    elements = slide.get(
        "pageElements",
        slide.get("page_elements", slide.get("elements", ())),
    )
    if not isinstance(elements, Sequence) or isinstance(elements, bytes | str):
        raise SlidesError(f"Slide index {page_index} page elements harus berupa array.")
    placeholders: list[Placeholder] = []
    for raw_element in elements:
        element = _mapping(raw_element, context=f"slides[{page_index}].pageElements")
        name = _text_or_none(element.get("name", element.get("title")))
        description = _text_or_none(element.get("description")) or ""
        if name is None and description.startswith(CHART_PLACEHOLDER_PREFIX):
            name = description
        if name is None or not name.startswith(CHART_PLACEHOLDER_PREFIX):
            continue
        shape_id = _text_or_none(
            element.get("objectId", element.get("object_id", element.get("id")))
        )
        if shape_id is None:
            raise SlidesError(
                f"Placeholder '{name}' tidak memiliki objectId.",
                path=name,
            )
        placeholders.append(
            Placeholder(
                shape_id=shape_id,
                name=name,
                rect=_rect_from_element(element, name=name),
                description=description,
                page_index=page_index,
            )
        )
    return tuple(placeholders)


def _placeholders_from_list(
    raw: object,
    *,
    page_index: int,
) -> tuple[Placeholder, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, bytes | str):
        raise SlidesError(f"Slide index {page_index} placeholders harus berupa array.")
    result: list[Placeholder] = []
    for raw_placeholder in raw:
        if isinstance(raw_placeholder, Placeholder):
            result.append(raw_placeholder)
            continue
        mapping = _mapping(raw_placeholder, context="placeholders")
        name = _text_or_none(mapping.get("name"))
        shape_id = _text_or_none(mapping.get("shape_id", mapping.get("shapeId", mapping.get("id"))))
        if name is None or shape_id is None:
            raise SlidesError("Placeholder fake wajib memiliki name dan shape_id.")
        result.append(
            Placeholder(
                shape_id=shape_id,
                name=name,
                rect=_rect_from_element(mapping, name=name),
                description=_text_or_none(mapping.get("description")) or "",
                page_index=page_index,
            )
        )
    return tuple(result)


def _rect_from_element(
    element: Mapping[str, object],
    *,
    name: str,
) -> Rect:
    raw_rect = element.get("rect")
    if raw_rect is not None:
        return _rect_from_raw(raw_rect, name=name)
    size = element.get("size")
    if size is None:
        raise SlidesError(f"Placeholder '{name}' tidak memiliki rect atau size.")
    size_mapping = _mapping(size, context=f"placeholder '{name}'.size")
    width, width_unit = _dimension(size_mapping.get("width"), name=name)
    height, height_unit = _dimension(size_mapping.get("height"), name=name)
    transform = _mapping(
        element.get("transform", {}),
        context=f"placeholder '{name}'.transform",
    )
    scale_x = _float(transform.get("scaleX"), default=1.0)
    scale_y = _float(transform.get("scaleY"), default=1.0)
    translate_x = _float(transform.get("translateX"), default=0.0)
    translate_y = _float(transform.get("translateY"), default=0.0)
    return Rect(
        left=_emu(translate_x, unit=str(transform.get("unit", width_unit))),
        top=_emu(translate_y, unit=str(transform.get("unit", height_unit))),
        width=_emu(width * scale_x, unit=width_unit),
        height=_emu(height * scale_y, unit=height_unit),
    )


def _rect_from_raw(raw: object, *, name: str) -> Rect:
    if isinstance(raw, Rect):
        return raw
    if isinstance(raw, Mapping):
        mapping = cast("Mapping[str, object]", raw)
        return Rect(
            left=_int(mapping.get("left", mapping.get("x")), name=name),
            top=_int(mapping.get("top", mapping.get("y")), name=name),
            width=_int(mapping.get("width"), name=name),
            height=_int(mapping.get("height"), name=name),
        )
    if isinstance(raw, Sequence) and not isinstance(raw, bytes | str):
        values = tuple(raw)
        if len(values) == 4:
            left, top, width, height = (_int(value, name=name) for value in values)
            return Rect(left=left, top=top, width=width, height=height)
    raise SlidesError(f"Rect placeholder '{name}' tidak valid.")


def _dimension(raw: object, *, name: str) -> tuple[float, str]:
    if isinstance(raw, Mapping):
        mapping = cast("Mapping[str, object]", raw)
        magnitude = mapping.get("magnitude")
        unit = str(mapping.get("unit", "EMU"))
    else:
        magnitude = raw
        unit = "EMU"
    if isinstance(magnitude, bool) or not isinstance(magnitude, int | float):
        raise SlidesError(f"Placeholder '{name}' memiliki size tidak valid.")
    return float(magnitude), unit


def _int(value: object, *, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SlidesError(f"Placeholder '{name}' memiliki geometry tidak valid.")
    rounded = round(value)
    if abs(float(value) - rounded) > 1e-6:
        raise SlidesError(f"Placeholder '{name}' memiliki geometry bukan EMU bulat.")
    return int(rounded)


def _emu(value: float, *, unit: str) -> int:
    normalized = unit.strip().upper()
    if normalized == "EMU":
        return _int(value, name="rect")
    if normalized == "PT":
        return _int(value * 12700, name="rect")
    if normalized == "PX":
        return _int(value * 9525, name="rect")
    raise SlidesError(f"Unit geometry placeholder tidak didukung: {unit!r}.")


def _float(value: object, *, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    return float(value)


def _mapping(value: object, *, context: str) -> Mapping[str, object]:
    if isinstance(value, Mapping):
        return cast("Mapping[str, object]", value)
    raise SlidesError(f"{context} harus berupa objek JSON.")


def _text_or_none(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _file_sha256(path: Path) -> str:
    import hashlib

    try:
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    except OSError as error:
        raise SlidesError(f"PPTX tidak dapat dibaca untuk hash: {path}: {error}") from error


__all__ = [
    "CHART_PLACEHOLDER_PREFIX",
    "ChartRequirement",
    "DriveClient",
    "Placeholder",
    "PresentationSnapshot",
    "PublishClients",
    "Rect",
    "SlideSnapshot",
    "SlidesClient",
    "chart_requirements",
    "preflight",
    "publish",
    "snapshot_from_api",
]
