"""Render paragraf math deck v2 menjadi PNG untuk Google Slides.

Teks non-math tetap dirender sebagai teks biasa. Math inline/display memakai
mathtext matplotlib. Bila ekspresi di luar subset mathtext, hasilnya adalah
gambar teks polos tanpa ``$`` beserta ``warning``, bukan exception.
"""

import io
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import matplotlib
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import is_color_like
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, fontManager

from ..errors import DECK_SLIDES, DeckError
from .text import Segment, split_math

BASE_DPI = 100
OUTPUT_DPI = 200
FONT_SIZE = 18.0
PADDING_POINTS = 4.0
TRANSPARENT = True
FONT_PACKAGE = "autooffice.assets.fonts.liberation-sans"
FONT_RESOURCE = "LiberationSans-Regular.ttf"
FONT_FAMILY = "Liberation Sans"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True, slots=True)
class MathImageResult:
    """Hasil render satu paragraf math atau fallback teks polos."""

    png: bytes
    width: int
    height: int
    warning: str | None = None
    text: str = ""

    @property
    def image(self) -> bytes:
        """Alias byte PNG untuk pemanggil yang memakai nama ``image``."""
        return self.png

    @property
    def data(self) -> bytes:
        """Alias byte PNG untuk pemanggil yang memakai nama ``data``."""
        return self.png

    @property
    def is_fallback(self) -> bool:
        """True bila math gagal dan hasilnya adalah teks polos."""
        return self.warning is not None


_FONT_REGISTERED = False


def _font_path() -> Path | None:
    try:
        resource = resources.files(FONT_PACKAGE).joinpath(FONT_RESOURCE)
        with resources.as_file(resource) as path:
            return Path(path)
    except FileNotFoundError, ModuleNotFoundError, OSError:
        return None


def _font_properties(size: float) -> FontProperties:
    global _FONT_REGISTERED
    path = _font_path()
    if path is not None and path.is_file():
        if not _FONT_REGISTERED:
            fontManager.addfont(str(path))
            _FONT_REGISTERED = True
        return FontProperties(family=FONT_FAMILY, size=size)
    return FontProperties(size=size)


def _math_rc() -> Any:
    return {
        "mathtext.fontset": "custom",
        "mathtext.rm": FONT_FAMILY,
        "mathtext.it": FONT_FAMILY,
        "mathtext.bf": f"{FONT_FAMILY}:bold",
        "mathtext.default": "regular",
    }


def _measure(text: str, properties: FontProperties) -> tuple[float, float]:
    """Ukur teks dalam inci pada BASE_DPI."""
    figure = Figure(figsize=(1.0, 1.0), dpi=BASE_DPI)
    canvas = FigureCanvasAgg(figure)
    artist = figure.text(0.0, 0.0, text, fontproperties=properties)
    canvas.draw()  # type: ignore[no-untyped-call]
    try:
        renderer = canvas.get_renderer()  # type: ignore[no-untyped-call]
        bbox = artist.get_window_extent(renderer=renderer)
    finally:
        figure.clear()
    width = bbox.width / BASE_DPI
    height = bbox.height / BASE_DPI
    if width <= 0 or height <= 0:
        raise ValueError("mathtext menghasilkan ukuran nol")
    return width, height


def _render(
    text: str,
    *,
    color: str,
    font_size: float,
    dpi: int,
) -> tuple[bytes, int, int]:
    properties = _font_properties(font_size)
    padding = PADDING_POINTS / 72.0
    with matplotlib.rc_context(_math_rc()):
        width_in, height_in = _measure(text, properties)
        width_in += 2 * padding
        height_in += 2 * padding
        figure = Figure(figsize=(width_in, height_in), dpi=dpi)
        FigureCanvasAgg(figure)
        figure.patch.set_alpha(0.0)
        figure.text(
            padding / width_in,
            padding / height_in,
            text,
            fontproperties=properties,
            va="bottom",
            ha="left",
            color=color,
        )
        stream = io.BytesIO()
        try:
            figure.savefig(
                stream,
                format="png",
                dpi=dpi,
                transparent=TRANSPARENT,
                metadata={"Software": "AutoOffice"},
            )
        finally:
            figure.clear()
    data = stream.getvalue()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("matplotlib tidak menghasilkan PNG valid")
    width, height = _png_size(data)
    return data, width, height


def _png_size(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or not data.startswith(PNG_SIGNATURE):
        raise ValueError("PNG tidak valid")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if width <= 0 or height <= 0:
        raise ValueError("PNG memiliki ukuran tidak valid")
    return width, height


def plain_text(text: str) -> str:
    """Teks tanpa delimiter math, dipakai juga sebagai alt text gambar."""
    value = text.replace("\\$", "").replace("$", "")
    return value if value.strip() else " "


def _mathtext_source(text: str) -> str:
    """Ubah ``$$...$$`` menjadi math inline yang dipahami mathtext."""
    segments: tuple[Segment, ...] = split_math(text)
    parts: list[str] = []
    for segment in segments:
        if segment.kind == "text":
            parts.append(segment.value.replace("$", "\\$"))
        else:
            parts.append(f"${segment.value}$")
    return "".join(parts)


def _render_plain(
    text: str,
    *,
    color: str,
    font_size: float,
    dpi: int,
) -> tuple[bytes, int, int]:
    plain = plain_text(text)
    try:
        return _render(plain, color=color, font_size=font_size, dpi=dpi)
    except (ValueError, TypeError, RuntimeError, KeyError, IndexError, OSError) as error:
        raise DeckError(
            DECK_SLIDES,
            f"Render teks polos juga gagal: {error}",
            path="math.text",
        ) from error


def render_math_image(
    text: str,
    *,
    color: str,
    font_size: float = FONT_SIZE,
    dpi: int = OUTPUT_DPI,
) -> MathImageResult:
    """Render satu paragraf menjadi PNG math; fallback polos bila math gagal.

    ``color`` wajib berupa warna matplotlib valid dan seharusnya berasal dari
    ``ThemeColors.ink`` tema deck agar teks math menyatu dengan isi slide.
    """
    if not isinstance(text, str):
        raise DeckError(DECK_SLIDES, "Teks math wajib berupa string.", path="math.text")
    if not isinstance(color, str) or not color.strip() or not is_color_like(color):
        raise DeckError(
            DECK_SLIDES,
            "Warna math wajib berupa warna matplotlib yang valid.",
            path="math.color",
        )
    if dpi <= 0:
        raise DeckError(DECK_SLIDES, "DPI math wajib positif.", path="math.dpi")
    warning: str | None = None
    rendered_text = text
    try:
        source = _mathtext_source(text)
        data, width, height = _render(
            source,
            color=color,
            font_size=font_size,
            dpi=dpi,
        )
    except DeckError as error:
        warning = f"math tidak dapat diparse; memakai teks polos: {error.message}"
        data, width, height = _render_plain(
            text,
            color=color,
            font_size=font_size,
            dpi=dpi,
        )
        rendered_text = plain_text(text)
    except (ValueError, TypeError, RuntimeError, KeyError, IndexError, OSError) as error:
        warning = f"mathtext gagal; memakai teks polos: {error}"
        data, width, height = _render_plain(
            text,
            color=color,
            font_size=font_size,
            dpi=dpi,
        )
        rendered_text = plain_text(text)
    if not data.startswith(PNG_SIGNATURE) or width <= 0 or height <= 0:
        raise DeckError(
            DECK_SLIDES,
            "Render math menghasilkan PNG tidak valid.",
            path="math.text",
        )
    return MathImageResult(
        png=data,
        width=width,
        height=height,
        warning=warning,
        text=rendered_text,
    )


render_paragraph = render_math_image

__all__ = [
    "BASE_DPI",
    "FONT_FAMILY",
    "FONT_SIZE",
    "OUTPUT_DPI",
    "PNG_SIGNATURE",
    "MathImageResult",
    "plain_text",
    "render_math_image",
    "render_paragraph",
]
