"""Transformasi caption tabel dan gambar.

Filter menelusuri AST secara topdown, menghitung bab dari ``Header`` level 1,
lalu menulis prefix ``label separator bab.urut`` pada caption ``Table`` dan
``Figure``. Counter setiap jenis direset pada bab baru. Caption di dalam sel
tabel dilewati agar logo atau tanda tangan tidak menerima nomor, dan isi
``Code``, ``CodeBlock``, serta ``Math`` tidak pernah diubah.

Label dan separator dibaca dari metadata ``captions``. Nilai boolean memakai
label bawaan, sedangkan map mendukung ``captions.table.label``,
``captions.figure.label``, dan ``captions.separator``. Caption sumber wajib
judul saja: label dan nomor yang sudah tertulis di ``document.md`` ditolak
dengan ``CAPTION-TEXT-PREFIX``.
"""

import copy
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..errors import FilterError
from . import meta

__all__ = ["apply"]

_DEFAULT_LABELS: Mapping[str, str] = {"table": "Tabel", "figure": "Gambar"}
_DEFAULT_SEPARATOR = " "
_ENGLISH_LABELS: tuple[str, ...] = ("Table", "Figure")
_CONFIG_KEYS = frozenset({"table", "figure", "separator"})
_LABEL_KEYS = frozenset({"label"})
_PLAIN_BLOCKS = frozenset({"Para", "Plain"})
_LITERAL_NODES = frozenset({"Code", "CodeBlock", "Math", "RawBlock", "RawInline"})


@dataclass(frozen=True)
class _CaptionConfig:
    """Label dan separator caption yang sudah divalidasi."""

    enabled: bool
    labels: Mapping[str, str]
    separator: str


@dataclass
class _State:
    """Bab aktif dan jumlah caption per jenis selama traversal."""

    chapter: int | None = None
    counts: dict[str, int] = field(default_factory=dict)


def _default_config(enabled: bool) -> _CaptionConfig:
    """Bangun konfigurasi caption dengan label bawaan."""
    return _CaptionConfig(enabled, dict(_DEFAULT_LABELS), _DEFAULT_SEPARATOR)


def _is_map_node(value: object) -> bool:
    """True bila nilai metadata berupa map, bukan node teks lain."""
    return isinstance(value, Mapping) and value.get("t") in {None, "MetaMap"}


def _label_config(value: object, kind: str) -> str:
    """Baca satu label caption dari metadata dan tolak bentuk tak dikenal."""
    if value is None:
        return _DEFAULT_LABELS[kind]
    if _is_map_node(value):
        items = meta.as_map(value)
        unknown = sorted(set(items) - _LABEL_KEYS)
        if unknown:
            raise FilterError(
                "CAPTION-CONFIG",
                f"kunci label caption '{kind}' tidak dikenal: {unknown[0]}",
            )
        value = items.get("label")
        if value is None:
            raise FilterError("CAPTION-CONFIG", f"label caption '{kind}' tidak dikenal")
    label = meta.as_text(value)
    if not label:
        raise FilterError("CAPTION-CONFIG", f"label caption '{kind}' kosong")
    return label


def _config_from_map(values: Mapping[str, object]) -> _CaptionConfig:
    """Bangun konfigurasi dari ``MetaMap`` caption."""
    unknown = sorted(set(values) - _CONFIG_KEYS)
    if unknown:
        raise FilterError("CAPTION-CONFIG", f"kunci caption tidak dikenal: {unknown[0]}")
    labels = {
        "table": _label_config(values.get("table"), "table"),
        "figure": _label_config(values.get("figure"), "figure"),
    }
    separator = meta.as_text(values.get("separator"))
    if not separator:
        separator = _DEFAULT_SEPARATOR
    return _CaptionConfig(True, labels, separator)


def _caption_config(document: Mapping[str, Any], context: Mapping[str, object]) -> _CaptionConfig:
    """Baca metadata ``captions`` dari konteks atau dokumen."""
    supplied = context.get("metadata")
    metadata = (
        supplied
        if isinstance(supplied, Mapping) and supplied.get("captions") is not None
        else document.get("meta")
    )
    raw = meta.get(metadata, "captions")
    if raw is None:
        return _default_config(True)
    if isinstance(raw, bool):
        return _default_config(raw)
    if not isinstance(raw, Mapping):
        raise FilterError("CAPTION-CONFIG", "captions harus boolean atau MetaMap")
    tag = raw.get("t")
    if tag == "MetaBool":
        value = raw.get("c")
        if not isinstance(value, bool):
            raise FilterError("CAPTION-CONFIG", "nilai captions bukan boolean")
        return _default_config(value)
    if tag not in {None, "MetaMap"}:
        raise FilterError("CAPTION-CONFIG", f"node captions tidak dikenal: {tag}")
    return _config_from_map(meta.as_map(raw))


def _next_number(state: _State, kind: str) -> int:
    """Naikkan counter satu jenis caption dan kembalikan nomor barunya."""
    state.counts[kind] = state.counts.get(kind, 0) + 1
    return state.counts[kind]


def _source_prefix_pattern(config: _CaptionConfig) -> re.Pattern[str]:
    """Bangun pola label dan nomor yang tidak boleh muncul di caption sumber."""
    labels = {*config.labels.values(), *_DEFAULT_LABELS.values(), *_ENGLISH_LABELS}
    ordered = sorted(labels, key=lambda value: (-len(value), value.casefold()))
    alternation = "|".join(re.escape(label) for label in ordered)
    return re.compile(
        rf"^\s*(?P<label>{alternation})(?![A-Za-z0-9_])[\W_]*"
        r"(?P<number>\d+(?:\.\d+)*)(?![A-Za-z0-9_])(?!\.\d)",
        re.IGNORECASE,
    )


def _source_prefix(text: str, config: _CaptionConfig) -> str | None:
    """Kembalikan prefix label dan nomor pada caption sumber, bila ada."""
    match = _source_prefix_pattern(config).match(text)
    return None if match is None else match.group(0).strip()


def _first_text_block(blocks: list[Any]) -> dict[str, Any] | None:
    """Cari blok ``Para`` atau ``Plain`` pertama yang memiliki inline."""
    for block in blocks:
        if not isinstance(block, dict) or block.get("t") not in _PLAIN_BLOCKS:
            continue
        inlines = block.get("c")
        if isinstance(inlines, list) and inlines:
            return block
    return None


def _prepend_prefix(blocks: list[Any], prefix: str, kind: str) -> None:
    """Sisipkan prefix sebagai inline pertama tanpa menyentuh teks lain."""
    target = _first_text_block(blocks)
    if target is None:
        raise FilterError("CAPTION-NODE", f"caption {kind} tidak memiliki blok teks")
    inlines = target.get("c")
    if not isinstance(inlines, list):
        raise FilterError("CAPTION-NODE", f"caption {kind} memiliki inline tidak valid")
    target["c"] = [{"t": "Str", "c": prefix}, {"t": "Space", "c": []}, *inlines]


def _caption_blocks(caption: object, kind: str) -> list[Any]:
    """Kembalikan daftar blok dari caption bertag maupun pasangan Pandoc."""
    if isinstance(caption, Mapping):
        tag = caption.get("t")
        if tag != "Caption":
            raise FilterError("CAPTION-NODE", f"caption {kind} bertag {tag!r}")
        content = caption.get("c")
    elif isinstance(caption, list):
        content = caption
    else:
        raise FilterError("CAPTION-NODE", f"caption {kind} bukan objek")
    if not isinstance(content, list) or len(content) < 2:
        raise FilterError("CAPTION-NODE", f"caption {kind} tidak memiliki blok")
    blocks = content[1]
    if not isinstance(blocks, list):
        raise FilterError("CAPTION-NODE", f"caption {kind} bukan daftar blok")
    return blocks


def _process_caption(
    caption: object,
    state: _State,
    kind: str,
    config: _CaptionConfig,
    in_table: bool,
) -> None:
    """Berikan prefix nomor pada satu node ``Caption`` bila diperlukan."""
    if in_table:
        return
    blocks = _caption_blocks(caption, kind)
    text = meta.as_text({"t": "MetaBlocks", "c": blocks})
    if not text.strip():
        return
    source_prefix = _source_prefix(text, config)
    if source_prefix is not None:
        raise FilterError(
            "CAPTION-TEXT-PREFIX",
            f"caption {kind} '{text}' memuat prefix '{source_prefix}'; "
            "tulis judul saja tanpa label dan nomor",
        )
    if state.chapter is None:
        raise FilterError("CAPTION-NUMBER", f"caption {kind} muncul sebelum Header level 1")
    number = _next_number(state, kind)
    prefix = f"{config.labels[kind]}{config.separator}{state.chapter}.{number}"
    _prepend_prefix(blocks, prefix, kind)


def _process_table(
    table: Mapping[str, Any],
    state: _State,
    config: _CaptionConfig,
    in_table: bool,
) -> None:
    """Tangani caption tabel lalu telusuri isi sel dengan penanda tabel."""
    content = table.get("c")
    if not isinstance(content, list):
        if in_table:
            return
        raise FilterError("CAPTION-NODE", "node Table tidak memiliki isi")
    if not in_table:
        if len(content) < 2:
            raise FilterError("CAPTION-NODE", "node Table tidak memiliki caption")
        _process_caption(content[1], state, "table", config, False)
    _visit(content[2:], state, config, True)


def _process_figure(
    figure: Mapping[str, Any],
    state: _State,
    config: _CaptionConfig,
    in_table: bool,
) -> None:
    """Tangani caption gambar lalu telusuri blok di dalam gambar."""
    content = figure.get("c")
    if not isinstance(content, list):
        if in_table:
            return
        raise FilterError("CAPTION-NODE", "node Figure tidak memiliki isi")
    if not in_table:
        if len(content) < 2:
            raise FilterError("CAPTION-NODE", "node Figure tidak memiliki caption")
        _process_caption(content[1], state, "figure", config, False)
    if len(content) > 2:
        _visit(content[2], state, config, in_table)


def _process_header(header: Mapping[str, Any], state: _State, in_table: bool) -> None:
    """Naikkan nomor bab pada ``Header`` level 1 di luar sel tabel."""
    if in_table:
        return
    content = header.get("c")
    if not isinstance(content, list) or not content:
        return
    level = content[0]
    if isinstance(level, bool) or not isinstance(level, int) or level != 1:
        return
    state.chapter = 1 if state.chapter is None else state.chapter + 1
    state.counts.clear()


def _visit(value: object, state: _State, config: _CaptionConfig, in_table: bool) -> None:
    """Telusuri node blok secara topdown dan proses tabel, gambar, serta header."""
    if isinstance(value, list):
        for item in value:
            _visit(item, state, config, in_table)
        return
    if not isinstance(value, Mapping):
        return
    tag = value.get("t")
    if tag == "Header":
        _process_header(value, state, in_table)
        return
    if tag == "Table":
        _process_table(value, state, config, in_table)
        return
    if tag == "Figure":
        _process_figure(value, state, config, in_table)
        return
    if tag in _LITERAL_NODES:
        return
    for child in value.values():
        _visit(child, state, config, in_table)


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Terapkan prefix caption pada seluruh tabel dan gambar dokumen."""
    config = _caption_config(document, context)
    if not config.enabled:
        return document
    blocks = document.get("blocks")
    if not isinstance(blocks, list):
        return document
    result = copy.deepcopy(document)
    _visit(result["blocks"], _State(), config, False)
    return result
