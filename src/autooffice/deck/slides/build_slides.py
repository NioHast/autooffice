"""Orkestrasi build PPTX native lalu publish ke Google Slides.

Modul ini menyatukan tiga langkah yang sebelumnya terpisah: build PPTX native
deterministik, pembentukan variant Slides (chart placeholder dan math PNG),
lalu publish satu arah. State hanya ditulis oleh ``publish`` setelah seluruh
panggilan API berhasil.
"""

import shutil
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from ..config.loader import load_deck
from ..render.build import build_deck
from ..validation import require_valid_deck
from .charts import SheetsClient
from .errors import SlidesError
from .publish import (
    DriveClient,
    PublishClients,
    SlidesClient,
    publish,
)
from .state import SlidesState, deck_sha256, load_state, new_state
from .state import state_path as default_state_path
from .variant import DEFAULT_VARIANT_SUFFIX, build_slides_variant_result

PRESENTATION_URL = "https://docs.google.com/presentation/d/{presentation_id}/edit"


@dataclass(frozen=True, slots=True)
class SlidesClients:
    """Bundle client Drive, Slides, dan Sheets untuk satu operasi publish."""

    drive: DriveClient
    slides: SlidesClient
    sheets: SheetsClient


@dataclass(frozen=True, slots=True)
class SlidesOptions:
    """Konfigurasi satu build Slides agar signature tetap ringkas."""

    theme: str | None = None
    keep: bool = False
    state_path: Path | None = None
    clients: SlidesClients | None = None


@dataclass(frozen=True, slots=True)
class SlidesResult:
    """Hasil build Slides: presentasi remote, state, warning, dan durasi."""

    presentation_id: str
    presentation_url: str
    state_path: Path
    warnings: tuple[str, ...] = ()
    duration_ms: int = 0
    state: SlidesState | None = field(default=None, repr=False, compare=False)
    work_dir: Path | None = field(default=None, repr=False, compare=False)
    pptx_path: Path | None = field(default=None, repr=False, compare=False)

    @property
    def url(self) -> str:
        """Alias URL presentasi untuk pemanggil yang memakai nama pendek."""
        return self.presentation_url

    @property
    def duration(self) -> int:
        """Durasi build dalam milidetik, sama dengan ``duration_ms``."""
        return self.duration_ms


def presentation_url(presentation_id: str) -> str:
    """URL edit Google Slides untuk satu presentation ID."""
    value = presentation_id.strip()
    if not value:
        raise SlidesError("Presentation ID kosong; URL Slides tidak dapat dibentuk.")
    return PRESENTATION_URL.format(presentation_id=value)


def _prepare_state(
    source: Path,
    state_path: str | Path | None,
) -> tuple[SlidesState, Path]:
    """Muat state lama atau bentuk state baru dengan hash deck sumber."""
    destination = Path(state_path) if state_path is not None else default_state_path(source)
    if destination.exists():
        loaded = load_state(destination)
        state = SlidesState.from_dict(loaded.to_dict(), path=destination)
    else:
        state = new_state(source)
    state.deck_sha256 = deck_sha256(source)
    state.path = destination
    return state, destination


def _publish_clients(
    clients: object,
) -> PublishClients | Mapping[str, object] | Sequence[object]:
    """Ubah bundle lokal menjadi kontrak publisher tanpa membocorkan tipe."""
    if isinstance(clients, PublishClients):
        return clients
    if isinstance(clients, Mapping):
        return cast("Mapping[str, object]", clients)
    if isinstance(clients, Sequence) and not isinstance(clients, bytes | str):
        return cast("Sequence[object]", clients)
    drive = getattr(clients, "drive", None)
    slides = getattr(clients, "slides", None)
    sheets = getattr(clients, "sheets", None)
    if drive is None or slides is None or sheets is None:
        raise SlidesError("Bundle client Slides wajib memuat drive, slides, dan sheets.")
    return PublishClients(
        drive=cast("DriveClient", drive),
        slides=cast("SlidesClient", slides),
        sheets=cast("SheetsClient", sheets),
    )


def _workspace(output_dir: Path, stem: str) -> Path:
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise SlidesError(
            f"Direktori output Slides tidak dapat dibuat: {output_dir}: {error}",
            path=str(output_dir),
        ) from error
    try:
        return Path(tempfile.mkdtemp(prefix=f".{stem}-slides-", dir=output_dir))
    except OSError as error:
        raise SlidesError(
            f"Workspace Slides tidak dapat dibuat di {output_dir}: {error}",
            path=str(output_dir),
        ) from error


def _resolved_options(
    options: SlidesOptions | None,
) -> tuple[SlidesOptions, SlidesClients]:
    """Validasi opsi build dan pastikan bundle client tersedia."""
    resolved = SlidesOptions() if options is None else options
    if not isinstance(resolved, SlidesOptions):
        raise SlidesError("Opsi build Slides wajib berupa SlidesOptions.")
    clients = resolved.clients
    if clients is None:
        raise SlidesError("SlidesOptions.clients wajib diisi untuk build Slides.")
    return resolved, clients


def build_slides(
    source: Path,
    output_dir: Path,
    options: SlidesOptions | None = None,
) -> SlidesResult:
    """Bangun deck YAML, bentuk variant Slides, lalu publish ke Google Slides.

    Workspace sementara berada di bawah ``output_dir`` dan dihapus pada
    ``finally`` kecuali ``options.keep=True``. State tidak disimpan bila build
    atau publish gagal karena ``publish`` baru menulis state setelah semua
    operasi API selesai.
    """
    resolved, clients = _resolved_options(options)
    started = time.perf_counter()
    source_path = Path(source)
    output = Path(output_dir)
    deck = load_deck(source_path)
    require_valid_deck(deck, source_path, theme=resolved.theme)
    state, destination = _prepare_state(source_path, resolved.state_path)
    workspace = _workspace(output, source_path.stem)
    try:
        native = build_deck(
            source_path,
            workspace / f"{source_path.stem}.pptx",
            theme=resolved.theme,
            keep=True,
        )
        variant = build_slides_variant_result(
            native.output,
            workspace / f"{source_path.stem}{DEFAULT_VARIANT_SUFFIX}",
            deck,
        )
        published = publish(
            variant.path,
            deck,
            state,
            _publish_clients(clients),
            state_path=destination,
        )
        presentation_id = published.presentation_id
        if not isinstance(presentation_id, str) or not presentation_id.strip():
            raise SlidesError("Publish tidak mengembalikan presentation ID.")
        return SlidesResult(
            presentation_id=presentation_id,
            presentation_url=presentation_url(presentation_id),
            state_path=destination,
            warnings=tuple(dict.fromkeys((*native.warnings, *variant.warnings))),
            duration_ms=int((time.perf_counter() - started) * 1000),
            state=published,
            work_dir=workspace if resolved.keep else None,
            pptx_path=native.output if resolved.keep else None,
        )
    finally:
        if not resolved.keep:
            shutil.rmtree(workspace, ignore_errors=True)


__all__ = [
    "PRESENTATION_URL",
    "SlidesClients",
    "SlidesOptions",
    "SlidesResult",
    "build_slides",
    "presentation_url",
]
