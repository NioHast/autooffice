"""Mode penomoran heading dan pemetaannya ke ``numId`` reference.

Nilai front matter ``heading_numbering`` memilih satu dari dua definisi
numbering yang tersedia di ``reference.docx``. Modul ini menjadi satu sumber
untuk nama mode, nilai metadata filter, dan ``numId`` sehingga schema, pipeline,
dan package pass tidak menyalin daftar yang sama.
"""

__all__ = [
    "ARABIC_DOTTED",
    "DEFAULT_HEADING_NUMBERING",
    "FILTER_NUMBERING",
    "HEADING_NUMBERING_VALUES",
    "HEADING_NUM_IDS",
    "ROMAN_CHAPTER",
    "heading_num_id",
]

ROMAN_CHAPTER = "bab_roman"
ARABIC_DOTTED = "arabic_dotted"
HEADING_NUMBERING_VALUES: tuple[str, ...] = (ROMAN_CHAPTER, ARABIC_DOTTED)
DEFAULT_HEADING_NUMBERING = ROMAN_CHAPTER

# ``numId`` yang dipaketkan di ``reference.docx``. Roman memakai id 1 dan
# Arab bertitik memakai id 2; keduanya di bawah batas yang dipertahankan
# Pandoc (numId < 1000).
HEADING_NUM_IDS: dict[str, int] = {
    ROMAN_CHAPTER: 1,
    ARABIC_DOTTED: 2,
}

# Nilai metadata Pandoc yang dibaca filter finalisasi heading.
FILTER_NUMBERING: dict[str, str] = {
    ROMAN_CHAPTER: "BAB_ROMAN",
    ARABIC_DOTTED: "ARABIC_DOTTED",
}


def heading_num_id(mode: str) -> int:
    """Kembalikan ``numId`` reference untuk mode penomoran heading."""
    try:
        return HEADING_NUM_IDS[mode]
    except KeyError as error:
        raise ValueError(f"mode penomoran heading tidak dikenal: {mode!r}") from error
