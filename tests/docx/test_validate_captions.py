"""Tes unit stage ``validate``: caption tabel dan alt text gambar."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.errors import ValidationError
from autooffice.docx.stages.validate import (
    CaptionIssue,
    ValidateStage,
    check_markdown,
    check_text,
    expand_paths,
    main,
    validate_body,
)


def write_markdown(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_table_without_caption_rejected(tmp_path):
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


def test_table_with_caption_above_and_below_accepted(tmp_path):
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


def test_header_only_table_with_caption_below_accepted(tmp_path):
    path = write_markdown(
        tmp_path,
        "header_only_bawah.md",
        "# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n: Data responden\n",
    )

    assert check_text(path.read_text(encoding="utf-8")) == []
    assert check_markdown(path) == []


def test_header_only_table_without_caption_rejected():
    issues = check_text("# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n")

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 3
    assert "tanpa caption" in issues[0].message


@pytest.mark.parametrize("marker", ["<!-- tabel-transparan -->", "<!-- tabel-tanpa-caption -->"])
def test_header_only_table_after_official_marker_accepted(marker: str) -> None:
    text = f"# BAB I\n\n{marker}\n\n| A | B |\n| --- | --- |\n"

    assert check_text(text) == []


def test_normal_table_with_caption_below_accepted(tmp_path):
    path = write_markdown(
        tmp_path,
        "normal_bawah.md",
        "# BAB I\n\n| Nama | Nilai |\n| --- | --- |\n| Ahmad | 90 |\n\n: Data responden\n",
    )

    assert check_text(path.read_text(encoding="utf-8")) == []
    assert check_markdown(path) == []


def test_two_header_only_tables_with_captions_below_accepted():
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


def test_two_header_only_tables_do_not_share_one_caption():
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n: Tabel pertama\n\n| C | D |\n| --- | --- |\n"

    issues = check_text(text)

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 7


def test_two_tables_with_caption_above_accepted():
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


def test_marker_table_does_not_claim_caption_below():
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


def test_three_tables_with_mixed_captions_accepted():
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


def test_caption_above_with_pipe_accepted():
    text = "# BAB I\n\n: Tabel 4.1 Data | Sumber\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    assert check_text(text) == []


def test_caption_below_with_pipe_after_blank_accepted():
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n: Tabel | Data\n"

    assert check_text(text) == []


def test_attached_colon_pipe_line_is_data_not_caption():
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n: x | 1\n"

    issues = check_text(text)

    assert len(issues) == 1
    assert issues[0].kind == "tabel"
    assert issues[0].line == 3


def test_header_only_table_with_caption_below_with_pipe_accepted():
    text = "# BAB I\n\n| A | B |\n| --- | --- |\n\n: Data | Sumber\n"

    assert check_text(text) == []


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


@pytest.mark.parametrize("marker", ["<!-- tabel-transparan -->", "<!-- tabel-tanpa-caption -->"])
def test_table_after_official_marker_without_caption_accepted(marker: str) -> None:
    text = f"# BAB I\n\n{marker}\n\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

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


def test_marker_inside_code_fence_does_not_excuse_missing_caption() -> None:
    text = "```markdown\n<!-- tabel-transparan -->\n```\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_image_without_alt_rejected(tmp_path):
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


def test_image_with_alt_accepted(tmp_path):
    path = write_markdown(
        tmp_path,
        "gambar_beralt.md",
        "# BAB I\n\n![Diagram alur](gambar/diagram.png)\n",
    )

    assert check_markdown(path) == []


def test_reference_image_without_alt_rejected(tmp_path):
    path = write_markdown(
        tmp_path,
        "reference.md",
        "# BAB I\n\n![][gambar]\n\n[gambar]: x.png\n",
    )

    issues = check_markdown(path)

    assert [issue.kind for issue in issues] == ["gambar"]


def test_example_inside_code_span_and_code_fence_ignored(tmp_path):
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


def test_blockquote_and_indented_code_examples_ignored(tmp_path):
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


def test_fence_with_backtick_info_string_is_not_fence() -> None:
    issues = check_text("``` `x`\n| A | B |\n| --- | --- |\n| 1 | 2 |\n")

    assert len(issues) == 1
    assert issues[0].kind == "tabel"


def test_unclosed_code_span_does_not_hide_table_and_image() -> None:
    text = (
        "# BAB I\n\nContoh `kode\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![](x.png)\n` selesai.\n"
    )

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel", "gambar"]


def test_multiline_code_span_does_not_hide_table_without_blank_line() -> None:
    text = "# BAB I\n\nContoh `kode\n| A | B |\n| --- | --- |\n| 1 | 2 |\n` selesai.\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_table_directly_after_paragraph_without_blank_line_is_reported() -> None:
    text = "# BAB I\n\nTeks.\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

    issues = check_text(text)

    assert [issue.kind for issue in issues] == ["tabel"]


def test_multiline_code_span_does_not_hide_real_table() -> None:
    text = "Contoh `kode\nlanjutan` selesai.\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n"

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


def test_html_code_and_pre_ignored(tmp_path):
    inline = write_markdown(
        tmp_path,
        "html_inline.md",
        "# BAB I\n\n<code>![](x.png)</code> dan <code>| A | B |</code>\n",
    )
    block = write_markdown(
        tmp_path,
        "html_block.md",
        "# BAB I\n\n<pre>\n| A | B |\n| --- | --- |\n| 1 | 2 |\n![](x.png)\n</pre>\n",
    )

    assert check_markdown(inline) == []
    assert check_markdown(block) == []


def test_multiple_findings_reported_at_once(tmp_path):
    path = write_markdown(
        tmp_path,
        "banyak.md",
        "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![](x.png)\n",
    )

    issues = check_markdown(path)

    assert [issue.kind for issue in issues] == ["tabel", "gambar"]


def test_cli_success_and_failure(tmp_path, capsys):
    good = write_markdown(
        tmp_path,
        "baik.md",
        "# BAB I\n\n: Data\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![Diagram](x.png)\n",
    )
    bad = write_markdown(
        tmp_path,
        "buruk.md",
        "# BAB I\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n",
    )

    assert main([str(good)]) == 0
    assert "[OK]" in capsys.readouterr().out

    assert main([str(bad)]) == 1
    captured = capsys.readouterr()
    assert "[ERROR]" in captured.err
    assert "Build DOCX dihentikan" in captured.err


def test_directory_checked_recursively(tmp_path):
    subdir = tmp_path / "chapters"
    subdir.mkdir()
    (subdir / "bab1.md").write_text("# BAB I\n\n![](gambar.png)\n", encoding="utf-8")

    assert len(check_markdown(subdir / "bab1.md")) == 1
    assert expand_paths([tmp_path]) == [subdir / "bab1.md"]


def test_check_text_uses_line_offset():
    issues = check_text(
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n",
        path=Path("document.md"),
        line_offset=6,
    )

    assert issues[0].line == 7


def test_validate_stage_reports_original_file_line_number(tmp_path):
    path = write_markdown(
        tmp_path,
        "document.md",
        "---\n"
        "title: Uji\n"
        "author: Penulis\n"
        "structure: thesis\n"
        "format: undip-msi\n"
        "---\n"
        "\n"
        "| A | B |\n"
        "| --- | --- |\n"
        "| 1 | 2 |\n",
    )
    body = "---\ntitle: Uji\n---\n"  # tidak dipakai; body asli diambil manual
    body = path.read_text(encoding="utf-8").split("---\n", 2)[-1]
    ctx = SimpleNamespace(
        document=SimpleNamespace(path=path, body=body),
    )

    with pytest.raises(ValidationError) as caught:
        ValidateStage().run(ctx)

    assert caught.value.code == "VAL-CAPTION"
    assert "document.md:8" in caught.value.message or ":8:" in caught.value.message


def test_validate_stage_metadata():
    stage = ValidateStage()

    assert stage.name.value == "validate"
    assert stage.order == 10
    assert stage.mutates == frozenset()
    assert stage.idempotent is True


def test_image_in_table_cell_without_alt_accepted():
    text = ": Data\n\n| A | B |\n| --- | --- |\n| ![](x.png) | 1 |\n"

    assert check_text(text) == []


def test_validate_body_skips_image_in_table_cell(tmp_path):
    path = write_markdown(
        tmp_path,
        "table_image.md",
        "# BAB I\n\n: Data\n\n| A | B |\n| --- | --- |\n| ![](x.png) | 1 |\n",
    )
    document = SimpleNamespace(
        path=path,
        body=path.read_text(encoding="utf-8"),
        body_start=0,
    )

    assert validate_body(document) is None
