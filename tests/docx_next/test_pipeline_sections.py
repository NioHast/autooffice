"""Tes section per bab yang dihasilkan perintah Pandoc pipeline.

Pandoc hanya menulis satu ``w:sectPr`` di akhir body tanpa
``--top-level-division=chapter``. Peran section per bab membutuhkan satu
section untuk setiap H1 sehingga perintah pipeline memasang flag itu. Tes
integrasi di bawah menjalankan Pandoc nyata dan menghitung ``w:sectPr`` pada
``word/document.xml``.
"""

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx_next.config.resolve import resolve_reference
from autooffice.docx_next.engine import pipeline

PANDOC = shutil.which("pandoc")
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""
    return f"{{{W}}}{local_name}"


def test_pandoc_command_requests_chapter_sections(tmp_path: Path) -> None:
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
    )

    assert "--top-level-division=chapter" in command


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_two_headings_produce_two_sections(tmp_path: Path) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n"
        "# Pendahuluan\n\nTeks pendahuluan.\n\n# Metode\n\nTeks metode.\n",
        encoding="utf-8",
    )
    output = tmp_path / "out.docx"
    command = pipeline.build_pandoc_command(
        source,
        output,
        resolve_reference(),
        toc=False,
    )

    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=pipeline.build_pandoc_environment(),
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    with zipfile.ZipFile(output) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))

    assert len(list(root.iter(_tag("sectPr")))) == 2


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None, reason="Pandoc tidak terpasang")
def test_cover_custom_style_uses_reference_definition(tmp_path: Path) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n"
        '::: {custom-style="CoverTitle"}\nJUDUL SAMPUL\n:::\n\n'
        "# Pendahuluan\n\nTeks pendahuluan.\n",
        encoding="utf-8",
    )
    output = tmp_path / "out.docx"
    command = pipeline.build_pandoc_command(source, output, resolve_reference(), toc=False)

    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=pipeline.build_pandoc_environment(),
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    with zipfile.ZipFile(output) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
        styles = etree.fromstring(archive.read("word/styles.xml"))

    cover_paragraph = next(
        paragraph
        for paragraph in document.iter(_tag("p"))
        if "JUDUL SAMPUL" in "".join(text.text or "" for text in paragraph.iter(_tag("t")))
    )
    style_reference = cover_paragraph.find(f"{_tag('pPr')}/{_tag('pStyle')}")
    assert style_reference is not None
    assert style_reference.get(_tag("val")) == "CoverTitle"

    cover_style = next(
        style
        for style in styles.findall(_tag("style"))
        if style.get(_tag("styleId")) == "CoverTitle"
    )
    assert cover_style.find(f"{_tag('pPr')}/{_tag('jc')}").get(_tag("val")) == "center"
    assert cover_style.find(f"{_tag('rPr')}/{_tag('sz')}").get(_tag("val")) == "28"
