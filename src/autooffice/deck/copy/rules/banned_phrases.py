"""Rule ``banned_phrases``: frasa literal Indonesia dan Inggris.

Daftar default diambil dari engine lama agar hasil checker tetap konsisten.
``copy.yaml`` hanya boleh menambah frasa literal; regex tidak diterima.
"""

import re
from collections.abc import Mapping
from types import MappingProxyType

from ..config import Language

DEFAULT_BANNED_PHRASES: Mapping[Language, tuple[str, ...]] = MappingProxyType(
    {
        "id": (
            "bukan hanya",
            "tidak hanya",
            "lebih dari sekadar",
            "di era",
            "lanskap",
            "krusial",
            "hiruk pikuk",
            "tidak dapat dipungkiri",
            "sebagai bentuk",
            "memberikan gambaran komprehensif",
            "memainkan peran penting",
            "solusi terbaik",
            "berbagai macam",
        ),
        "en": (
            "align with",
            "aligns with",
            "aligned with",
            "aligning with",
            "at the end of the day",
            "bolster",
            "bolstered",
            "bolsters",
            "bolstering",
            "crucial",
            "cutting-edge",
            "deep dive",
            "delve",
            "delved",
            "delves",
            "delving",
            "enduring",
            "enhance",
            "enhanced",
            "enhances",
            "enhancing",
            "game-changer",
            "garner",
            "garnered",
            "garners",
            "garnering",
            "groundbreaking",
            "in today's",
            "interplay",
            "intricate",
            "it is worth noting",
            "it's worth noting",
            "landscape",
            "leverage",
            "leveraged",
            "leverages",
            "leveraging",
            "meticulous",
            "meticulously",
            "pivotal",
            "robust",
            "seamless",
            "showcase",
            "showcased",
            "showcases",
            "showcasing",
            "stands as a testament",
            "tapestry",
            "testament",
            "underscore",
            "underscored",
            "underscores",
            "underscoring",
            "unlock",
            "unlocked",
            "unlocks",
            "unlocking",
            "valuable",
            "vibrant",
        ),
    }
)
_APOSTROPHES = str.maketrans({"\u2018": "'", "\u2019": "'"})


def check_banned_phrases(
    text: str,
    *,
    language: Language = "id",
    extra: Mapping[Language, tuple[str, ...]] | None = None,
) -> tuple[str, ...]:
    """Kembalikan pesan untuk setiap frasa terlarang yang ditemukan."""
    messages: list[str] = []
    normalized = text.translate(_APOSTROPHES)
    for phrase in _phrases_for(language, extra):
        literal = phrase.translate(_APOSTROPHES)
        pattern = re.compile(rf"(?<!\w){re.escape(literal)}(?!\w)", re.IGNORECASE)
        if pattern.search(normalized) is None:
            continue
        messages.append(f"Teks memakai frasa terlarang: '{phrase}'.")
    return tuple(messages)


def _phrases_for(
    language: Language,
    extra: Mapping[Language, tuple[str, ...]] | None,
) -> tuple[str, ...]:
    merged: list[str] = []
    seen: set[str] = set()
    for phrase in (*DEFAULT_BANNED_PHRASES[language], *(extra or {}).get(language, ())):
        folded = phrase.casefold()
        if folded in seen:
            continue
        seen.add(folded)
        merged.append(phrase)
    return tuple(merged)


__all__ = ["DEFAULT_BANNED_PHRASES", "check_banned_phrases"]
