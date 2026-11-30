"""IR deck yang immutable dan deterministik."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


def _freeze_value(value: object) -> object:
    """Ubah container bersarang menjadi bentuk immutable."""
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze_value(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(item) for item in value)
    return value


def _freeze_mapping(value: Mapping[str, object]) -> Mapping[str, object]:
    """Bekukan mapping satu tingkat dan seluruh nilai bersarangnya."""
    return MappingProxyType({key: _freeze_value(item) for key, item in value.items()})


@dataclass(frozen=True, slots=True)
class SeriesIR:
    """Satu seri chart beserta nilai numeriknya."""

    name: str
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "values", tuple(float(value) for value in self.values))


@dataclass(frozen=True, slots=True)
class ChartIR:
    """Data chart native yang siap dipasang ke placeholder.

    Warna tidak disimpan di IR: chart memakai theme default PowerPoint.
    """

    kind: str
    alt: str
    categories: tuple[str, ...]
    series: tuple[SeriesIR, ...]
    unit: str | None = None
    orientation: str | None = None
    legend: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "categories", tuple(self.categories))
        object.__setattr__(self, "series", tuple(self.series))
        if self.legend is not None:
            object.__setattr__(self, "legend", tuple(self.legend))

    @property
    def legend_items(self) -> tuple[str, ...]:
        """Legend efektif: isi eksplisit, nama seri, atau kategori donut."""
        if self.legend is not None:
            return self.legend
        if self.kind == "donut":
            return self.categories
        return tuple(series.name for series in self.series)


@dataclass(frozen=True, slots=True)
class BlockIR:
    """Satu slot tervalidasi pada slide."""

    slot: str
    kind: str
    payload: Mapping[str, object]
    chart: ChartIR | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", _freeze_mapping(self.payload))


@dataclass(frozen=True, slots=True)
class TableIR:
    """Isi tabel native yang siap dipasang ke placeholder."""

    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    emphasis_column: int | None = None
    size: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "columns", tuple(self.columns))
        object.__setattr__(self, "rows", tuple(tuple(row) for row in self.rows))


@dataclass(frozen=True, slots=True)
class CardIR:
    """Satu kartu layout kartu beserta teks opsional dan bullets."""

    title: str
    body: str | None = None
    bullets: tuple[str, ...] = ()
    kicker: str | None = None
    metric: str | None = None
    metric_label: str | None = None
    source: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "bullets", tuple(self.bullets))


@dataclass(frozen=True, slots=True)
class SlideIR:
    """Satu slide tervalidasi beserta slot, kartu, dan notes."""

    slide_id: str
    layout: str
    order: int
    blocks: tuple[BlockIR, ...]
    notes: str | None = None
    cards: tuple[CardIR, ...] = ()


@dataclass(frozen=True, slots=True)
class DeckIR:
    """IR deck lengkap yang siap masuk lapisan design dan layout."""

    schema: str
    meta: Mapping[str, str]
    theme_name: str
    slides: tuple[SlideIR, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "meta", _freeze_mapping(self.meta))


__all__ = ["BlockIR", "CardIR", "ChartIR", "DeckIR", "SeriesIR", "SlideIR", "TableIR"]
