"""Rule ``sentence_length``: kalimat lebih dari batas kata.

Pemisahan kalimat memakai batas akhir kalimat ``.``, ``!``, atau ``?`` yang
diikuti whitespace. Teks tanpa tanda akhir dianggap satu kalimat. Penanda daftar
Markdown tidak dihitung sebagai kata.
"""

import re

from ..config import DEFAULT_MAX_WORDS

_SENTENCE_BOUNDARY = re.compile(r"(?:(?<=[.!?][\u201d\"\u2019'])|(?<=[.!?]))\s+")
_LIST_MARKER = re.compile(r"(?m)^[ \t]*(?:[-*+]|\d+[.)])(?:[ \t]+|$)")


def check_sentence_length(
    text: str,
    *,
    max_words: int = DEFAULT_MAX_WORDS,
) -> tuple[str, ...]:
    """Kembalikan pesan untuk setiap kalimat yang melewati ``max_words``."""
    messages: list[str] = []
    for sentence in _sentences(text):
        count = _word_count(sentence)
        if count <= max_words:
            continue
        messages.append(f"Kalimat memuat {count} kata; batasnya {max_words} kata.")
    return tuple(messages)


def _word_count(sentence: str) -> int:
    without_markers = _LIST_MARKER.sub("", sentence)
    return len(without_markers.split())


def _sentences(text: str) -> tuple[str, ...]:
    sentences: list[str] = []
    start = 0
    for match in _SENTENCE_BOUNDARY.finditer(text):
        _append_sentence(sentences, text, start, match.start())
        start = match.end()
    _append_sentence(sentences, text, start, len(text))
    return tuple(sentences)


def _append_sentence(
    sentences: list[str],
    text: str,
    start: int,
    end: int,
) -> None:
    stripped = text[start:end].strip()
    if stripped:
        sentences.append(stripped)


__all__ = ["check_sentence_length"]
