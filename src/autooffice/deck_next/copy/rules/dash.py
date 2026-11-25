"""Rule ``dash``: menolak em dash U+2014 dan en dash U+2013."""

_DASH_NAMES = {
    "\u2014": "em dash (U+2014)",
    "\u2013": "en dash (U+2013)",
}


def check_dash(text: str) -> tuple[str, ...]:
    """Kembalikan pesan untuk setiap em dash atau en dash pada teks."""
    messages: list[str] = []
    for character in text:
        name = _DASH_NAMES.get(character)
        if name is None:
            continue
        messages.append(f"Teks memakai {name}.")
    return tuple(messages)


__all__ = ["check_dash"]
