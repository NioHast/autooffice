"""Opsi render PlantUML dan pengaturan materialisasi Markdown."""

from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

from .constants import DEFAULT_TIMEOUT, MATERIALIZED_NAME, SOURCE_DATE_EPOCH

__all__ = ["RenderOptions", "RenderSettings", "resolve_settings"]


@dataclass(frozen=True, slots=True)
class RenderOptions:
    """Opsi visual yang diteruskan ke PlantUML dan ikut di-hash."""

    dpi: int = 192
    background: str = "white"

    def __post_init__(self) -> None:
        if isinstance(self.dpi, bool) or not isinstance(self.dpi, int) or self.dpi < 1:
            raise ValueError("dpi render PlantUML harus bilangan bulat positif")
        if not isinstance(self.background, str) or not self.background.strip():
            raise ValueError("background render PlantUML harus string tidak kosong")

    def as_dict(self) -> dict[str, object]:
        """Bentuk stabil untuk hash dan metadata cache."""

        return {"dpi": int(self.dpi), "background": self.background}

    def arguments(self) -> list[str]:
        """Argumen ``--skinparam`` yang dikirim ke PlantUML."""

        return [
            "--skinparam",
            f"dpi={int(self.dpi)}",
            "--skinparam",
            f"backgroundColor={self.background}",
        ]


@dataclass(frozen=True, slots=True)
class RenderSettings:
    """Pengaturan satu pemanggilan :func:`render_plantuml_text`."""

    plantuml: str | Path | None = None
    options: RenderOptions | None = None
    timeout: int = DEFAULT_TIMEOUT
    path: str | Path | None = None
    cache_dir: Path | None = None
    filename: str = MATERIALIZED_NAME
    source_date_epoch: str = SOURCE_DATE_EPOCH

    def __post_init__(self) -> None:
        if isinstance(self.timeout, bool) or not isinstance(self.timeout, int) or self.timeout < 1:
            raise ValueError("timeout render PlantUML harus bilangan bulat positif")
        if not self.filename or Path(self.filename).name != self.filename:
            raise ValueError("filename materialisasi harus nama berkas tanpa direktori")
        if not self.source_date_epoch.strip():
            raise ValueError("source_date_epoch tidak boleh kosong")


def _known_names() -> frozenset[str]:
    return frozenset(field.name for field in fields(RenderSettings))


def resolve_settings(
    settings: RenderSettings | None,
    overrides: dict[str, Any],
) -> RenderSettings:
    """Gabungkan ``RenderSettings`` dengan override kata kunci yang dikenal.

    Nama override yang tidak dikenal ditolak sebagai ``TypeError`` agar salah
    ketik tidak diabaikan diam-diam.
    """

    unknown = sorted(set(overrides) - _known_names())
    if unknown:
        raise TypeError(f"pengaturan render tidak dikenal: {', '.join(unknown)}")
    base = RenderSettings() if settings is None else settings
    if not overrides:
        return base
    return replace(base, **overrides)
