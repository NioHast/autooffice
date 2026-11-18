"""Materialisasi marker ``section-break`` sebelum Pandoc.

Pandoc membuang komentar HTML ``<!-- section-break -->`` saat menulis DOCX,
sehingga marker itu tidak pernah menjadi ``w:sectPr``. Modul ini mengganti
setiap baris marker di luar code fence dengan raw block OpenXML berisi section
break ``nextPage``. Properti halaman ``w:pgSz`` dan ``w:pgMar`` disalin dari
``w:sectPr`` terakhir ``reference.docx`` yang dipakai build agar section yang
ditutup marker memakai geometri halaman yang sama dengan section lain.

Marker di dalam fenced code atau code span tidak diubah karena
:func:`~autooffice.docx_next.validate.fences.masked_lines` menyamarkan baris
kode dan inline code sebelum pencocokan.
"""

import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

from lxml import etree

from ..errors import PipelineError
from ..package.docx import DOCUMENT_PART, W
from ..validate.fences import masked_lines

__all__ = ["SECTION_BREAK_MARKER", "materialize_section_break_file", "materialize_section_breaks"]

SECTION_BREAK_MARKER = "<!-- section-break -->"
_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)
_RAW_BLOCK_OPEN = "```{=openxml}"
_RAW_BLOCK_CLOSE = "```"
_NEXT_PAGE = '<w:type w:val="nextPage"/>'
_SECTION_PROPERTIES = ("pgSz", "pgMar")


def _read_reference_section(reference: Path) -> etree._Element:
    """Baca ``w:sectPr`` terakhir dari ``word/document.xml`` reference."""
    try:
        with zipfile.ZipFile(reference) as archive:
            data = archive.read(DOCUMENT_PART)
    except (OSError, KeyError, zipfile.BadZipFile) as error:
        raise PipelineError(
            "PIPELINE-REFERENCE",
            f"reference.docx tidak dapat dibaca: {reference}: {error}",
        ) from error
    try:
        root = etree.fromstring(data)
    except etree.XMLSyntaxError as error:
        raise PipelineError(
            "PIPELINE-REFERENCE",
            f"word/document.xml reference bukan XML valid: {reference}: {error}",
        ) from error
    body = root.find(W + "body")
    if body is None:
        raise PipelineError(
            "PIPELINE-REFERENCE",
            f"reference.docx tidak memiliki w:body: {reference}",
        )
    sections = list(body.iter(W + "sectPr"))
    if not sections:
        raise PipelineError(
            "PIPELINE-REFERENCE",
            f"reference.docx tidak memiliki w:sectPr: {reference}",
        )
    return sections[-1]


def _attributes(element: etree._Element) -> str:
    """Serialisasi atribut WordprocessingML menjadi teks ``w:name="value"``."""
    parts = []
    for name, value in element.attrib.items():
        if not name.startswith(W):
            continue
        parts.append(f"w:{etree.QName(name).localname}={quoteattr(value)}")
    return " ".join(parts)


def _section_properties(reference: Path) -> str:
    """Ambil ``w:pgSz`` dan ``w:pgMar`` dari reference sebagai XML mentah."""
    section = _read_reference_section(reference)
    pieces: list[str] = []
    for tag in _SECTION_PROPERTIES:
        element = section.find(W + tag)
        if element is None:
            raise PipelineError(
                "PIPELINE-REFERENCE",
                f"reference.docx tidak memiliki w:{tag}: {reference}",
            )
        attributes = _attributes(element)
        separator = " " if attributes else ""
        pieces.append(f"<w:{tag}{separator}{attributes}/>")
    return "".join(pieces)


def _raw_block(properties: str, ending: str) -> str:
    """Bangun fenced raw OpenXML untuk satu section break."""
    paragraph = f"<w:p><w:pPr><w:sectPr>{_NEXT_PAGE}{properties}</w:sectPr></w:pPr></w:p>"
    return f"{_RAW_BLOCK_OPEN}\n{paragraph}\n{_RAW_BLOCK_CLOSE}{ending or chr(10)}"


def materialize_section_breaks(markdown: str, reference: str | Path) -> str:
    """Ganti marker ``section-break`` di luar code fence dengan raw OpenXML.

    ``reference`` adalah ``reference.docx`` yang dipakai build. Berkas itu baru
    dibaca saat marker pertama ditemukan sehingga dokumen tanpa marker tidak
    membutuhkan reference yang dapat dibaca.
    """
    lines = markdown.splitlines(keepends=True)
    masked = masked_lines(markdown)
    properties: str | None = None
    pieces: list[str] = []
    changed = False
    for line, masked_line in zip(lines, masked, strict=True):
        content = line.rstrip("\r\n")
        if not masked_line.strip() or _SECTION_BREAK.fullmatch(content.strip()) is None:
            pieces.append(line)
            continue
        if properties is None:
            properties = _section_properties(Path(reference))
        pieces.append(_raw_block(properties, line[len(content) :]))
        changed = True
    return "".join(pieces) if changed else markdown


def materialize_section_break_file(path: str | Path, reference: str | Path) -> None:
    """Materialisasikan marker pada berkas Markdown lalu tulis ulang in-place."""
    target = Path(path)
    try:
        text = target.read_text(encoding="utf-8")
        rewritten = materialize_section_breaks(text, reference)
        if rewritten == text:
            return
        target.write_text(rewritten, encoding="utf-8", newline="\n")
    except OSError as error:
        raise PipelineError(
            "PIPELINE-SECTION",
            f"Markdown materialized tidak dapat diperbarui: {target}: {error}",
        ) from error
