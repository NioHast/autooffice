"""Tes sumber tunggal direktori cache deck v2."""

from pathlib import Path

from autooffice.deck import CACHE_ROOT, OMML_SUBDIR, REQUIRED_CACHE_DIRS
from autooffice.deck.math import omml


def test_required_cache_dirs_non_empty_and_unique() -> None:
    assert REQUIRED_CACHE_DIRS == (OMML_SUBDIR,)
    assert REQUIRED_CACHE_DIRS
    assert len(set(REQUIRED_CACHE_DIRS)) == len(REQUIRED_CACHE_DIRS)


def test_modules_share_cache_root_and_subdirs(tmp_path: Path) -> None:
    assert omml.OMML_CACHE_DIR == CACHE_ROOT / OMML_SUBDIR
    assert omml.omml_cache_dir(tmp_path) == tmp_path / ".autooffice" / "cache" / "omml"
