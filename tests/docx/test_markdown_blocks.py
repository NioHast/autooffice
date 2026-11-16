"""Tes parser blok Markdown berbasis token ``markdown-it``."""

import json
from pathlib import Path

from autooffice.docx.markdown.blocks import MarkdownBlock, parse_markdown_blocks

REPO_ROOT = Path(__file__).resolve().parents[2]
THESIS_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "e2e" / "thesis" / "document.md"
THESIS_GOLDEN = REPO_ROOT / "tests" / "fixtures" / "golden" / "markdown_blocks" / "thesis.json"
KITCHEN_SINK = REPO_ROOT / "tests" / "fixtures" / "docx" / "kitchen-sink" / "document.md"


def _summary(blocks: list[MarkdownBlock]) -> list[dict[str, object]]:
    return [
        {
            "kind": block.kind,
            "text": block.text,
            "line": block.line,
            "heading_level": block.heading_level,
            "cells": list(block.cells),
        }
        for block in blocks
    ]


def test_thesis_blocks_match_golden_from_main() -> None:
    blocks = parse_markdown_blocks(
        THESIS_FIXTURE.read_text(encoding="utf-8"),
        THESIS_FIXTURE,
    )

    assert _summary(blocks) == json.loads(THESIS_GOLDEN.read_text(encoding="utf-8"))


def test_kitchen_sink_footnote_definition_is_skipped() -> None:
    blocks = parse_markdown_blocks(
        KITCHEN_SINK.read_text(encoding="utf-8"),
        KITCHEN_SINK,
    )
    texts = [block.text for block in blocks]

    assert "Paragraf dengan catatan kaki." in texts
    assert not any(text.startswith("[^1]:") for text in texts)
    assert "Paragraf kedua catatan kaki." not in texts


def test_multiline_footnote_definition_is_skipped() -> None:
    source = "[^1]: Catatan kaki.\n    Lanjutan catatan.\n\nParagraf biasa.\n"

    blocks = parse_markdown_blocks(source, Path("doc.md"))

    assert [block.text for block in blocks] == ["Paragraf biasa."]
