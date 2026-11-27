"""Tes validasi caption Markdown pada engine DOCX generasi baru."""

from pathlib import Path

import pytest

from autooffice.docx.document import read_document
from autooffice.docx.validate import (
    BodyOrderIssue,
    CaptionIssue,
    ValidationError,
    body_start_line,
    check_body_order,
    check_markdown,
    check_text,
    ensure_valid,
    validate_markdown,
)

CORPUS = Path(__file__).resolve().parents[2] / "tools" / "parity" / "corpus" / "docs"
BODY_ORDER_FIXTURE = "04-tanpa-heading-1.md"


def write_markdown(tmp_path: Path, name: str, text: str) -> Path:
    """Tulis berkas Markdown UTF-8 di ``tmp_path``."""

    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_table_without_caption_rejected(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "tanpa_caption.md",
        "# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n| Ahmad | 90 |\n",
    )

    issues = check_markdown(path)

    assert len(issues) == 1
    assert isinstance(issues[0], CaptionIssue)
    assert issues[0].kind == "tabel"
    assert issues[0].line == 3
    assert ": Judul tabel" in issues[0].message
    assert "tabel-transparan" in issues[0].message
    assert "tabel-tanpa-caption" in issues[0].message


def test_table_with_caption_above_and_below_accepted(tmp_path: Path) -> None:
    above = write_markdown(
        tmp_path,
        "atas.md",
        "# BAB I\n\n: Data responden\n\n| Nama | Nilai |\n| --- | --- |\n| Ahmad | 90 |\n",
    )
    below = write_markdown(
        tmp_path,
        "bawah.md",
        "# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n| Ahmad | 90 |\n\n: Data responden\n",
    )

    assert check_markdown(above) == []
    assert check_markdown(below) == []


def test_header_only_table_with_caption_below_accepted(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "header_only_bawah.md",
        "# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n: Data responden\n",
    )

    assert check_text(path.read_text(encoding="utf-8")) == []
    assert check_markdown(path) == []


def test_header_only_table_without_caption_rejected() -> None:
    issues = check_text("# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n")

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 3
    assert "tanpa caption" in issues[0].message


@pytest.mark.parametrize(
    "marker",
    [
        "<!-- tabel-transparan -->",
        "<!-- TABEL-TRANSPARAN -->",
        "<!-- Tabel-Transparan -->",
        "  <!-- tabel-transparan -->  ",
        "<!-- tabel-tanpa-caption -->",
        "<!-- TABEL-TANPA-CAPTION -->",
    ],
)
def test_header_only_table_after_official_marker_accepted(marker: str) -> None:
    text = f"# BAB I\n\n{marker}\n\n| A | B |\n| --- | --- |\n"

    assert check_text(text) == []


@pytest.mark.parametrize(
    "marker",
    [
        "<!-- jangan pakai tabel-transparan -->",
        "<!-- tabel-transparan tambahan -->",
        "<div>tabel-transparan</div>",
    ],
)
def test_marker_substring_does_not_excuse_missing_caption(marker: str) -> None:
    text = f"# BAB I\n\n{marker}\n\n| A | B |\n| --- | --- |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_two_header_only_tables_with_captions_below_accepted() -> None:
    text = (
        "# BAB I\n\n"
        "| A | B |\n"
        "| --- | --- |\n"
        ": Tabel pertama\n\n"
        "| C | D |\n"
        "| --- | --- |\n"
        ": Tabel kedua\n"
    )

    assert check_text(text) == []


def test_two_header_only_tables_do_not_share_one_caption() -> None:
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n: Tabel pertama\n\n| C | D |\n| --- | --- |\n"

    issues = check_text(text)

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 7


def test_two_tables_with_caption_above_accepted() -> None:
    text = (
        ": Tabel satu\n\n"
        "| A | B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n\n"
        ": Tabel dua\n\n"
        "| C | D |\n"
        "| --- | --- |\n"
        "| 3 | 4 |\n"
    )

    assert check_text(text) == []


def test_marker_table_does_not_claim_caption_below() -> None:
    text = (
        "<!-- tabel-transparan -->\n\n"
        "| A | B |\n"
        "| --- | --- |\n"
        ": Tabel dua\n\n"
        "| C | D |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n"
    )

    assert check_text(text) == []


def test_three_tables_with_mixed_captions_accepted() -> None:
    text = (
        ": Tabel satu\n\n"
        "| A | B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n\n"
        ": Tabel dua\n\n"
        "| C | D |\n"
        "| --- | --- |\n"
        "| 3 | 4 |\n\n"
        "| E | F |\n"
        "| --- | --- |\n"
        "| 5 | 6 |\n"
        ": Tabel tiga\n"
    )

    assert check_text(text) == []


def test_caption_with_pipe_accepted() -> None:
    above = "# BAB I\n\n: Tabel 4.1 Data | Sumber\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"
    below = "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n: Tabel | Data\n"

    assert check_text(above) == []
    assert check_text(below) == []


def test_attached_colon_pipe_line_is_data_not_caption() -> None:
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n: x | 1\n"

    issues = check_text(text)

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 3


@pytest.mark.parametrize(
    "text",
    [
        "# BAB I\n\n| : Tabel palsu | Nilai |\n| --- | --- |\n| 1 | 2 |\n",
        "# BAB I\n\nA | B\n--- | ---\n: Tabel palsu | 1\n",
    ],
    ids=["caption-in-cell-with-pipe", "caption-in-cell-without-leading-pipe"],
)
def test_caption_text_in_table_cell_is_not_a_table_caption(text: str) -> None:
    issues = check_text(text)

    assert len(issues) == 1
    assert issues[0].kind == "tabel"


def test_header_only_table_inside_code_fence_ignored() -> None:
    text = "# BAB I\n\n```markdown\n| A | B |\n| --- | --- |\n: Tabel contoh\n```\n"

    assert check_text(text) == []


@pytest.mark.parametrize(
    "marker",
    [
        "<!-- toc -->",
        "<!-- list-of-tables -->",
        "<!-- layout-table -->",
        "<!-- tabel-layout -->",
        "<!-- native-list -->",
        "<!-- daftar-polos -->",
        "<!-- table-no-caption -->",
        "<!-- daftar-isi -->",
    ],
)
def test_other_or_old_marker_does_not_excuse_missing_caption(marker: str) -> None:
    issues = check_text(f"{marker}\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n")

    assert [issue.kind for issue in issues] == ["tabel"]


def test_marker_with_inline_code_on_same_line_is_not_marker() -> None:
    text = "# BAB I\n\n`layout` <!-- tabel-transparan -->\n\n| A | B |\n| --- | --- |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_caption_with_inline_code_is_accepted() -> None:
    text = "# BAB I\n\n: `Data`\n\n| A | B |\n| --- | --- |\n"

    assert check_text(text) == []


def test_caption_prefixed_inline_code_is_not_caption() -> None:
    text = "# BAB I\n\n`File`: Data\n\n| A | B |\n| --- | --- |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_image_alt_with_inline_code_is_filled() -> None:
    assert check_text("# BAB I\n\n![`alt`](x.png)\n") == []


def test_heading_with_inline_code_is_recognized() -> None:
    assert body_start_line("# `Judul`\n\nTeks.\n") == 0
    assert check_body_order("# `Judul`\n\n## Sub\n") == []


def test_inline_code_before_heading_is_not_heading() -> None:
    text = "`x` # Judul\n\n# Nyata\n\n## Sub\n"

    assert body_start_line(text) == 2
    assert check_body_order(text) == []


def test_code_only_body_has_no_body_order_issue() -> None:
    assert check_body_order("```\n# Bukan heading\n```\n") == []


def test_marker_inside_code_fence_does_not_excuse_missing_caption() -> None:
    text = "```markdown\n<!-- tabel-transparan -->\n```\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


@pytest.mark.parametrize(
    "code_block",
    [
        pytest.param("```text\nkode\n```", id="fence"),
        pytest.param("    kode", id="indented"),
        pytest.param("`kode`", id="inline"),
        pytest.param("<pre>\nkode\n</pre>", id="pre"),
    ],
)
def test_marker_before_code_block_is_not_adjacent_to_table(code_block: str) -> None:
    text = f"# BAB I\n\n<!-- tabel-transparan -->\n\n{code_block}\n\n| A | B |\n| --- | --- |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


@pytest.mark.parametrize(
    "code_block",
    [
        pytest.param("```text\nkode\n```", id="fence"),
        pytest.param("    kode", id="indented"),
        pytest.param("`kode`", id="inline"),
        pytest.param("<pre>\nkode\n</pre>", id="pre"),
    ],
)
def test_caption_before_code_block_is_not_adjacent_to_table(code_block: str) -> None:
    text = f"# BAB I\n\n: Data tabel\n\n{code_block}\n\n| A | B |\n| --- | --- |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_image_without_alt_rejected(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "gambar_tanpa_alt.md",
        "# BAB I\n\n![](gambar/diagram.png)\n",
    )

    issues = check_markdown(path)

    assert len(issues) == 1
    assert issues[0].kind == "gambar"
    assert issues[0].line == 3
    assert "alt text" in issues[0].message


def test_image_with_alt_accepted(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "gambar_beralt.md",
        "# BAB I\n\n![Diagram alur](gambar/diagram.png)\n",
    )

    assert check_markdown(path) == []


def test_reference_image_without_alt_rejected(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "reference.md",
        "# BAB I\n\n![][gambar]\n\n[gambar]: x.png\n",
    )

    issues = check_markdown(path)

    assert [issue.kind for issue in issues] == ["gambar"]


def test_example_inside_code_span_and_code_fence_ignored(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "code.md",
        "# BAB I\n\n"
        "Contoh: `![tanpa alt](x.png)` dan `| a | b |`.\n\n"
        "```markdown\n"
        "| A | B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n\n"
        "![](x.png)\n"
        "```\n",
    )

    assert check_markdown(path) == []


def test_blockquote_and_indented_code_examples_ignored(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "container-code.md",
        "# BAB I\n\n"
        "> ```markdown\n"
        "> | A | B |\n"
        "> | --- | --- |\n"
        "> | 1 | 2 |\n"
        "> ![](x.png)\n"
        "> ```\n\n"
        "    | A | B |\n"
        "    | --- | --- |\n"
        "    | 1 | 2 |\n"
        "    ![](x.png)\n",
    )

    assert check_markdown(path) == []


def test_marker_inline_code_with_image_is_ignored() -> None:
    assert check_text("Teks {{?`![](x.png)`?}} selesai.") == []


def test_unclosed_code_span_does_not_hide_table_and_image() -> None:
    text = (
        "# BAB I\n\nContoh `kode\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![](x.png)\n` selesai.\n"
    )

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel", "gambar"]


def test_multiline_code_span_does_not_hide_table() -> None:
    text = "# BAB I\n\nContoh `kode\n| A | B |\n| --- | --- |\n| 1 | 2 |\n` selesai.\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_table_directly_after_paragraph_without_blank_line_is_reported() -> None:
    text = "# BAB I\n\nTeks.\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_unclosed_html_code_does_not_hide_table() -> None:
    text = "# BAB I\n\n<code>\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_unclosed_html_pre_hides_rest() -> None:
    text = "# BAB I\n\n<pre>\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    assert check_text(text) == []


def test_multiline_html_code_hides_table_and_image() -> None:
    text = "# BAB I\n\n<code>\n| A | B |\n| --- | --- |\n| 1 | 2 |\n![](x.png)\n</code>\n"

    assert check_text(text) == []


def test_multiple_findings_reported_at_once(tmp_path: Path) -> None:
    path = write_markdown(
        tmp_path,
        "banyak.md",
        "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![](x.png)\n",
    )

    issues = check_markdown(path)

    assert [issue.kind for issue in issues] == ["tabel", "gambar"]


def test_check_text_uses_line_offset() -> None:
    issues = check_text(
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n",
        path=Path("document.md"),
        line_offset=6,
    )

    assert issues[0].line == 7


def test_validate_markdown_reports_absolute_line_numbers() -> None:
    text = "---\ntitle: Uji\n---\n\n# Pendahuluan\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = validate_markdown(text, path="document.md")

    assert len(issues) == 1
    assert issues[0].line == 7


def test_cover_image_before_first_heading_is_not_validated() -> None:
    text = (
        "---\ntitle: Uji\n---\n\n![](logo.jpg)\n\n# Pendahuluan\n\n![Diagram](gambar/diagram.png)\n"
    )

    assert validate_markdown(text) == []


def test_body_start_line_skips_code_fence_heading() -> None:
    text = "```markdown\n# Bukan heading\n```\n\n# Pendahuluan\n"

    assert body_start_line(text) == 4


def test_body_start_line_skips_unnumbered_front_matter() -> None:
    text = "# LEMBAR PENGESAHAN {-}\n\n| A | B |\n| --- | --- |\n\n# Pendahuluan\n"

    assert body_start_line(text) == 5


def test_front_matter_layout_table_without_caption_is_ignored() -> None:
    text = (
        "# LEMBAR PENGESAHAN {-}\n\n"
        "| Nama | NIM |\n| --- | --- |\n| Ahmad | 1 |\n\n"
        "# Pendahuluan\n\nTeks.\n"
    )

    assert validate_markdown(text) == []


def test_image_in_table_cell_without_alt_accepted() -> None:
    text = ": Data\n\n| A | B |\n| --- | --- |\n| ![](x.png) | 1 |\n"

    assert check_text(text) == []


def test_ensure_valid_raises_with_path_and_line() -> None:
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    with pytest.raises(ValidationError, match="VAL-CAPTION") as error:
        ensure_valid(text, path="document.md")

    assert error.value.code == "VAL-CAPTION"
    assert "document.md:3" in error.value.message
    assert "tabel" in error.value.message


@pytest.mark.parametrize(
    "name",
    [path.name for path in sorted(CORPUS.glob("*.md")) if path.name != BODY_ORDER_FIXTURE],
)
def test_real_corpus_is_accepted(name: str) -> None:
    path = CORPUS / name
    document = read_document(path)

    assert validate_markdown(document.body, path=path) == []


def test_corpus_table_without_caption_is_rejected(tmp_path: Path) -> None:
    source = CORPUS / "01-tabel-header-only.md"
    text = source.read_text(encoding="utf-8").replace(": Data header-only\n", "")

    assert any(issue.kind == "tabel" for issue in validate_markdown(text))


def test_corpus_without_heading_1_is_rejected() -> None:
    path = CORPUS / BODY_ORDER_FIXTURE
    document = read_document(path)

    issues = validate_markdown(document.body, path=path)

    assert len(issues) == 1
    assert isinstance(issues[0], BodyOrderIssue)
    assert issues[0].code == "CFG-BODY-ORDER"


def test_document_with_heading_order_is_accepted() -> None:
    text = "# Pendahuluan\n\n## Latar Belakang\n\n### Ruang Lingkup\n\n# Pembahasan\n\n## Hasil\n"

    assert validate_markdown(text) == []


def test_heading_two_inside_code_fence_is_ignored() -> None:
    text = "```markdown\n## Bukan heading\n```\n\n# Pendahuluan\n\n## Latar Belakang\n"

    assert validate_markdown(text) == []


def test_heading_two_before_body_is_ignored() -> None:
    text = "## Identitas front matter\n\n# Pendahuluan\n"

    assert validate_markdown(text) == []


def test_heading_two_before_body_marker_is_ignored() -> None:
    text = "## Identitas front matter\n\n<!-- section: body -->\n\n# Pendahuluan\n"

    assert validate_markdown(text) == []


def test_heading_two_after_body_marker_without_heading_one_rejected() -> None:
    text = "<!-- section: body -->\n\n## Latar Belakang\n\n# Pendahuluan\n"

    issues = validate_markdown(text)

    assert len(issues) == 1
    assert isinstance(issues[0], BodyOrderIssue)
    assert issues[0].line == 3
    assert issues[0].code == "CFG-BODY-ORDER"


def test_heading_three_before_heading_one_rejected() -> None:
    text = "<!-- section: body -->\n\n### Ruang Lingkup\n\n# Pendahuluan\n"

    issues = check_body_order(text)

    assert len(issues) == 1
    assert issues[0].line == 3
    assert issues[0].code == "CFG-BODY-ORDER"


def test_paragraph_only_document_without_heading_1_rejected() -> None:
    issues = validate_markdown("Hanya paragraf body.\n")

    assert [issue.code for issue in issues] == ["CFG-BODY-ORDER"]


def test_empty_body_is_accepted() -> None:
    assert validate_markdown("") == []
    assert validate_markdown("\n\n") == []


def test_ensure_valid_raises_body_order_code() -> None:
    with pytest.raises(ValidationError, match="CFG-BODY-ORDER") as error:
        ensure_valid("Hanya paragraf body.\n", path="document.md")

    assert error.value.code == "CFG-BODY-ORDER"
    assert "document.md" in error.value.message
