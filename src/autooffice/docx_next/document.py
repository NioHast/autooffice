"""Pembaca ``document.md`` dengan front matter YAML terpisah.

Modul ini hanya membaca dan memecah teks. Validasi nilai front matter menjadi
tanggung jawab :mod:`autooffice.docx_next.config.schema`, sedangkan validasi
isi dan aset menyusul di jalur pipeline.

``body_start`` adalah offset karakter pada ``source`` tepat setelah baris
penutup front matter. Slice ``source[body_start:]`` selalu menghasilkan body
Markdown tanpa front matter.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from .errors import ConfigError

__all__ = ["Document", "parse_document", "read_document"]

FRONT_MATTER_START = "---"
FRONT_MATTER_END = frozenset({"---", "..."})


@dataclass(frozen=True)
class Document:
    """Sumber Markdown lengkap, front matter terurai, dan offset body."""

    source: str
    front_matter: Mapping[str, Any]
    body_start: int

    @property
    def body(self) -> str:
        """Body Markdown tanpa blok front matter."""
        return self.source[self.body_start :]


def _yaml_error(message: str, *, path: Path | None) -> ConfigError:
    """Bangun error YAML dengan lokasi sumber bila tersedia."""
    location = f" ({path})" if path is not None else ""
    return ConfigError("CONFIG-YAML", f"{message}{location}")


def _parse_yaml(text: str, *, path: Path | None = None) -> Mapping[str, Any]:
    """Parse front matter sebagai mapping YAML aman tanpa alias atau duplikat."""
    if not text.strip():
        return {}
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        data = loader.load(text)
    except YAMLError as error:
        raise _yaml_error(f"front matter YAML tidak valid: {error}", path=path) from error
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError("CONFIG-TYPE", "front matter wajib berupa mapping YAML")
    return {str(key): value for key, value in data.items()}


def parse_document(text: str, *, path: Path | None = None) -> Document:
    """Pecah teks Markdown menjadi ``Document`` tanpa menyentuh filesystem."""
    source = text.lstrip("\ufeff")
    lines = source.splitlines(keepends=True)
    if not lines or lines[0].strip() != FRONT_MATTER_START:
        return Document(source=source, front_matter={}, body_start=0)
    for index in range(1, len(lines)):
        if lines[index].strip() in FRONT_MATTER_END:
            front_text = "".join(lines[1:index])
            body_start = sum(len(line) for line in lines[: index + 1])
            front_matter = _parse_yaml(front_text, path=path)
            return Document(source=source, front_matter=front_matter, body_start=body_start)
    raise ConfigError("DOCUMENT-FRONT-MATTER", "front matter belum ditutup dengan '---' atau '...'")


def read_document(path: str | Path) -> Document:
    """Baca ``document.md`` UTF-8 dan kembalikan ``Document``."""
    source_path = Path(path)
    try:
        text = source_path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as error:
        raise ConfigError("DOCUMENT-INPUT", f"dokumen tidak ditemukan: {source_path}") from error
    except UnicodeDecodeError as error:
        raise ConfigError("DOCUMENT-INPUT", f"dokumen harus UTF-8: {source_path}") from error
    except OSError as error:
        raise ConfigError(
            "DOCUMENT-INPUT", f"dokumen tidak dapat dibaca: {source_path}: {error}"
        ) from error
    return parse_document(text, path=source_path)
