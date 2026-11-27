"""Kurasi metadata Pandoc dari front matter ``document.md``.

Front matter tidak lagi diserahkan ke Pandoc. Pipeline menulis Markdown
materialized tanpa front matter dan satu metadata file JSON yang hanya memuat
kunci yang benar-benar dibaca filter atau Pandoc: map ``captions``, map
``titles``, ``lang``, dan daftar istilah ``foreign_terms``. Status daftar isi
dikirim terpisah sebagai metadata ``autooffice-toc`` agar Pandoc tidak menulis
daftar isi bawaannya sendiri.

Kunci identitas dan konfigurasi engine seperti ``title``, ``author``, ``date``,
``toc``, ``format``, ``structure``, ``report_name``, ``bibliography``, dan
``csl`` tidak diteruskan sebagai metadata Pandoc. Bibliografi dan CSL dikirim
lewat flag Pandoc eksplisit agar path-nya tidak bergantung pada direktori kerja.
"""

import json
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from ..config.schema import CaptionConfig, DocumentConfig, TitleConfig
from ..document import parse_document
from ..errors import ConfigError, PipelineError
from ..filter.terms import TERMS_METADATA_KEY

__all__ = [
    "FORWARDED_METADATA_KEYS",
    "build_pandoc_metadata",
    "discard_metadata_file",
    "strip_front_matter",
    "toc_enabled",
    "write_metadata_file",
]

# Kunci yang sengaja diteruskan ke Pandoc; semuanya terbukti dibaca filter
# atau dipakai Pandoc untuk lokalisasi.
FORWARDED_METADATA_KEYS: tuple[str, ...] = (
    "captions",
    "titles",
    "lang",
    TERMS_METADATA_KEY,
)

_TITLE_KEYS: tuple[str, ...] = (
    "toc",
    "tables",
    "figures",
    "equations",
    "appendices",
    "bibliography",
)


def _captions_metadata(captions: CaptionConfig) -> dict[str, object]:
    """Bangun map ``captions`` lengkap tanpa label yang belum diisi."""
    payload: dict[str, object] = {
        "enabled": captions.enabled,
        "separator": captions.separator,
    }
    if captions.table_label is not None:
        payload["table"] = {"label": captions.table_label}
    if captions.figure_label is not None:
        payload["figure"] = {"label": captions.figure_label}
    if captions.equation_label is not None:
        payload["equation"] = {"label": captions.equation_label}
    return payload


def _titles_metadata(titles: TitleConfig) -> dict[str, object]:
    """Bangun map ``titles`` dari judul daftar yang sudah terisi."""
    values = {key: getattr(titles, key) for key in _TITLE_KEYS}
    return {key: value for key, value in values.items() if value is not None}


def _language(front_matter: Mapping[str, object]) -> str | None:
    """Baca ``lang`` sebagai teks yang akan dipakai Pandoc dan citeproc."""
    value = front_matter.get("lang")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("CONFIG-TYPE", "'lang' harus teks tidak kosong")
    return value.strip()


def build_pandoc_metadata(
    config: DocumentConfig,
    terms: Sequence[str] | None,
    front_matter: Mapping[str, object],
) -> dict[str, object]:
    """Susun metadata Pandoc yang dikurasi dari konfigurasi tervalidasi."""
    payload: dict[str, object] = {
        "captions": _captions_metadata(config.captions),
        "titles": _titles_metadata(config.titles),
    }
    language = _language(front_matter)
    if language is not None:
        payload["lang"] = language
    if terms is not None:
        payload[TERMS_METADATA_KEY] = list(terms)
    return payload


def toc_enabled(config: DocumentConfig) -> bool:
    """True bila filter daftar isi harus aktif untuk konfigurasi dokumen."""
    return config.toc


def write_metadata_file(payload: Mapping[str, object]) -> Path:
    """Tulis payload metadata ke berkas JSON sementara untuk Pandoc."""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".json",
            delete=False,
        ) as handle:
            json.dump(dict(payload), handle, ensure_ascii=False)
            return Path(handle.name)
    except OSError as error:
        raise PipelineError(
            "PIPELINE-METADATA",
            f"metadata Pandoc gagal ditulis: {error}",
        ) from error


def discard_metadata_file(path: Path | None) -> None:
    """Hapus metadata sementara tanpa menggagalkan build."""
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        return


def strip_front_matter(markdown: str) -> str:
    """Kembalikan body Markdown tanpa blok front matter YAML."""
    document = parse_document(markdown)
    if document.body_start == 0:
        return markdown
    return document.body
