"""Hierarki error dasar AutoOffice dan registry kode error gabungan."""

import importlib
from collections.abc import Iterator
from typing import cast

__all__ = ["ERROR_DOMAINS", "AutoOfficeError", "iter_error_codes"]

ERROR_DOMAINS: tuple[str, ...] = ("cli", "deck", "docx")


class AutoOfficeError(Exception):
    """Error dasar untuk seluruh kegagalan AutoOffice yang dapat ditampilkan."""


def _domain_registry(domain: str) -> dict[str, str]:
    """Ambil mapping kode error untuk satu nama domain."""
    if domain not in ERROR_DOMAINS:
        raise ValueError(f"domain error tidak dikenal: {domain}")
    module = importlib.import_module(f"autooffice.{domain}.errors")
    return cast(dict[str, str], vars(module)["ERROR_CODES"])


def iter_error_codes(domain: str | None = None) -> Iterator[tuple[str, str]]:
    """Iterasi pasangan kode error dan artinya dari semua registry domain.

    ``domain`` membatasi hasil ke ``cli``, ``deck``, atau ``docx``; nama domain
    lain menghasilkan ``ValueError``.
    """
    names = ERROR_DOMAINS if domain is None else (domain,)
    for name in names:
        codes = _domain_registry(name)
        for code in sorted(codes):
            yield code, codes[code]
