"""Konstanta direktori cache deck v2 yang dipakai engine dan CLI."""

from pathlib import Path

CACHE_ROOT = Path(".autooffice") / "cache"
PLANTUML_SUBDIR = "plantuml"
OMML_SUBDIR = "omml"
REQUIRED_CACHE_DIRS: tuple[str, ...] = (PLANTUML_SUBDIR, OMML_SUBDIR)


def cache_dir(deck_root: str | Path, subdir: str) -> Path:
    """Path satu subdirektori cache di bawah root deck."""
    return Path(deck_root) / CACHE_ROOT / subdir


__all__ = [
    "CACHE_ROOT",
    "OMML_SUBDIR",
    "PLANTUML_SUBDIR",
    "REQUIRED_CACHE_DIRS",
    "cache_dir",
]
