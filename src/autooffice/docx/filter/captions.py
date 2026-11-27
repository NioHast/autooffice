"""Transformasi caption tabel dan gambar.

Filter menelusuri AST secara topdown, menghitung bab dari ``Header`` level 1
berperan ``body`` pada metadata ``autooffice-roles``, lalu menulis prefix
``label separator bab.urut`` pada caption ``Table`` dan ``Figure``. Front
matter dan back matter tidak menaikkan nomor bab. Counter setiap jenis direset
pada bab baru. Caption di dalam sel tabel dilewati agar logo atau tanda tangan
tidak menerima nomor, dan isi ``Code``, ``CodeBlock``, serta ``Math`` tidak
pernah diubah.

Label caption wajib berasal dari metadata ``captions`` di ``document.md``:
``captions.table.label`` dan ``captions.figure.label`` tidak memiliki nilai
cadangan di kode. ``captions.enabled: false`` atau ``captions: false``
mematikan caption otomatis. ``separator`` opsional dan default satu spasi.
Caption sumber wajib judul saja: label dan nomor yang sudah tertulis di
``document.md`` ditolak dengan ``CAPTION-TEXT-PREFIX``.
"""

import copy
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..errors import FilterError
from . import meta, roles
from .markers import is_layout_marker

__all__ = ["apply"]

_ENGLISH_LABELS: tuple[str, ...] = ("Table", "Figure")
_CONFIG_KEYS = frozenset({"enabled", "table", "figure", "separator"})
_LABEL_KEYS = frozenset({"label"})
_KINDS: tuple[str, ...] = ("table", "figure")
_PLAIN_BLOCKS = frozenset({"Para", "Plain"})
_LITERAL_NODES = frozenset({"Code", "CodeBlock", "Math", "RawBlock", "RawInline"})
_SEPARATOR = " "


@dataclass(frozen=True)
class _CaptionConfig:
    """Label dan separator caption yang sudah divalidasi."""

    enabled: bool
    labels: Mapping[str, str]
    separator: str


@dataclass
class _State:
    """Bab aktif, H1 body, dan jumlah caption per jenis selama traversal."""

    chapter: int | None = None
    body_headers: set[int] = field(default_factory=set)
    counts: dict[str, int] = field(default_factory=dict)


def _is_map_node(value: object) -> bool:
    """True bila nilai metadata berupa map, bukan node teks lain."""
    return isinstance(value, Mapping) and value.get("t") in {None, "MetaMap"}


def _label_config(value: object, kind: str) -> str | None:
    """Baca satu label caption dari metadata; nilai kosong berarti belum diisi."""
    if value is None:
        return None
    if _is_map_node(value):
        items = meta.as_map(value)
        unknown = sorted(set(items) - _LABEL_KEYS)
        if unknown:
            raise FilterError(
                "CONFIG-UNKNOWN-KEY",
                f"kunci label caption '{kind}' tidak dikenal: {unknown[0]}",
            )
        value = items.get("label")
        if value is None:
            return None
    if isinstance(value, Mapping):
        if value.get("t") not in {"MetaString", "MetaInlines", "MetaBlocks"}:
            raise FilterError("CONFIG-TYPE", f"'captions.{kind}.label' harus teks")
        label = meta.as_text(value).strip()
    elif isinstance(value, str):
        label = value.strip()
    else:
        raise FilterError("CONFIG-TYPE", f"'captions.{kind}.label' harus teks")
    return label or None


def _enabled_config(value: object) -> bool:
    """Baca ``captions.enabled`` dan tolak nilai selain boolean."""
    if isinstance(value, bool):
        return value
    if isinstance(value, Mapping) and value.get("t") == "MetaBool":
        content = value.get("c")
        if isinstance(content, bool):
            return content
    raise FilterError("CONFIG-TYPE", "'captions.enabled' harus boolean")


def _separator_config(values: Mapping[str, object]) -> str:
    """Baca separator eksplisit atau pakai satu spasi bila kunci tidak ada."""
    if "separator" not in values:
        return _SEPARATOR
    value = values["separator"]
    if isinstance(value, str):
        return value or _SEPARATOR
    if isinstance(value, Mapping) and value.get("t") in {"MetaString", "MetaInlines", "MetaBlocks"}:
        return meta.as_text(value) or _SEPARATOR
    raise FilterError("CONFIG-TYPE", "'captions.separator' harus teks")


def _caption_config(
    enabled: bool,
    labels: Mapping[str, str | None],
    separator: str,
) -> _CaptionConfig:
    """Bangun konfigurasi caption; label wajib saat caption aktif."""
    missing = [f"{kind}.label" for kind in _KINDS if labels.get(kind) is None]
    if enabled and missing:
        raise FilterError(
            "CAPTION-CONFIG",
            f"label caption wajib diisi: {', '.join(missing)}",
        )
    resolved: dict[str, str] = {}
    for kind in _KINDS:
        label = labels.get(kind)
        if label is not None:
            resolved[kind] = label
    return _CaptionConfig(enabled, resolved, separator)


def _config_from_map(values: Mapping[str, object]) -> _CaptionConfig:
    """Bangun konfigurasi dari ``MetaMap`` caption."""
    unknown = sorted(set(values) - _CONFIG_KEYS)
    if unknown:
        raise FilterError("CONFIG-UNKNOWN-KEY", f"kunci caption tidak dikenal: {unknown[0]}")
    enabled = _enabled_config(values.get("enabled", True))
    separator = _separator_config(values)
    labels = {kind: _label_config(values.get(kind), kind) for kind in _KINDS}
    return _caption_config(enabled, labels, separator)


def _boolean_config(enabled: bool) -> _CaptionConfig:
    """Terjemahkan bentuk lama ``captions: true/false``."""
    if not enabled:
        return _CaptionConfig(False, {}, _SEPARATOR)
    raise FilterError(
        "CAPTION-CONFIG",
        "label caption wajib diisi: table.label, figure.label",
    )


def _caption_config_from_metadata(
    document: Mapping[str, Any],
    context: Mapping[str, object],
) -> _CaptionConfig:
    """Baca metadata ``captions`` dari konteks atau dokumen."""
    supplied = context.get("metadata")
    metadata = (
        supplied
        if isinstance(supplied, Mapping) and supplied.get("captions") is not None
        else document.get("meta")
    )
    raw = meta.get(metadata, "captions")
    if raw is None:
        return _boolean_config(True)
    if isinstance(raw, bool):
        return _boolean_config(raw)
    if not isinstance(raw, Mapping):
        raise FilterError("CONFIG-TYPE", "captions harus boolean atau mapping")
    tag = raw.get("t")
    if tag == "MetaBool":
        return _boolean_config(_enabled_config(raw))
    if tag not in {None, "MetaMap"}:
        raise FilterError("CONFIG-TYPE", f"node captions tidak dikenal: {tag}")
    return _config_from_map(meta.as_map(raw))


def _next_number(state: _State, kind: str) -> int:
    """Naikkan counter satu jenis caption dan kembalikan nomor barunya."""
    state.counts[kind] = state.counts.get(kind, 0) + 1
    return state.counts[kind]


def _source_prefix_pattern(config: _CaptionConfig) -> re.Pattern[str]:
    """Bangun pola label dan nomor yang tidak boleh muncul di caption sumber."""
    labels = {*config.labels.values(), *_ENGLISH_LABELS}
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
    *,
    layout: bool = False,
) -> None:
    """Tangani caption tabel lalu telusuri isi sel dengan penanda tabel.

    Tabel layout tidak diberi prefix nomor; caption sumbernya, bila ada,
    dibiarkan tanpa nomor karena marker menandainya sebagai tata letak.
    """
    content = table.get("c")
    if not isinstance(content, list):
        if in_table:
            return
        raise FilterError("CAPTION-NODE", "node Table tidak memiliki isi")
    if not in_table and not layout:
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
    """Naikkan nomor bab pada ``Header`` level 1 berperan body di luar sel tabel."""
    if in_table:
        return
    content = header.get("c")
    if not isinstance(content, list) or not content:
        return
    level = content[0]
    if isinstance(level, bool) or not isinstance(level, int) or level != 1:
        return
    if id(header) not in state.body_headers:
        return
    state.chapter = 1 if state.chapter is None else state.chapter + 1
    state.counts.clear()


def _visit(value: object, state: _State, config: _CaptionConfig, in_table: bool) -> None:
    """Telusuri node blok secara topdown dan proses tabel, gambar, serta header."""
    if isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, Mapping) and item.get("t") == "Table":
                previous = value[index - 1] if index else None
                _process_table(
                    item,
                    state,
                    config,
                    in_table,
                    layout=is_layout_marker(previous),
                )
            else:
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


def _has_caption_node(value: object) -> bool:
    """True bila AST memuat setidaknya satu blok ``Table`` atau ``Figure``."""
    if isinstance(value, list):
        return any(_has_caption_node(item) for item in value)
    if not isinstance(value, Mapping):
        return False
    if value.get("t") in {"Table", "Figure"}:
        return True
    return any(_has_caption_node(child) for child in value.values())


def apply(document: dict[str, Any], context: Mapping[str, object]) -> dict[str, Any]:
    """Terapkan prefix caption pada seluruh tabel dan gambar dokumen."""
    blocks = document.get("blocks")
    if not isinstance(blocks, list) or not _has_caption_node(blocks):
        return document
    config = _caption_config_from_metadata(document, context)
    if not config.enabled:
        return document
    plan = roles.role_plan(context)
    result = copy.deepcopy(document)
    body_headers = {
        id(block)
        for _index, block, role in roles.iter_header_roles(result["blocks"], plan)
        if role == roles.BODY_ROLE
    }
    _visit(result["blocks"], _State(body_headers=body_headers), config, False)
    return result
