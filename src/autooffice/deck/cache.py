"""Konstanta direktori cache deck v2 yang dipakai engine dan CLI."""

from pathlib import Path

CACHE_ROOT = Path(".autooffice") / "cache"
OMML_SUBDIR = "omml"
REQUIRED_CACHE_DIRS: tuple[str, ...] = (OMML_SUBDIR,)


def cache_dir(deck_root: str | Path, subdir: str) -> Path:
    """Path satu subdirektori cache di bawah root deck."""
    return Path(deck_root) / CACHE_ROOT / subdir


__all__ = [
    "CACHE_ROOT",
    "OMML_SUBDIR",
    "REQUIRED_CACHE_DIRS",
    "cache_dir",
]
