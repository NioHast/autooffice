"""Pembaca YAML strict untuk deck."""

from collections.abc import Mapping
from pathlib import Path
from typing import Never

from ruamel.yaml import YAML
from ruamel.yaml.error import MarkedYAMLError, YAMLError

from ..errors import DECK_INPUT, DECK_SCHEMA, DECK_YAML, DeckError
from ..model.ir import DeckIR
from .schema import validate_deck

MAX_FILE_BYTES = 1024 * 1024
MAX_DEPTH = 20


def _fail(code: str, path: str, message: str) -> Never:
    """Lempar error domain dengan kode dan path."""
    raise DeckError(code, message, path=path or "$")


def _node_path(path: str, key: object) -> str:
    """Path field turunan untuk kedalaman YAML."""
    name = str(key)
    return f"{path}.{name}" if path else name


def _check_depth(
    value: object,
    *,
    path: str,
    depth: int,
    active: set[int],
) -> None:
    """Tolak kedalaman berlebih dan alias melingkar."""
    if depth > MAX_DEPTH:
        _fail(DECK_SCHEMA, path, f"kedalaman YAML melebihi batas {MAX_DEPTH}")
    if isinstance(value, Mapping):
        identity = id(value)
        if identity in active:
            _fail(DECK_SCHEMA, path, "alias YAML melingkar tidak didukung")
        active.add(identity)
        for key, item in value.items():
            _check_depth(
                item,
                path=_node_path(path, key),
                depth=depth + 1,
                active=active,
            )
        active.discard(identity)
        return
    if isinstance(value, (list, tuple)):
        identity = id(value)
        if identity in active:
            _fail(DECK_SCHEMA, path, "alias YAML melingkar tidak didukung")
        active.add(identity)
        for index, item in enumerate(value):
            _check_depth(
                item,
                path=f"{path}[{index}]" if path else f"[{index}]",
                depth=depth + 1,
                active=active,
            )
        active.discard(identity)


def _yaml_location(error: YAMLError) -> str:
    """Lokasi baris dan kolom dari error YAML."""
    if not isinstance(error, MarkedYAMLError) or error.problem_mark is None:
        return "yaml"
    mark = error.problem_mark
    return f"yaml:{mark.line + 1}:{mark.column + 1}"


def _parse_yaml(text: str) -> object:
    """Parse YAML aman tanpa duplikat kunci dan tanpa tag kustom."""
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        return loader.load(text)
    except YAMLError as error:
        raise DeckError(
            DECK_YAML,
            f"YAML tidak valid: {error}",
            path=_yaml_location(error),
        ) from error


def load_deck(path: str | Path) -> DeckIR:
    """Baca satu berkas deck dan kembalikan IR tervalidasi."""
    source = Path(path)
    try:
        size = source.stat().st_size
    except OSError as error:
        raise DeckError(
            DECK_INPUT,
            f"deck tidak dapat dibaca: {error}",
            path=str(source),
        ) from error
    if size > MAX_FILE_BYTES:
        raise DeckError(
            DECK_INPUT,
            f"ukuran deck {size} byte melebihi batas {MAX_FILE_BYTES} byte",
            path=str(source),
        )
    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise DeckError(
            DECK_INPUT,
            f"deck wajib UTF-8: {error}",
            path=str(source),
        ) from error
    except OSError as error:
        raise DeckError(
            DECK_INPUT,
            f"deck tidak dapat dibaca: {error}",
            path=str(source),
        ) from error
    value = _parse_yaml(text)
    _check_depth(value, path="", depth=1, active=set())
    return validate_deck(value)


__all__ = ["MAX_DEPTH", "MAX_FILE_BYTES", "load_deck"]
