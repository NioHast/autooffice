"""Resolusi aset format untuk Pandoc pada engine DOCX generasi baru.

Aset format berada di direktori yang sama dengan ``reference.docx``: logo
sampul, ``citation.csl``, dan bibliografi bawaan. Direktori itu ikut
``--resource-path`` agar gambar relatif seperti ``logo.jpg`` ditemukan, dan
validator aset gambar memakai urutan direktori resource yang sama. Path CSL
serta bibliografi dikirim sebagai flag eksplisit agar tidak bergantung pada
direktori kerja proses Pandoc.
"""

import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..errors import ConfigError, PipelineError

__all__ = [
    "DEFAULT_BIBLIOGRAPHY",
    "DEFAULT_CSL",
    "CitationAssets",
    "document_resource_paths",
    "format_asset_dir",
    "pandoc_resource_paths",
    "resolve_citation_assets",
    "resource_paths",
    "stage_citation_assets",
]

DEFAULT_BIBLIOGRAPHY = "references.bib"
DEFAULT_CSL = "citation.csl"


@dataclass(frozen=True)
class CitationAssets:
    """CSL dan bibliografi yang sudah diresolusi.

    ``csl`` berupa ``str`` bila nilainya URL ``http``/``https``; nilai lokal
    tetap berupa ``Path`` agar keberadaannya dapat diperiksa. ``requested``
    menandai bahwa dokumen meminta pemrosesan sitasi: front matter memuat
    ``csl``/``bibliography``, atau bibliografi ditemukan di salah satu
    direktori pencarian.
    """

    csl: Path | str | None = None
    bibliography: Path | str | None = None
    requested: bool = False


def _is_url(value: str) -> bool:
    """True bila nilai CSL memakai skema URL ``http`` atau ``https``."""
    return urlsplit(value).scheme.lower() in {"http", "https"}


def format_asset_dir(reference: str | Path) -> Path:
    """Direktori aset format, yaitu parent ``reference.docx``."""
    return Path(reference).parent


def resource_paths(*directories: str | Path) -> tuple[Path, ...]:
    """Gabungkan direktori resource tanpa duplikat sesuai urutan kemunculan."""
    return tuple(dict.fromkeys(Path(directory) for directory in directories))


def document_resource_paths(
    source: str | Path,
    reference: str | Path,
) -> tuple[Path, ...]:
    """Direktori resource gambar: folder dokumen lalu direktori aset format."""
    return pandoc_resource_paths(source, reference)


def pandoc_resource_paths(
    source: str | Path,
    reference: str | Path,
    workspace: str | Path | None = None,
) -> tuple[Path, ...]:
    """Direktori resource Pandoc: workspace, folder dokumen, lalu aset format.

    Workspace materialized ikut lebih dulu karena Pandoc menerima direktori itu
    sebagai entri pertama ``--resource-path``. Validator aset gambar wajib
    memakai daftar yang sama persis agar berkas sisa workspace tidak lolos dari
    pemeriksaan.
    """
    document_dirs: tuple[str | Path, ...] = (
        Path(source).parent,
        format_asset_dir(reference),
    )
    if workspace is None:
        return resource_paths(*document_dirs)
    return resource_paths(workspace, *document_dirs)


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
    search = document_resource_paths(source, reference)
    csl_value = _asset_value(front_matter, "csl")
    bibliography_value = _asset_value(front_matter, "bibliography")
    if csl_value is not None and _is_url(csl_value):
        csl: Path | str | None = csl_value
    else:
        csl = (
            _resolve(csl_value, search) if csl_value is not None else _existing(search, DEFAULT_CSL)
        )
    if bibliography_value is not None and _is_url(bibliography_value):
        bibliography: Path | str | None = bibliography_value
    else:
        bibliography = (
            _resolve(bibliography_value, search)
            if bibliography_value is not None
            else _existing(search, DEFAULT_BIBLIOGRAPHY)
        )
    return CitationAssets(
        csl=csl,
        bibliography=bibliography,
        requested=bibliography is not None or csl_value is not None,
    )


def _copy_to_workspace(source: Path, target: Path, key: str) -> Path:
    """Salin satu aset sitasi ke workspace tanpa mengubah byte."""
    try:
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
    except OSError as error:
        raise PipelineError(
            "PIPELINE-ASSET",
            f"aset sitasi '{key}' tidak dapat disalin: {source}: {error}",
        ) from error
    return target


def stage_citation_assets(assets: CitationAssets, workspace: str | Path) -> CitationAssets:
    """Salin aset sitasi lokal ke workspace dengan nama tetap.

    Nama ``citation.csl`` dan ``references.bib`` dipilih karena deterministik
    dan sama dengan nama bawaan format. Dengan satu nama tetap, Pandoc tidak
    dapat memilih berkas lain bernama sama dari resource path pengguna.
    Aset berupa URL tidak disalin.
    """
    directory = Path(workspace)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise PipelineError(
            "PIPELINE-ASSET",
            f"workspace aset sitasi tidak dapat dibuat: {directory}: {error}",
        ) from error
    csl = assets.csl
    if isinstance(csl, Path):
        csl = _copy_to_workspace(csl, directory / DEFAULT_CSL, "csl")
    bibliography = assets.bibliography
    if isinstance(bibliography, Path):
        bibliography = _copy_to_workspace(
            bibliography,
            directory / DEFAULT_BIBLIOGRAPHY,
            "bibliography",
        )
    return CitationAssets(csl=csl, bibliography=bibliography, requested=assets.requested)
