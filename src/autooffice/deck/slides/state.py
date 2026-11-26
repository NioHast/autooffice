"""State JSON adapter Slides deck v2 yang strict dan atomik.

State hanya mencatat objek remote milik satu deck. Tidak ada token, secret,
atau path absolut di dalam payload. Semua penulisan memakai file sementara di
direktori tujuan lalu ``os.replace`` agar state lama tidak pernah setengah
tertulis.
"""

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import cast

from .errors import SlidesError

STATE_SCHEMA = "autooffice.deck-slides-state/v1"
STATE_DIRECTORY = Path(".autooffice") / "state"

_TOP_LEVEL_FIELDS = frozenset(
    {
        "schema",
        "deck_sha256",
        "presentation_id",
        "spreadsheet_id",
        "charts",
    }
)
_CHART_FIELDS = frozenset({"tab", "sheet_id", "chart_id", "data_sha256", "spec_sha256"})
_REQUIRED_CHART_FIELDS = _CHART_FIELDS - {"spec_sha256"}


def _is_absolute_path(value: str) -> bool:
    """True bila teks berbentuk path absolut Windows atau POSIX."""
    return PureWindowsPath(value).is_absolute() or PurePosixPath(value).is_absolute()


def _require_text(value: object, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SlidesError(f"State field '{field_name}' wajib berupa teks non-kosong.")
    if _is_absolute_path(value):
        raise SlidesError(f"State field '{field_name}' tidak boleh berupa path absolut.")
    return value


def _optional_text(value: object, *, field_name: str) -> str | None:
    if value is None:
        return None
    return _require_text(value, field_name=field_name)


def _require_int(value: object, *, field_name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise SlidesError(f"State field '{field_name}' wajib berupa integer >= {minimum}.")
    return value


def _require_sha256(value: object, *, field_name: str) -> str:
    text = _require_text(value, field_name=field_name)
    if len(text) != 64 or any(character not in "0123456789abcdef" for character in text):
        raise SlidesError(f"State field '{field_name}' wajib berupa SHA-256 heksadesimal.")
    return text


def _require_mapping(value: object, *, field_name: str) -> Mapping[object, object]:
    if not isinstance(value, Mapping):
        raise SlidesError(f"State field '{field_name}' harus berupa objek JSON.")
    return cast("Mapping[object, object]", value)


@dataclass(frozen=True, slots=True)
class ChartState:
    """Status remote satu chart: tab, sheet, chart object, hash data, dan hash spec.

    ``data_sha256`` dibaca untuk melewati penulisan ulang nilai yang tidak
    berubah. ``spec_sha256`` dibaca untuk memutuskan ``updateChartSpec``;
    nilainya ``None`` hanya untuk state lama sebelum field ini ada.
    """

    tab: str
    sheet_id: int
    chart_id: int
    data_sha256: str
    spec_sha256: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tab", _require_text(self.tab, field_name="tab"))
        object.__setattr__(
            self,
            "sheet_id",
            _require_int(self.sheet_id, field_name="sheet_id", minimum=0),
        )
        object.__setattr__(
            self,
            "chart_id",
            _require_int(self.chart_id, field_name="chart_id", minimum=1),
        )
        object.__setattr__(
            self,
            "data_sha256",
            _require_sha256(self.data_sha256, field_name="data_sha256"),
        )
        if self.spec_sha256 is not None:
            object.__setattr__(
                self,
                "spec_sha256",
                _require_sha256(self.spec_sha256, field_name="spec_sha256"),
            )

    def to_dict(self) -> dict[str, object]:
        """Bentuk JSON deterministik untuk satu chart."""
        return {
            "tab": self.tab,
            "sheet_id": self.sheet_id,
            "chart_id": self.chart_id,
            "data_sha256": self.data_sha256,
            "spec_sha256": self.spec_sha256,
        }

    @classmethod
    def from_dict(cls, data: object, *, chart_key: str) -> ChartState:
        """Baca satu chart dari JSON dengan field strict."""
        mapping = _require_mapping(data, field_name=f"charts.{chart_key}")
        unknown = sorted(str(key) for key in set(mapping) - _CHART_FIELDS)
        if unknown:
            raise SlidesError(
                f"State chart '{chart_key}' memuat field tidak dikenal: " + ", ".join(unknown) + "."
            )
        missing = sorted(_REQUIRED_CHART_FIELDS - set(mapping))
        if missing:
            raise SlidesError(
                f"State chart '{chart_key}' kehilangan field: " + ", ".join(missing) + "."
            )
        spec_sha256 = mapping.get("spec_sha256")
        return cls(
            tab=_require_text(mapping["tab"], field_name=f"charts.{chart_key}.tab"),
            sheet_id=_require_int(
                mapping["sheet_id"],
                field_name=f"charts.{chart_key}.sheet_id",
                minimum=0,
            ),
            chart_id=_require_int(
                mapping["chart_id"],
                field_name=f"charts.{chart_key}.chart_id",
                minimum=1,
            ),
            data_sha256=_require_sha256(
                mapping["data_sha256"],
                field_name=f"charts.{chart_key}.data_sha256",
            ),
            spec_sha256=(
                None
                if spec_sha256 is None
                else _require_sha256(
                    spec_sha256,
                    field_name=f"charts.{chart_key}.spec_sha256",
                )
            ),
        )


@dataclass(slots=True)
class SlidesState:
    """State remote satu deck tanpa token atau rahasia OAuth.

    ``path`` adalah lokasi persistensi internal dan tidak pernah ikut
    diserialisasi. Field lain mengikuti schema ``autooffice.deck-slides-state/v1``.
    """

    deck_sha256: str
    presentation_id: str | None = None
    spreadsheet_id: str | None = None
    charts: dict[str, ChartState] = field(default_factory=dict)
    schema: str = STATE_SCHEMA
    path: Path | None = field(default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        if self.schema != STATE_SCHEMA:
            raise SlidesError(f"State schema '{self.schema}' tidak dikenal; harus {STATE_SCHEMA}.")
        self.deck_sha256 = _require_sha256(self.deck_sha256, field_name="deck_sha256")
        self.presentation_id = _optional_text(self.presentation_id, field_name="presentation_id")
        self.spreadsheet_id = _optional_text(self.spreadsheet_id, field_name="spreadsheet_id")
        charts: dict[str, ChartState] = {}
        for chart_key, chart in self.charts.items():
            if not isinstance(chart_key, str) or not chart_key.strip():
                raise SlidesError("State chart harus memiliki chart key non-kosong.")
            if _is_absolute_path(chart_key):
                raise SlidesError(f"State chart key '{chart_key}' tidak boleh berupa path absolut.")
            if not isinstance(chart, ChartState):
                raise SlidesError(f"State chart '{chart_key}' bukan ChartState.")
            if chart.tab != chart_key:
                raise SlidesError(
                    f"State chart '{chart_key}' memakai tab '{chart.tab}'; tab wajib sama "
                    "dengan chart key."
                )
            charts[chart_key] = chart
        self.charts = dict(sorted(charts.items()))

    def to_dict(self) -> dict[str, object]:
        """Bentuk dict JSON sesuai urutan kontrak."""
        return {
            "schema": self.schema,
            "deck_sha256": self.deck_sha256,
            "presentation_id": self.presentation_id,
            "spreadsheet_id": self.spreadsheet_id,
            "charts": {
                chart_key: self.charts[chart_key].to_dict() for chart_key in sorted(self.charts)
            },
        }

    @classmethod
    def from_dict(cls, data: object, *, path: Path | None = None) -> SlidesState:
        """Baca state JSON dengan field strict dan tolak path absolut."""
        mapping = _require_mapping(data, field_name="state")
        unknown = sorted(str(key) for key in set(mapping) - _TOP_LEVEL_FIELDS)
        if unknown:
            raise SlidesError(
                "State Slides memuat field tidak dikenal: " + ", ".join(unknown) + "."
            )
        missing = sorted(_TOP_LEVEL_FIELDS - set(mapping))
        if missing:
            raise SlidesError("State Slides kehilangan field: " + ", ".join(missing) + ".")
        raw_charts = _require_mapping(mapping["charts"], field_name="charts")
        charts: dict[str, ChartState] = {}
        for raw_key, raw_chart in raw_charts.items():
            if not isinstance(raw_key, str) or not raw_key.strip():
                raise SlidesError("State chart harus memiliki chart key non-kosong.")
            if _is_absolute_path(raw_key):
                raise SlidesError(f"State chart key '{raw_key}' tidak boleh berupa path absolut.")
            charts[raw_key] = ChartState.from_dict(raw_chart, chart_key=raw_key)
        return cls(
            schema=_require_text(mapping["schema"], field_name="schema"),
            deck_sha256=_require_sha256(mapping["deck_sha256"], field_name="deck_sha256"),
            presentation_id=_optional_text(
                mapping["presentation_id"], field_name="presentation_id"
            ),
            spreadsheet_id=_optional_text(mapping["spreadsheet_id"], field_name="spreadsheet_id"),
            charts=charts,
            path=path,
        )


def state_path(deck_path: str | Path) -> Path:
    """Path state kanonik di samping deck: ``.autooffice/state/<stem>.json``."""
    deck = Path(deck_path)
    if not deck.stem:
        raise SlidesError(f"Path deck tidak memiliki stem: {deck}.")
    return deck.parent / STATE_DIRECTORY / f"{deck.stem}.json"


def deck_sha256(deck_path: str | Path) -> str:
    """SHA-256 isi deck sumber; perbedaan memicu sinkronisasi berikutnya."""
    path = Path(deck_path)
    try:
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    except OSError as error:
        raise SlidesError(f"Deck tidak dapat dibaca untuk hash: {path}: {error}") from error


def new_state(deck_path: str | Path) -> SlidesState:
    """State kosong untuk deck yang belum pernah di-push."""
    path = Path(deck_path)
    return SlidesState(
        deck_sha256=deck_sha256(path),
        path=state_path(path),
    )


def load_state(path: str | Path) -> SlidesState:
    """Baca state JSON; error menyebut path dan tidak menelan JSON rusak."""
    state_file = Path(path)
    try:
        text = state_file.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise SlidesError(
            f"State Slides belum ada di {state_file}; jalankan publish lebih dulu."
        ) from error
    except OSError as error:
        raise SlidesError(f"State Slides tidak dapat dibaca: {state_file}: {error}") from error
    try:
        raw: object = json.loads(text)
    except json.JSONDecodeError as error:
        raise SlidesError(f"State Slides bukan JSON valid: {state_file}: {error}") from error
    return SlidesState.from_dict(raw, path=state_file)


def save_state(state: SlidesState, path: str | Path | None = None) -> Path:
    """Tulis state secara atomik dan kembalikan path final."""
    destination = Path(path) if path is not None else state.path
    if destination is None:
        raise SlidesError("State Slides tidak memiliki path tujuan penyimpanan.")
    atomic_write_json(destination, state.to_dict())
    state.path = destination
    return destination


def atomic_write_json(path: str | Path, payload: Mapping[str, object]) -> Path:
    """Tulis JSON UTF-8 secara atomik di direktori tujuan."""
    destination = Path(path)
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise SlidesError(
            f"Direktori state tidak dapat dibuat: {destination.parent}: {error}"
        ) from error

    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    except OSError as error:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)
        raise SlidesError(f"State Slides tidak dapat ditulis: {destination}: {error}") from error
    return destination


__all__ = [
    "STATE_DIRECTORY",
    "STATE_SCHEMA",
    "ChartState",
    "SlidesState",
    "atomic_write_json",
    "deck_sha256",
    "load_state",
    "new_state",
    "save_state",
    "state_path",
]
