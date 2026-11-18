"""Validasi skema front matter ``document.md``.

Skema memvalidasi tujuh kunci perilaku dokumen dan mengizinkan kunci metadata
yang sudah menjadi bagian kontrak dokumen. Kunci di luar daftar itu ditolak
dengan ``CONFIG-UNKNOWN-KEY``; nilai dengan tipe yang salah ditolak dengan
``CONFIG-TYPE``. Fungsi mengembalikan :class:`DocumentConfig` yang sudah
dinormalisasi dan tidak memutasi input.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..errors import ConfigError

__all__ = [
    "ALLOWED_FRONT_MATTER_KEYS",
    "CONFIG_KEYS",
    "DocumentConfig",
    "validate_config",
    "validate_front_matter",
]

CONFIG_KEYS = frozenset(
    {
        "glossary",
        "heading_numbering",
        "pagination",
        "tables",
        "captions",
        "lists",
        "toc",
    }
)

METADATA_KEYS = frozenset(
    {
        "title",
        "subtitle",
        "author",
        "nim",
        "lecturer",
        "lecturer_label",
        "course",
        "institution",
        "faculty",
        "year",
        "date",
        "lang",
        "structure",
        "format",
        "bibliography",
        "report_name",
        "preface",
        "abstract_id",
        "abstract_en",
        "keywords",
        "keywords_en",
    }
)

ALLOWED_FRONT_MATTER_KEYS = CONFIG_KEYS | METADATA_KEYS

HEADING_NUMBERING_VALUES = frozenset({"thesis", "arabic", "none"})
PAGINATION_VALUES = frozenset({"thesis", "footer", "none"})
TABLE_STYLE_VALUES = frozenset({"scientific", "grid"})
CAPTION_VALUES = frozenset({"on", "off"})


@dataclass(frozen=True)
class DocumentConfig:
    """Nilai perilaku dokumen yang sudah divalidasi dan dinormalisasi."""

    glossary: str | None = None
    heading_numbering: str = "thesis"
    pagination: str = "thesis"
    tables: str = "scientific"
    captions: bool = True
    lists: Mapping[str, bool] = field(default_factory=dict)
    toc: bool = False


def _type_error(key: str, expected: str) -> ConfigError:
    """Bangun error tipe untuk satu kunci front matter."""
    return ConfigError("CONFIG-TYPE", f"'{key}' harus {expected}")


def _text(value: object, key: str) -> str:
    """Validasi nilai teks."""
    if not isinstance(value, str):
        raise _type_error(key, "teks")
    return value.strip()


def _choice(value: object, key: str, allowed: frozenset[str]) -> str:
    """Validasi nilai enum dan kembalikan nilainya."""
    if not isinstance(value, str) or value not in allowed:
        choices = ", ".join(sorted(allowed))
        raise _type_error(key, f"salah satu dari: {choices}")
    return value


def _boolean(value: object, key: str) -> bool:
    """Validasi nilai boolean murni."""
    if not isinstance(value, bool):
        raise _type_error(key, "boolean")
    return value


def _captions(value: object) -> bool:
    """Normalisasi caption dari boolean atau ``on``/``off``."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value in CAPTION_VALUES:
        return value == "on"
    raise _type_error("captions", "boolean atau 'on'/'off'")


def _glossary(value: object) -> str | None:
    """Validasi tipe nama glosarium; keberadaan berkas diperiksa saat build."""
    if value is None:
        return None
    return _text(value, "glossary")


def _lists(value: object) -> Mapping[str, bool]:
    """Normalisasi daftar menjadi mapping nama ke boolean."""
    if isinstance(value, Mapping):
        result: dict[str, bool] = {}
        for item_key, item_value in value.items():
            if not isinstance(item_key, str):
                raise _type_error("lists", "mapping dengan kunci teks")
            result[item_key] = _boolean(item_value, f"lists.{item_key}")
        return result
    if isinstance(value, list | tuple):
        if not all(isinstance(item, str) for item in value):
            raise _type_error("lists", "daftar nama teks")
        return {item: True for item in value}
    raise _type_error("lists", "mapping boolean atau daftar nama")


def validate_front_matter(front_matter: Mapping[str, object]) -> DocumentConfig:
    """Validasi front matter dan kembalikan konfigurasi yang dinormalisasi."""
    unknown = sorted(str(key) for key in front_matter if str(key) not in ALLOWED_FRONT_MATTER_KEYS)
    if unknown:
        raise ConfigError(
            "CONFIG-UNKNOWN-KEY",
            f"kunci front matter tidak dikenal: {unknown[0]}",
        )
    data: dict[str, Any] = {str(key): value for key, value in front_matter.items()}
    lists_value = data.get("lists", {})
    return DocumentConfig(
        glossary=_glossary(data.get("glossary")),
        heading_numbering=_choice(
            data.get("heading_numbering", "thesis"),
            "heading_numbering",
            HEADING_NUMBERING_VALUES,
        ),
        pagination=_choice(data.get("pagination", "thesis"), "pagination", PAGINATION_VALUES),
        tables=_choice(data.get("tables", "scientific"), "tables", TABLE_STYLE_VALUES),
        captions=_captions(data.get("captions", True)),
        lists=_lists(lists_value),
        toc=_boolean(data.get("toc", False), "toc"),
    )


def validate_config(front_matter: Mapping[str, object]) -> DocumentConfig:
    """Nama alternatif :func:`validate_front_matter` untuk pemanggil pipeline."""
    return validate_front_matter(front_matter)
