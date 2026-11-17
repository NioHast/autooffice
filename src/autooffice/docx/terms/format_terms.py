"""Daftar istilah asing tingkat format dari ``terms.yaml``.

Format dapat menyediakan ``terms.yaml`` di direktori format. Berkas ini
memuat daftar istilah yang dimiringkan otomatis pada paragraf body tanpa
memerlukan opsi ``--terms``. Skema minimalnya:

```yaml
terms:
  - survival analysis
  - machine learning
```

Setiap entri selalu dimiringkan; tidak ada kolom keputusan seperti pada
``glossary/istilah.tsv``. Berkas ini tidak menambah key di ``format.yaml``.
"""

from pathlib import Path

from ..config.common import load_yaml_mapping
from ..errors import ConfigError
from .glossary import Glossary, GlossaryEntry, GlossaryError

FORMAT_TERMS_FILENAME = "terms.yaml"
_ALLOWED_KEYS = frozenset({"terms"})


def find_format_terms(format_spec: object | None) -> Path | None:
    """Kembalikan path ``terms.yaml`` di direktori format bila berkas ada."""

    raw_path = getattr(format_spec, "path", None)
    if raw_path is None:
        return None
    try:
        candidate = Path(raw_path) / FORMAT_TERMS_FILENAME
    except TypeError:
        return None
    return candidate if candidate.is_file() else None


def load_format_terms(path: str | Path) -> Glossary:
    """Muat daftar istilah format sebagai :class:`Glossary` semua italic.

    ``terms`` wajib berupa daftar teks tidak kosong dan tidak boleh memuat
    duplikat casefold. Kunci lain ditolak agar salah ketik tidak menghasilkan
    daftar kosong yang tampak berhasil.
    """

    source = Path(path)
    try:
        data = load_yaml_mapping(source, label=FORMAT_TERMS_FILENAME)
    except ConfigError as exc:
        raise GlossaryError(
            exc.message,
            code=exc.code,
            path=exc.path,
            key=exc.key,
        ) from exc

    if "terms" not in data:
        raise GlossaryError(
            f"'{FORMAT_TERMS_FILENAME}' wajib memiliki kunci 'terms'",
            code="FORMAT-TERMS-MISSING",
            path=source,
            key="terms",
        )

    unknown = sorted(set(data) - _ALLOWED_KEYS)
    if unknown:
        raise GlossaryError(
            f"kunci tidak dikenal di {FORMAT_TERMS_FILENAME}: {', '.join(unknown)}",
            code="FORMAT-TERMS-KEY",
            path=source,
            key=unknown[0],
        )

    raw_terms = data["terms"]
    if not isinstance(raw_terms, list):
        raise GlossaryError(
            "'terms' harus berupa daftar teks",
            code="FORMAT-TERMS-TYPE",
            path=source,
            key="terms",
        )

    entries: dict[str, GlossaryEntry] = {}
    for index, value in enumerate(raw_terms, start=1):
        if not isinstance(value, str) or not value.strip():
            raise GlossaryError(
                f"terms[{index}] harus berupa teks tidak kosong",
                code="FORMAT-TERMS-ENTRY",
                path=source,
                key="terms",
            )
        term = value.strip()
        if "\n" in term or "\r" in term:
            raise GlossaryError(
                f"terms[{index}] tidak boleh memuat baris baru",
                code="FORMAT-TERMS-ENTRY",
                path=source,
                key="terms",
            )
        key = term.casefold()
        if key in entries:
            raise GlossaryError(
                f"terms[{index}] duplikat casefold: {term!r}",
                code="FORMAT-TERMS-DUPLICATE",
                path=source,
                key="terms",
            )
        entries[key] = GlossaryEntry(term=term, italic=True)

    return Glossary(entries=entries, source=source)


__all__ = [
    "FORMAT_TERMS_FILENAME",
    "find_format_terms",
    "load_format_terms",
]
