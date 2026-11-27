"""Tes parser prefix caption yang dipakai filter dan verifier."""

from autooffice.docx.caption_prefix import ENGLISH_LABELS, find_prefix


def test_longest_label_wins() -> None:
    assert find_prefix("Tabel 2 Data", ["Tab", "Tabel"]) == "Tabel 2"
    assert find_prefix("Tab 2.1 Data", ["Tabel", "Tab"]) == "Tab 2.1"


def test_label_without_separator_is_not_a_prefix() -> None:
    assert find_prefix("Table2 Data", ["Table"]) is None


def test_colon_prefix_is_recognized() -> None:
    assert find_prefix("Gambar:2.1 Data", ["Gambar"]) == "Gambar:2.1"


def test_empty_label_matches_nothing() -> None:
    assert find_prefix("Tabel 2 Data", []) is None
    assert find_prefix("Tabel 2 Data", [""]) is None


def test_surrounding_whitespace_is_ignored() -> None:
    assert find_prefix("  Tabel 2.1 Data  ", ["Tabel"]) == "Tabel 2.1"


def test_english_labels_are_recognized_when_active() -> None:
    assert find_prefix("Table 2 Data", ENGLISH_LABELS) == "Table 2"
    assert find_prefix("Figure 1.1 Diagram", ENGLISH_LABELS) == "Figure 1.1"


def test_plain_text_without_prefix_returns_none() -> None:
    assert find_prefix("Siklus 2.1 Tahapan", ["Tabel", "Gambar"]) is None
