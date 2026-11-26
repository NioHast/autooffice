"""Tes edge schema ``copy.yaml`` dan validasi konfigurasi copy."""

from pathlib import Path

import pytest

from autooffice.deck.copy import (
    AllowEntry,
    CopyConfig,
    CopyConfigError,
    RuleConfig,
    load_copy_config,
    load_copy_config_for_deck,
    loads_copy_config,
    normalize_language,
)
from autooffice.deck.errors import DECK_COPY_RULE


def _load_error(text: str) -> CopyConfigError:
    with pytest.raises(CopyConfigError) as caught:
        loads_copy_config(text)
    return caught.value


@pytest.mark.parametrize(
    "text",
    [
        "schema: [\n",
        "",
        "---\n{}\n---\n{}\n",
        "---\n",
        "- 1\n",
        "schema: 1\nextra: true\n",
        "schema: true\n",
        "schema: 2\n",
        "targets: []\n",
        "targets:\n  extra: true\n",
        "targets:\n  slides: 1\n",
        "rules: []\n",
        "rules:\n  unknown: {}\n",
        "rules:\n  dash: []\n",
        "rules:\n  dash:\n    extra: 1\n",
        "rules:\n  dash:\n    severity: fatal\n",
        "rules:\n  dash:\n    enabled: 1\n",
        "rules:\n  sentence_length:\n    max_words: true\n",
        "rules:\n  sentence_length:\n    max_words: 0\n",
        "rules:\n  banned_phrases:\n    extra: []\n",
        "rules:\n  banned_phrases:\n    extra:\n      extra: []\n",
        "rules:\n  banned_phrases:\n    extra:\n      id: x\n",
        "rules:\n  banned_phrases:\n    extra:\n      id:\n        - ''\n",
        "allow: {}\n",
        "allow:\n  - []\n",
        "allow:\n  - key: x\n    reason: r\n    extra: 1\n",
        "allow:\n  - rules: [dash]\n    reason: r\n",
        "allow:\n  - key: x\n    rules: x\n    reason: r\n",
        "allow:\n  - key: x\n    rules: [unknown]\n    reason: r\n",
        "allow:\n  - key: x\n    rules: [dash, dash]\n    reason: r\n",
        "allow:\n  - key: x\n    rules: []\n    reason: r\n",
        "allow:\n  - key: x\n    rules: [dash]\n",
    ],
)
def test_invalid_copy_documents_report_deck_input(text: str) -> None:
    error = _load_error(text)

    assert error.code == "DECK-INPUT"
    assert error.message


def test_non_text_copy_document_is_rejected() -> None:
    with pytest.raises(CopyConfigError, match="harus string"):
        loads_copy_config(1)  # type: ignore[arg-type]


def test_duplicate_extra_phrases_are_folded_and_keep_first_spelling() -> None:
    config = loads_copy_config(
        "rules:\n"
        "  banned_phrases:\n"
        "    extra:\n"
        "      id:\n"
        "        - 'Frasa Khusus'\n"
        "        - 'frasa khusus'\n"
        "      en:\n"
        "        - 'Special phrase'\n"
    )

    assert config.rule("banned_phrases").extra_for("id") == ("Frasa Khusus",)
    assert config.rule("banned_phrases").extra_for("en") == ("Special phrase",)
    assert config.rule("banned_phrases").extra_for("fr") == ()  # type: ignore[arg-type]


def test_unported_rule_is_rejected_even_when_disabled() -> None:
    with pytest.raises(CopyConfigError) as caught:
        loads_copy_config("rules:\n  title_case:\n    severity: off\n")

    assert caught.value.code == DECK_COPY_RULE
    assert "rules.title_case" in caught.value.path
    assert "title_case" in caught.value.message


def test_unported_rule_in_allowlist_is_rejected() -> None:
    with pytest.raises(CopyConfigError) as caught:
        loads_copy_config(
            "allow:\n  - key: s01.title\n    rules: [dash, forced_triad]\n    reason: uji\n"
        )

    assert caught.value.code == DECK_COPY_RULE
    assert "allow[0].rules[1]" in caught.value.path
    assert "forced_triad" in caught.value.message


def test_rule_config_rejects_unported_rule_directly() -> None:
    with pytest.raises(CopyConfigError) as caught:
        RuleConfig(name="contrast_pattern", severity="error")

    assert caught.value.code == DECK_COPY_RULE
    assert "contrast_pattern" in caught.value.message


def test_allow_defaults_to_all_ported_rules_and_matches_pair() -> None:
    config = loads_copy_config("allow:\n  - key: s01.title\n    reason: nama resmi\n")

    assert config.allowed("s01.title", "dash") is True
    assert config.allowed("s01.title", "banned_phrases") is True
    assert config.allowed("s01.other", "dash") is False


def test_normalize_language_accepts_primary_tags() -> None:
    assert normalize_language("id") == "id"
    assert normalize_language("id-ID") == "id"
    assert normalize_language("en_US") == "en"


@pytest.mark.parametrize("value", [None, 1, "", "fr", "english"])
def test_normalize_language_rejects_unknown_tags(value: object) -> None:
    with pytest.raises(CopyConfigError):
        normalize_language(value)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"name": "unknown", "severity": "error"}, "tidak dikenal"),
        ({"name": "dash", "severity": "fatal"}, "tidak valid"),
        ({"name": "dash", "severity": "error", "enabled": 1}, "boolean"),
        ({"name": "sentence_length", "severity": "warning", "max_words": True}, "positif"),
        ({"name": "sentence_length", "severity": "warning", "max_words": 0}, "positif"),
    ],
)
def test_rule_config_rejects_invalid_fields(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(CopyConfigError, match=message):
        RuleConfig(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"key": " ", "rules": ("dash",), "reason": "r"},
        {"key": "x", "rules": (), "reason": "r"},
        {"key": "x", "rules": ("unknown",), "reason": "r"},
        {"key": "x", "rules": ("dash",), "reason": " "},
    ],
)
def test_allow_entry_rejects_invalid_fields(kwargs: dict[str, object]) -> None:
    with pytest.raises(CopyConfigError):
        AllowEntry(**kwargs)  # type: ignore[arg-type]


def test_copy_config_rejects_unknown_rule_and_internal_mismatch() -> None:
    with pytest.raises(CopyConfigError, match="tidak dikenal"):
        CopyConfig(rules={"unknown": RuleConfig(name="dash", severity="error")})
    with pytest.raises(CopyConfigError, match="nama internal"):
        CopyConfig(rules={"dash": RuleConfig(name="banned_phrases", severity="error")})


def test_copy_config_rule_lookup_rejects_unknown_name() -> None:
    with pytest.raises(CopyConfigError, match="tidak dikenal"):
        CopyConfig().rule("unknown")


def test_load_copy_config_without_path_returns_default() -> None:
    assert load_copy_config(None) is not None


def test_load_copy_config_rejects_traversal_and_missing_file(tmp_path: Path) -> None:
    deck_dir = tmp_path / "deck"
    deck_dir.mkdir()
    outside = tmp_path / "copy.yaml"
    outside.write_text("schema: 1\n", encoding="utf-8")

    with pytest.raises(CopyConfigError, match="traversal"):
        load_copy_config(outside, deck_dir=deck_dir)
    with pytest.raises(CopyConfigError, match="tidak ditemukan"):
        load_copy_config(deck_dir / "missing.yaml")


def test_load_copy_config_rejects_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "copy.yaml"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(CopyConfigError, match="UTF-8"):
        load_copy_config(path)


def test_load_copy_config_for_deck_returns_default_when_absent(tmp_path: Path) -> None:
    config = load_copy_config_for_deck(tmp_path / "deck.yaml")

    assert config.rule("dash").active is True
