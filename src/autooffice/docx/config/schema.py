"""Validasi skema front matter ``document.md``.

Skema memvalidasi kunci perilaku dokumen dan mengizinkan kunci metadata yang
sudah menjadi bagian kontrak dokumen. Kunci di luar daftar itu ditolak dengan
``CONFIG-UNKNOWN-KEY``; nilai dengan tipe yang salah ditolak dengan
``CONFIG-TYPE``. Label caption dan judul daftar wajib ditulis di
``document.md``; tidak ada nilai tampilan yang disediakan kode. Judul
``titles.bibliography`` wajib saat naskah memakai ``bibliography`` atau
``csl`` karena judul itu menjadi ``reference-section-title`` citeproc.

Fungsi mengembalikan :class:`DocumentConfig` yang sudah dinormalisasi dan tidak
memutasi input.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..errors import ConfigError
from ..numbering import (
    DEFAULT_HEADING_NUMBERING,
    HEADING_NUMBERING_VALUES,
)

__all__ = [
    "ALLOWED_FRONT_MATTER_KEYS",
    "CITATION_KEYS",
    "CONFIG_KEYS",
    "CaptionConfig",
    "DocumentConfig",
    "TitleConfig",
    "validate_config",
    "validate_front_matter",
]

CONFIG_KEYS = frozenset(
    {
        "glossary",
        "captions",
        "titles",
        "toc",
        "heading_numbering",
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
        "csl",
        "report_name",
        "preface",
        "abstract_id",
        "abstract_en",
        "keywords",
        "keywords_en",
    }
)

ALLOWED_FRONT_MATTER_KEYS = CONFIG_KEYS | METADATA_KEYS

# Kunci front matter yang meminta citeproc dan judul daftar pustaka.
CITATION_KEYS = frozenset({"bibliography", "csl"})

CAPTION_KEYS = frozenset({"enabled", "table", "figure", "equation", "separator"})
CAPTION_KIND_KEYS = frozenset({"label"})
TITLE_KEYS = frozenset({"toc", "tables", "figures", "equations", "appendices", "bibliography"})
CAPTION_LABEL_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
CAPTION_LABEL_RULE = (
    "label caption harus satu token: diawali huruf, lalu hanya huruf, angka, atau underscore"
)


@dataclass(frozen=True)
class CaptionConfig:
    """Label dan separator caption yang berasal dari front matter."""

    enabled: bool = True
    table_label: str | None = None
    figure_label: str | None = None
    equation_label: str | None = None
    separator: str = " "


@dataclass(frozen=True)
class TitleConfig:
    """Judul daftar yang berasal dari front matter."""

    toc: str | None = None
    tables: str | None = None
    figures: str | None = None
    equations: str | None = None
    appendices: str | None = None
    bibliography: str | None = None


@dataclass(frozen=True)
class DocumentConfig:
    """Nilai perilaku dokumen yang sudah divalidasi dan dinormalisasi."""

    glossary: str | None = None
    captions: CaptionConfig = field(default_factory=CaptionConfig)
    titles: TitleConfig = field(default_factory=TitleConfig)
    toc: bool = True
    heading_numbering: str = DEFAULT_HEADING_NUMBERING


def _type_error(key: str, expected: str) -> ConfigError:
    """Bangun error tipe untuk satu kunci front matter."""
    return ConfigError("CONFIG-TYPE", f"'{key}' harus {expected}")


def _text(value: object, key: str) -> str:
    """Validasi nilai teks."""
    if not isinstance(value, str):
        raise _type_error(key, "teks")
    return value.strip()


def _raw_text(value: object, key: str) -> str:
    """Validasi teks tanpa memangkas spasi, untuk separator."""
    if not isinstance(value, str):
        raise _type_error(key, "teks")
    return value


def _boolean(value: object, key: str) -> bool:
    """Validasi nilai boolean murni."""
    if not isinstance(value, bool):
        raise _type_error(key, "boolean")
    return value


def _captions(value: object) -> CaptionConfig:
    """Validasi blok caption dan kembalikan label yang siap dipakai."""
    if value is None:
        return _caption_config(True, None, None, None, " ")
    if isinstance(value, bool):
        return _caption_config(value, None, None, None, " ")
    if not isinstance(value, Mapping):
        raise _type_error("captions", "boolean atau mapping")
    unknown = sorted(str(key) for key in value if str(key) not in CAPTION_KEYS)
    if unknown:
        raise ConfigError(
            "CONFIG-UNKNOWN-KEY",
            f"kunci captions tidak dikenal: {unknown[0]}",
        )
    enabled = _boolean(value.get("enabled", True), "captions.enabled")
    separator_value = value.get("separator")
    separator = " " if separator_value is None else _raw_text(separator_value, "captions.separator")
    return _caption_config(
        enabled,
        _caption_label(value.get("table"), "captions.table"),
        _caption_label(value.get("figure"), "captions.figure"),
        _caption_label(value.get("equation"), "captions.equation"),
        separator,
    )


def _caption_label(value: object, key: str) -> str | None:
    """Baca satu label caption; nilai kosong dianggap belum diisi."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise _type_error(key, "mapping dengan kunci 'label'")
    unknown = sorted(str(item) for item in value if str(item) not in CAPTION_KIND_KEYS)
    if unknown:
        raise ConfigError(
            "CONFIG-UNKNOWN-KEY",
            f"kunci {key} tidak dikenal: {unknown[0]}",
        )
    raw_label = value.get("label")
    if raw_label is None:
        return None
    label = _text(raw_label, f"{key}.label")
    if not label:
        return None
    if CAPTION_LABEL_PATTERN.fullmatch(label) is None:
        raise ConfigError(
            "CONFIG-TYPE",
            f"'{key}.label' bernilai {label!r}: {CAPTION_LABEL_RULE}",
        )
    return label


def _caption_config(
    enabled: bool,
    table_label: str | None,
    figure_label: str | None,
    equation_label: str | None,
    separator: str,
) -> CaptionConfig:
    """Bangun konfigurasi caption tanpa menilai kelengkapan label."""
    return CaptionConfig(enabled, table_label, figure_label, equation_label, separator)


def _require_caption_labels(config: CaptionConfig) -> None:
    r"""Tolak caption aktif tanpa label tabel/gambar dan label duplikat.

    Label persamaan opsional di schema karena hanya dibutuhkan saat dokumen
    memuat persamaan tampilan; filter persamaan menolak build bila label itu
    hilang. Label unik tanpa membedakan huruf besar-kecil karena menjadi
    identifier ``SEQ``/``TOC \\c``.
    """
    missing = [
        name
        for name, value in (
            ("table.label", config.table_label),
            ("figure.label", config.figure_label),
        )
        if value is None
    ]
    if config.enabled and missing:
        raise ConfigError(
            "CAPTION-CONFIG",
            f"label caption wajib diisi: {', '.join(missing)}",
        )
    seen: dict[str, str] = {}
    for name, value in (
        ("table.label", config.table_label),
        ("figure.label", config.figure_label),
        ("equation.label", config.equation_label),
    ):
        if value is None:
            continue
        key = value.casefold()
        if key in seen:
            raise ConfigError(
                "CAPTION-CONFIG",
                f"label caption duplikat: {seen[key]} dan {name} sama-sama {value!r}",
            )
        seen[key] = name


def _titles(value: object) -> TitleConfig:
    """Validasi blok judul daftar dan simpan teksnya."""
    if value is None:
        return TitleConfig()
    if not isinstance(value, Mapping):
        raise _type_error("titles", "mapping")
    unknown = sorted(str(key) for key in value if str(key) not in TITLE_KEYS)
    if unknown:
        raise ConfigError(
            "CONFIG-UNKNOWN-KEY",
            f"kunci titles tidak dikenal: {unknown[0]}",
        )
    return TitleConfig(
        toc=_title_text(value.get("toc"), "toc"),
        tables=_title_text(value.get("tables"), "tables"),
        figures=_title_text(value.get("figures"), "figures"),
        equations=_title_text(value.get("equations"), "equations"),
        appendices=_title_text(value.get("appendices"), "appendices"),
        bibliography=_title_text(value.get("bibliography"), "bibliography"),
    )


def _title_text(value: object, key: str) -> str | None:
    """Baca satu judul daftar; nilai kosong atau bukan teks ditolak."""
    if value is None:
        return None
    title = _text(value, f"titles.{key}")
    if not title:
        raise ConfigError("CONFIG-TYPE", f"'titles.{key}' harus teks tidak kosong")
    return title


def _glossary(value: object) -> str | None:
    """Validasi tipe nama glosarium; keberadaan berkas diperiksa saat build."""
    if value is None:
        return None
    return _text(value, "glossary")


def _heading_numbering(value: object) -> str:
    """Validasi mode penomoran heading dari daftar nilai yang didukung."""
    if value is None:
        return DEFAULT_HEADING_NUMBERING
    mode = _text(value, "heading_numbering").casefold()
    if mode not in HEADING_NUMBERING_VALUES:
        choices = ", ".join(HEADING_NUMBERING_VALUES)
        raise ConfigError(
            "CONFIG-TYPE",
            f"'heading_numbering' harus salah satu dari: {choices}; ditemukan {mode!r}",
        )
    return mode


def validate_front_matter(front_matter: Mapping[str, object]) -> DocumentConfig:
    """Validasi front matter dan kembalikan konfigurasi yang dinormalisasi."""
    unknown = sorted(str(key) for key in front_matter if str(key) not in ALLOWED_FRONT_MATTER_KEYS)
    if unknown:
        raise ConfigError(
            "CONFIG-UNKNOWN-KEY",
            f"kunci front matter tidak dikenal: {unknown[0]}",
        )
    data: dict[str, Any] = {str(key): value for key, value in front_matter.items()}
    titles = _titles(data.get("titles"))
    captions = _captions(data.get("captions"))
    toc = _boolean(data.get("toc", True), "toc")
    glossary = _glossary(data.get("glossary"))
    heading_numbering = _heading_numbering(data.get("heading_numbering"))
    _require_caption_labels(captions)
    if toc and titles.toc is None:
        raise ConfigError(
            "TOC-TITLE",
            "judul daftar isi wajib diisi di 'titles.toc'",
        )
    if any(data.get(key) is not None for key in CITATION_KEYS) and titles.bibliography is None:
        raise ConfigError(
            "BIBLIOGRAPHY-TITLE",
            "judul daftar pustaka wajib diisi di 'titles.bibliography'",
        )
    return DocumentConfig(
        glossary=glossary,
        captions=captions,
        titles=titles,
        toc=toc,
        heading_numbering=heading_numbering,
    )


def validate_config(front_matter: Mapping[str, object]) -> DocumentConfig:
    """Nama alternatif :func:`validate_front_matter` untuk pemanggil pipeline."""
    return validate_front_matter(front_matter)
