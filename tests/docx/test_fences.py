"""Tes unit token map kode Markdown dan marker-aware inline code."""

from pathlib import Path

import pytest

from autooffice.docx.markdown.blocks import parse_markdown_blocks
from autooffice.docx.markdown.fences import (
    inline_code_text,
    mask_inline_code,
    masked_lines,
)


def test_blockquote_fence_container_ends_without_close() -> None:
    body = "> ```markdown\n> {{?kode?}}\n\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:2] == ["", ""]
    assert masked[3] == "{{?setelah?}}"


def test_list_fence_container_ends_without_close() -> None:
    body = "- langkah\n    ```markdown\n    {{?kode?}}\n\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[1:4] == ["", "", ""]
    assert masked[4] == "{{?setelah?}}"


def test_same_line_bullet_list_fence() -> None:
    body = "- ```lang\n  code\n  ```\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:3] == ["", "", ""]
    assert masked[3] == "{{?setelah?}}"


def test_same_line_ordered_list_fence() -> None:
    body = "1. ```lang\n   code\n   ```\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:3] == ["", "", ""]
    assert masked[3] == "{{?setelah?}}"


def test_longer_fence_contains_shorter_fence() -> None:
    body = "````markdown\n```\n{{?kode?}}\n```\n````\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:5] == ["", "", "", "", ""]
    assert masked[5] == "{{?setelah?}}"


def test_tilde_fence_contains_backtick_fence() -> None:
    body = "~~~\n```\n{{?kode?}}\n```\n~~~\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:5] == ["", "", "", "", ""]
    assert masked[5] == "{{?setelah?}}"


def test_fence_info_with_backtick_is_not_fence() -> None:
    body = "``` `x`\n{{?bukan kode?}}\n```\n"

    masked = masked_lines(body)

    assert masked[1] == "{{?bukan kode?}}"


def test_crlf_code_block_maps_lines() -> None:
    body = "```markdown\r\n{{?kode?}}\r\n```\r\n{{?setelah?}}\r\n"

    masked = masked_lines(body)

    assert masked[:3] == ["", "", ""]
    assert masked[3] == "{{?setelah?}}"


def test_unclosed_fence_masks_rest() -> None:
    body = "```markdown\n{{?kode?}}\n{{?masih kode?}}\n"

    masked = masked_lines(body)

    assert masked == ["", "", ""]


def test_top_level_indented_code_is_code() -> None:
    body = "Teks.\n\n    {{?kode?}}\n"

    masked = masked_lines(body)

    assert masked[2] == ""


def test_list_continuation_with_four_spaces_is_not_code() -> None:
    body = "- langkah\n\n    {{?lanjutan list?}}\n"

    masked = masked_lines(body)

    assert masked[2] == "    {{?lanjutan list?}}"


def test_nested_blockquote_list_fence() -> None:
    body = "> - ```lang\n>   code\n>   ```\n> {{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[:3] == ["", "", ""]
    assert masked[3] == "> {{?setelah?}}"


def test_masked_lines_empty_document() -> None:
    assert masked_lines("") == []


def test_masked_lines_without_trailing_newline() -> None:
    text = "Teks tanpa newline akhir"

    assert masked_lines(text) == [text]


def test_masked_lines_only_fence_without_trailing_newline() -> None:
    text = "```markdown\ncode\n```"

    assert masked_lines(text) == ["", "", ""]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Teks",
        "Teks\n",
        "Teks tanpa newline akhir",
        "```markdown\ncode\n```",
        "Teks\r\n\r\n```markdown\r\ncode\r\n```\r\nSetelah\r\n",
        "Teks\fsebelum\n\n```markdown\ncode\n```\n{{?setelah?}}\n",
        "Teks\u2028sebelum\n\n```markdown\ncode\n```\n{{?setelah?}}\n",
        "> ```markdown\n> code\n\nSetelah.\n",
    ],
)
def test_masked_lines_preserves_line_count(text: str) -> None:
    assert len(masked_lines(text)) == len(text.splitlines())


@pytest.mark.parametrize("separator", ["\f", "\u2028", "\u2029", "\v"])
def test_other_line_separators_do_not_shift_fence_map(separator: str) -> None:
    body = "Teks" + separator + "sebelum\n\n```markdown\n{{?kode?}}\n```\n{{?setelah?}}\n"

    masked = masked_lines(body)

    assert masked[-1] == "{{?setelah?}}"


def test_default_masks_marker_inline_code() -> None:
    body = "Teks {{?`![contoh](gambar/x.png)`?}} selesai."

    masked = masked_lines(body)

    assert "![contoh]" not in masked[0]


def test_preserve_marker_code_keeps_marker_inline_code() -> None:
    body = "Teks {{?`![contoh](gambar/x.png)`?}} selesai."

    masked = masked_lines(body, preserve_marker_code=True)

    assert "![contoh]" in masked[0]


def test_mask_inline_code_keeps_spans_inside_marker() -> None:
    line = "{{?`request_id`?}} dan `{{?bukan marker?}}`"

    masked = mask_inline_code(line, preserve_marker_code=True)

    assert "`request_id`" in masked
    assert "`{{?bukan marker?}}`" not in masked


def test_inline_code_text_removes_delimiters() -> None:
    assert inline_code_text("`request_id`") == "request_id"


def test_blocks_parser_rejects_backtick_info_fence() -> None:
    blocks = parse_markdown_blocks("``` `x`\ntext\n", Path("doc.md"))

    assert [block.kind for block in blocks] == ["paragraph"]


def test_blocks_parser_recognizes_blockquote_fence() -> None:
    blocks = parse_markdown_blocks("> ```markdown\n> text\n> ```\n", Path("doc.md"))

    assert [block.kind for block in blocks] == ["code"]
    assert blocks[0].text == "text"


def test_blocks_parser_recognizes_list_fence_without_prefix() -> None:
    blocks = parse_markdown_blocks("- ```lang\n  code\n  ```\n", Path("doc.md"))

    assert [block.kind for block in blocks] == ["code"]
    assert blocks[0].text == "code"


def test_blocks_parser_keeps_table_list_and_quote_kinds() -> None:
    source = "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n- butir\n\n> kutipan\n"

    blocks = parse_markdown_blocks(source, Path("doc.md"))

    assert [block.kind for block in blocks] == ["table", "list", "quote"]
