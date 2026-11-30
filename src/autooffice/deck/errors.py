"""Error domain deck dengan kode stabil dan path field."""

from collections.abc import Iterator

from autooffice.errors import AutoOfficeError

DECK_SCHEMA = "DECK-SCHEMA"
DECK_UNKNOWN_KEY = "DECK-UNKNOWN-KEY"
DECK_YAML = "DECK-YAML"
DECK_INPUT = "DECK-INPUT"
DECK_COPY_RULE = "DECK-COPY-UNSUPPORTED-RULE"
DECK_TEMPLATE = "DECK-TEMPLATE"
DECK_OUTPUT = "DECK-OUTPUT"
DECK_TOOL = "DECK-TOOL"
DECK_RENDER = "DECK-RENDER"
DECK_FIT = "DECK-FIT"
DECK_FLAT = "DECK-FLAT"
DECK_SLIDES = "DECK-SLIDES"
DECK_UNSUPPORTED = "DECK-UNSUPPORTED"


class DeckError(AutoOfficeError):
    """Satu kegagalan domain deck yang membawa kode, path, dan pesan."""

    def __init__(self, code: str, message: str, *, path: str) -> None:
        self.code = code
        self.message = message
        self.path = path
        super().__init__(f"[{code}] {path}: {message}")


__all__ = [
    "DECK_COPY_RULE",
    "DECK_FIT",
    "DECK_FLAT",
    "DECK_INPUT",
    "DECK_OUTPUT",
    "DECK_RENDER",
    "DECK_SCHEMA",
    "DECK_SLIDES",
    "DECK_TEMPLATE",
    "DECK_TOOL",
    "DECK_UNKNOWN_KEY",
    "DECK_UNSUPPORTED",
    "DECK_YAML",
    "ERROR_CODES",
    "DeckError",
    "iter_error_codes",
]


ERROR_CODES: dict[str, str] = {
    "DECK-COPY-UNSUPPORTED-RULE": "Aturan copy pada konfigurasi deck tidak didukung.",
    "DECK-FIT": "Konten slide tidak muat pada area layout yang dipilih.",
    "DECK-FLAT": "Desain deck terlalu monoton secara struktural.",
    "DECK-INPUT": "Input, aset, atau referensi deck tidak ditemukan atau tidak valid.",
    "DECK-OUTPUT": "Output deck gagal ditulis atau tidak lolos verifikasi.",
    "DECK-RENDER": "Render slide atau objek deck gagal.",
    "DECK-SCHEMA": "Struktur atau nilai YAML deck tidak sesuai schema.",
    "DECK-SLIDES": "State atau transisi slide tidak valid.",
    "DECK-TEMPLATE": "Template PPTX tidak ditemukan, tidak valid, atau tidak sesuai kontrak.",
    "DECK-TOOL": "Alat eksternal yang dibutuhkan render deck tidak tersedia atau gagal.",
    "DECK-UNKNOWN-KEY": "YAML deck memuat kunci yang tidak dikenal.",
    "DECK-UNSUPPORTED": "Fitur deck yang diminta belum didukung.",
    "DECK-YAML": "YAML deck tidak dapat diparse atau diserialisasi.",
}


def iter_error_codes() -> Iterator[tuple[str, str]]:
    """Iterasi pasangan kode error deck dan artinya."""
    yield from ERROR_CODES.items()
