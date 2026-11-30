"""Copy checker deterministik untuk DeckIR dan transkrip deck v2.

Checker hanya membaca IR, transkrip opsional, dan ``CopyConfig``. Ia tidak
mengimpor renderer, Aspose, Google, atau CLI. Diagnostic memakai locator
``slide_id`` dan ``block_id``; tidak ada key sinkronisasi seperti engine lama.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import TypeIs

from ..config.schema import CARD_FIELD_ORDER
from ..model.ir import BlockIR, DeckIR, SlideIR
from ..transcript.model import TranscriptIR
from .config import DEFAULT_COPY_CONFIG, DEFAULT_MAX_WORDS, CopyConfig, Language
from .diagnostics import Diagnostic, Severity
from .rules.banned_phrases import check_banned_phrases
from .rules.dash import check_dash
from .rules.sentence_length import check_sentence_length

_TEXT_KINDS = frozenset({"text"})


@dataclass(frozen=True, slots=True)
class _TextEntry:
    """Satu teks yang diperiksa beserta locator dan bahasanya."""

    slide_id: str
    block_id: str | None
    text: str
    language: Language
    allow_key: str | None = None


def check_copy(
    deck: DeckIR,
    config: CopyConfig | None = None,
    *,
    transcript: TranscriptIR | None = None,
) -> tuple[Diagnostic, ...]:
    """Jalankan rule copy aktif pada slide, notes, dan transkrip opsional."""
    resolved = config if config is not None else DEFAULT_COPY_CONFIG
    language = _deck_language(deck)
    entries = list(_deck_entries(deck, resolved, language))
    if transcript is not None and resolved.targets.transcript:
        entries.extend(_transcript_entries(deck, transcript))
    return _check_entries(entries, resolved)


def has_errors(diagnostics: Iterable[Diagnostic]) -> bool:
    """True bila minimal satu diagnostic berperingkat error."""
    return any(diagnostic.severity == "error" for diagnostic in diagnostics)


def _deck_entries(
    deck: DeckIR,
    config: CopyConfig,
    language: Language,
) -> Iterator[_TextEntry]:
    for slide in deck.slides:
        if config.targets.slides:
            for block in slide.blocks:
                yield from _block_entries(slide.slide_id, block, language)
            yield from _card_entries(slide.slide_id, slide, language)
        if config.targets.notes and slide.notes is not None and slide.notes.strip():
            yield _TextEntry(
                slide_id=slide.slide_id,
                block_id="notes",
                text=slide.notes,
                language=language,
                allow_key=f"{slide.slide_id}.notes",
            )


def _block_entries(
    slide_id: str,
    block: BlockIR,
    language: Language,
) -> Iterator[_TextEntry]:
    if block.kind in _TEXT_KINDS:
        yield from _field_entries(slide_id, block, language, ("heading", "text"))
    elif block.kind in {"bullets", "toc_group", "list_items"}:
        yield from _bullet_entries(slide_id, block, language)
    elif block.kind == "metric":
        yield from _field_entries(slide_id, block, language, ("value", "label"))
    elif block.kind == "table":
        yield from _table_entries(slide_id, block, language)
    elif block.kind == "chart":
        yield from _chart_entries(slide_id, block, language)


def _card_bullet_entries(
    slide_id: str,
    index: int,
    items: tuple[str, ...],
    language: Language,
) -> Iterator[_TextEntry]:
    """Teks butir bullets satu kartu dengan locator per butir."""
    for item_index, item in enumerate(items, start=1):
        if _is_text(item):
            locator = f"cards[{index}].bullets[{item_index - 1}]"
            yield _TextEntry(
                slide_id,
                locator,
                item,
                language,
                allow_key=f"{slide_id}.{locator}",
            )


def _card_entries(
    slide_id: str,
    slide: SlideIR,
    language: Language,
) -> Iterator[_TextEntry]:
    """Teks kartu dengan locator slide.cards[i].field."""
    for index, card in enumerate(slide.cards):
        for field in CARD_FIELD_ORDER:
            value = getattr(card, field)
            if field == "bullets":
                yield from _card_bullet_entries(slide_id, index, value, language)
                continue
            if _is_text(value):
                locator = f"cards[{index}].{field}"
                yield _TextEntry(
                    slide_id,
                    locator,
                    value,
                    language,
                    allow_key=f"{slide_id}.{locator}",
                )


def _field_entries(
    slide_id: str,
    block: BlockIR,
    language: Language,
    keys: tuple[str, ...],
) -> Iterator[_TextEntry]:
    for key in keys:
        value = block.payload.get(key)
        if _is_text(value):
            yield _TextEntry(
                slide_id,
                block.slot,
                value,
                language,
                allow_key=f"{slide_id}.{block.slot}.{key}",
            )


def _bullet_entries(
    slide_id: str,
    block: BlockIR,
    language: Language,
) -> Iterator[_TextEntry]:
    items = block.payload.get("items")
    if not isinstance(items, (list, tuple)):
        return
    for index, item in enumerate(items, start=1):
        if _is_text(item):
            yield _TextEntry(
                slide_id,
                block.slot,
                item,
                language,
                allow_key=f"{slide_id}.{block.slot}.item{index}.text",
            )


def _is_text(value: object) -> TypeIs[str]:
    return isinstance(value, str) and bool(value.strip())


def _table_entries(
    slide_id: str,
    block: BlockIR,
    language: Language,
) -> Iterator[_TextEntry]:
    columns = block.payload.get("columns")
    if isinstance(columns, (list, tuple)):
        for column in columns:
            if isinstance(column, str) and column.strip():
                yield _TextEntry(slide_id, block.slot, column, language)
    rows = block.payload.get("rows")
    if not isinstance(rows, (list, tuple)):
        return
    for row in rows:
        if not isinstance(row, (list, tuple)):
            continue
        for cell in row:
            if isinstance(cell, str) and cell.strip():
                yield _TextEntry(slide_id, block.slot, cell, language)


def _chart_entries(
    slide_id: str,
    block: BlockIR,
    language: Language,
) -> Iterator[_TextEntry]:
    chart = block.chart
    if chart is None:
        return
    if isinstance(chart.unit, str) and chart.unit.strip():
        yield _TextEntry(
            slide_id,
            block.slot,
            chart.unit,
            language,
            allow_key=f"{slide_id}.{block.slot}.unit",
        )
    for value in (*chart.categories, *(chart.legend or ())):
        if isinstance(value, str) and value.strip():
            yield _TextEntry(slide_id, block.slot, value, language)


def _transcript_entries(deck: DeckIR, transcript: TranscriptIR) -> Iterator[_TextEntry]:
    sections = transcript.by_slide_id
    for slide in deck.slides:
        section = sections.get(slide.slide_id)
        if section is None:
            continue
        yield _TextEntry(
            slide_id=slide.slide_id,
            block_id="transcript.id",
            text=section.indonesian.text,
            language="id",
            allow_key=section.id_key,
        )
        if section.english is not None:
            yield _TextEntry(
                slide_id=slide.slide_id,
                block_id="transcript.en",
                text=section.english.text,
                language="en",
                allow_key=section.en_key,
            )


def _check_entries(
    entries: Iterable[_TextEntry],
    config: CopyConfig,
) -> tuple[Diagnostic, ...]:
    diagnostics: list[Diagnostic] = []
    seen: set[tuple[str, str, str | None, str]] = set()
    for entry in entries:
        for rule_name, severity, message in _violations(entry, config):
            identity = (rule_name, entry.slide_id, entry.block_id, message)
            if identity in seen:
                continue
            seen.add(identity)
            diagnostic = Diagnostic(
                rule=rule_name,
                severity=severity,
                slide_id=entry.slide_id,
                block_id=entry.block_id,
                message=message,
            )
            if _allowed(config, entry, diagnostic):
                continue
            diagnostics.append(diagnostic)
    return tuple(diagnostics)


def _violations(
    entry: _TextEntry,
    config: CopyConfig,
) -> Iterator[tuple[str, Severity, str]]:
    banned = config.active_rule("banned_phrases")
    if banned is not None:
        severity = banned.diagnostic_severity
        if severity is not None:
            for message in check_banned_phrases(
                entry.text,
                language=entry.language,
                extra=banned.extra,
            ):
                yield "banned_phrases", severity, message

    dash = config.active_rule("dash")
    if dash is not None:
        severity = dash.diagnostic_severity
        if severity is not None:
            for message in check_dash(entry.text):
                yield "dash", severity, message

    sentence = config.active_rule("sentence_length")
    if sentence is not None:
        severity = sentence.diagnostic_severity
        if severity is not None:
            for message in check_sentence_length(
                entry.text,
                max_words=sentence.max_words or DEFAULT_MAX_WORDS,
            ):
                yield "sentence_length", severity, message


def _allowed(config: CopyConfig, entry: _TextEntry, diagnostic: Diagnostic) -> bool:
    keys = [diagnostic.slide_id]
    if diagnostic.block_id is not None:
        locator = f"{diagnostic.slide_id}.{diagnostic.block_id}"
        keys.extend((locator, f"{locator}.text"))
        if diagnostic.block_id in {"note", "notes"}:
            # Locator speaker notes pernah bernama `notes`; `note` adalah nama
            # field baru. Keduanya menekan diagnostic yang sama.
            for alias in ("note", "notes"):
                alias_locator = f"{diagnostic.slide_id}.{alias}"
                keys.extend((alias_locator, f"{alias_locator}.text"))
    if entry.allow_key is not None:
        keys.append(entry.allow_key)
    return any(config.allowed(key, diagnostic.rule) for key in keys)


def _deck_language(deck: DeckIR) -> Language:
    value = deck.meta.get("language")
    if isinstance(value, str) and value.strip().casefold().replace("_", "-").startswith("en"):
        return "en"
    return "id"


__all__ = ["check_copy", "has_errors"]
