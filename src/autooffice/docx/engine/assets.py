"""Resolusi aset format untuk Pandoc pada engine DOCX generasi baru.

Aset format berada di direktori yang sama dengan ``reference.docx``: logo
sampul, ``citation.csl``, dan bibliografi bawaan. Direktori itu ikut
``--resource-path`` agar gambar relatif seperti ``logo.jpg`` ditemukan, dan
path CSL serta bibliografi dikirim sebagai flag eksplisit agar tidak bergantung
pada direktori kerja proses Pandoc.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..errors import ConfigError

__all__ = [
    "DEFAULT_BIBLIOGRAPHY",
    "DEFAULT_CSL",
    "CitationAssets",
    "format_asset_dir",
    "resolve_citation_assets",
    "resource_paths",
]

DEFAULT_BIBLIOGRAPHY = "references.bib"
DEFAULT_CSL = "citation.csl"


@dataclass(frozen=True)
class CitationAssets:
    """CSL dan bibliografi yang sudah diresolusi.

    ``csl`` berupa ``str`` bila nilainya URL ``http``/``https``; nilai lokal
    tetap berupa ``Path`` agar keberadaannya dapat diperiksa.
    """

    csl: Path | str | None = None
    bibliography: Path | None = None


def _is_url(value: str) -> bool:
    """True bila nilai CSL memakai skema URL ``http`` atau ``https``."""
    return urlsplit(value).scheme.lower() in {"http", "https"}


def format_asset_dir(reference: str | Path) -> Path:
    """Direktori aset format, yaitu parent ``reference.docx``."""
    return Path(reference).parent


def resource_paths(*directories: str | Path) -> tuple[Path, ...]:
    """Gabungkan direktori resource tanpa duplikat sesuai urutan kemunculan."""
    return tuple(dict.fromkeys(Path(directory) for directory in directories))


def _asset_value(front_matter: Mapping[str, object], key: str) -> str | None:
    """Baca nama berkas aset dari front matter dan tolak nilai kosong."""
    value = front_matter.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("CONFIG-TYPE", f"'{key}' harus teks tidak kosong")
    return value.strip()


def _resolve(value: str, directories: tuple[Path, ...]) -> Path:
    """Resolve path aset relatif ke direktori dokumen lalu direktori format."""
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    for directory in directories:
        path = directory / candidate
        if path.is_file():
            return path
    return directories[0] / candidate


def _existing(directories: tuple[Path, ...], name: str) -> Path | None:
    """Cari berkas aset bawaan pada direktori pencarian."""
    for directory in directories:
        candidate = directory / name
        if candidate.is_file():
            return candidate
    return None


def resolve_citation_assets(
    front_matter: Mapping[str, object],
    source: str | Path,
    reference: str | Path,
) -> CitationAssets:
    """Tentukan CSL dan bibliografi dari front matter atau aset format."""
    search = (Path(source).parent, format_asset_dir(reference))
    csl_value = _asset_value(front_matter, "csl")
    bibliography_value = _asset_value(front_matter, "bibliography")
    if csl_value is not None and _is_url(csl_value):
        csl: Path | str | None = csl_value
    else:
        csl = (
            _resolve(csl_value, search) if csl_value is not None else _existing(search, DEFAULT_CSL)
        )
    bibliography = (
        _resolve(bibliography_value, search)
        if bibliography_value is not None
        else _existing(search, DEFAULT_BIBLIOGRAPHY)
    )
    return CitationAssets(csl=csl, bibliography=bibliography)
