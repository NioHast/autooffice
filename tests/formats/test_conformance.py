"""Harness konformasi keluaran DOCX untuk setiap fixture format.

Setiap fixture dibangun lewat :func:`autooffice.docx.engine.pipeline.run_pipeline`
langsung, bukan lewat CLI. Ekspektasi dihitung ulang dari ``document.md`` dengan
parser sederhana di modul ini; oracle tidak memanggil fungsi filter atau helper
pipeline agar tidak ikut mewarisi bug implementasi yang sedang diuji.
"""

import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from ruamel.yaml import YAML

from autooffice.docx.engine.manifest import sha256_file, verify_manifest
from autooffice.docx.engine.pipeline import PipelineOptions, run_pipeline
from autooffice.docx.errors import DocxNextError
from autooffice.docx.package import DocumentPackage, field_balance_problems
from autooffice.docx.package.verify import FORMAT_CODE, verify_package
from tests.formats.conftest import BuiltDocument, FormatFixture, PackageAdapter

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"
DOCUMENT_PART = "word/document.xml"
FOOTNOTES_PART = "word/footnotes.xml"
STYLES_PART = "word/styles.xml"
TOC_HEADING_STYLE = "TOCHeading"
TABLE_CAPTION_STYLE = "TableCaption"
FIGURE_CAPTION_STYLE = "ImageCaption"
FOREIGN_TERM_STYLE = "ForeignTerm"
TITLE_STYLES = frozenset({"Title", "Author"})
DEFAULT_TOC_TITLE = "table of contents"

NEGATIVE_ROOT = Path(__file__).resolve().parent / "fixtures" / "_negative"
REFERENCE_DOCX = Path(__file__).resolve().parent / "fixtures" / "undip-msi" / "reference.docx"

_ROLE_MARKER = re.compile(
    r"^<!--[ \t]*section[ \t]*:[ \t]*(?P<role>cover|front|body|back)[ \t]*-->$",
    re.IGNORECASE,
)
_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)
_HTML_COMMENT = re.compile(r"^<!--.*-->$")
_HEADING_ONE = re.compile(r"^ {0,3}#(?!#)[ \t]+(?P<text>\S.*?)[ \t]*$")
_HEADING_ATTRIBUTES = re.compile(r"[ \t]*\{[^{}]*\}[ \t]*$")
_TABLE_CAPTION = re.compile(r"^[ \t]*:[ \t]+(?P<title>\S.*?)[ \t]*$")
_FIGURE = re.compile(
    r"^[ \t]*!\[(?P<alt>[^\]]*)\]\((?P<target>[^)\s]+)(?:[ \t]+\"[^\"]*\")?\)"
    r"(?P<attributes>\{[^{}]*\})?[ \t]*$"
)
_FOOTNOTE_DEFINITION = re.compile(r"^\[\^(?P<label>[^\]]+)\]:[ \t]*(?P<text>.*)$")
_FENCE = re.compile(r"^[ \t]*(?P<fence>`{3,}|~{3,})")
_DELIMITER_CELL = re.compile(r":?-{3,}:?")
_CITATION = re.compile(r"(?<![\w@])@[\w:.#$%&+?<>~/-]+")
_TOC_INSTRUCTION = re.compile(r"\bTOC\b")
_SEQ_INSTRUCTION = re.compile(r"^\s*SEQ\s+(?P<identifier>\S+)")
_BIB_ENTRY = re.compile(r"@\w+\s*\{\s*[^,\s]+\s*,(?P<body>.*?)\n\}", re.DOTALL)
_BIB_AUTHOR = re.compile(r"\bauthor\s*=\s*\{(?P<author>[^}]*)\}")
_BIB_YEAR = re.compile(r"\byear\s*=\s*\{?(?P<year>\d{4})")


@dataclass(frozen=True)
class SourceCaption:
    """Caption sumber dengan nomor yang dihitung dari H1 berperan body."""

    kind: str
    chapter: int
    number: int
    title: str


@dataclass(frozen=True)
class SourceModel:
    """Ekspektasi yang dihitung langsung dari ``document.md`` dan ``terms.txt``."""

    front_matter: dict[str, Any]
    roles: tuple[str, ...]
    captions: tuple[SourceCaption, ...]
    footnote_text: str
    prose_text: str
    terms: tuple[str, ...]
    equations: int
    appendix: bool


def _split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Pisahkan front matter YAML dari body Markdown tanpa validasi skema."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for index in range(1, len(lines)):
        if lines[index].strip() != "---":
            continue
        raw = "\n".join(lines[1:index])
        data = YAML(typ="safe", pure=True).load(raw) or {}
        if not isinstance(data, dict):
            raise ValueError("front matter document.md bukan mapping")
        return dict(data), "\n".join(lines[index + 1 :])
    raise ValueError("front matter document.md tidak ditutup '---'")


def _mask_fenced_lines(text: str) -> list[str]:
    """Kosongkan baris di dalam code fence agar heading dan marker tidak terbaca."""
    masked: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        match = _FENCE.match(line)
        if fence is None:
            if match is None:
                masked.append(line)
                continue
            fence = match.group("fence")[0]
            masked.append("")
            continue
        if match is not None and match.group("fence").startswith(fence):
            fence = None
        masked.append("")
    return masked


def _heading_text(value: str) -> str:
    """Buang atribut heading Pandoc seperti ``{-}`` atau ``{#id}``."""
    return _HEADING_ATTRIBUTES.sub("", value).strip()


def _plan_sections(
    masked: list[str],
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[int, ...]]:
    """Susun peran per section, peran per baris, dan nomor bab per baris.

    Satu H1 atau satu ``section-break`` menutup satu section; marker
    ``section:`` mengubah peran aktif. Nomor bab hanya naik pada H1 berperan
    body, sedangkan H1 front dan back tidak menambah nomor bab.
    """
    line_roles: list[str] = []
    line_chapters: list[int] = []
    roles: list[str] = []
    current_role = "body"
    chapter = 0
    for line in masked:
        content = line.strip()
        marker = _ROLE_MARKER.fullmatch(content)
        if marker is not None:
            current_role = marker.group("role").casefold()
            line_roles.append(current_role)
            line_chapters.append(chapter)
            continue
        if _SECTION_BREAK.fullmatch(content) is not None:
            roles.append(current_role)
            line_roles.append(current_role)
            line_chapters.append(chapter)
            continue
        if _HEADING_ONE.match(line) is not None:
            roles.append(current_role)
            if current_role == "body":
                chapter += 1
        line_roles.append(current_role)
        line_chapters.append(chapter)
    if not roles:
        roles.append(current_role)
    return tuple(roles), tuple(line_roles), tuple(line_chapters)


def _citeproc_requested(
    front_matter: dict[str, Any],
    source_dir: Path,
    format_dir: Path,
) -> bool:
    """True bila naskah meminta citeproc menurut front matter atau bibliografi.

    Oracle ini sengaja independen dari pipeline; aturannya harus sama dengan
    ``CitationAssets.requested``, termasuk pencarian di direktori format.
    """
    if front_matter.get("bibliography") is not None or front_matter.get("csl") is not None:
        return True
    return (source_dir / "references.bib").is_file() or (format_dir / "references.bib").is_file()


def _append_generated_sections(
    roles: tuple[str, ...],
    front_matter: dict[str, Any],
    masked: list[str],
    source_dir: Path,
    format_dir: Path,
) -> tuple[str, ...]:
    """Tambahkan H1 bibliografi yang dibuat citeproc sesudah Markdown dibaca."""
    titles = front_matter.get("titles")
    if not isinstance(titles, dict) or titles.get("bibliography") is None:
        return roles
    if not _citeproc_requested(front_matter, source_dir, format_dir):
        return roles
    if not any(_CITATION.search(line) for line in masked):
        return roles
    return (*roles, roles[-1] if roles else "body")


def _display_math_count(masked: list[str]) -> int:
    """Hitung blok display math yang dibuka dan ditutup baris ``$$``."""
    count = 0
    inside = False
    for line in masked:
        stripped = line.strip()
        if stripped == "$$":
            if inside:
                count += 1
            inside = not inside
        elif stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            count += 1
    return count


def _has_appendix(masked: list[str], line_roles: tuple[str, ...]) -> bool:
    """True bila ada H1 Lampiran pada section berperan back."""
    for line, role in zip(masked, line_roles, strict=True):
        if role != "back":
            continue
        heading = _HEADING_ONE.match(line)
        if heading is None:
            continue
        if _heading_text(heading.group("text")).casefold().startswith("lampiran"):
            return True
    return False


def _split_table_cells(line: str) -> list[str]:
    """Pecah satu baris tabel pipa menjadi sel tanpa garis tepi."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", stripped)]


def _is_delimiter_row(line: str) -> bool:
    """True bila baris adalah delimiter tabel pipa Pandoc."""
    if "|" not in line:
        return False
    cells = [cell.replace(" ", "") for cell in _split_table_cells(line)]
    return bool(cells) and all(_DELIMITER_CELL.fullmatch(cell) is not None for cell in cells)


def _is_table_row(line: str) -> bool:
    """True bila baris adalah baris data tabel pipa, bukan caption ``:``."""
    stripped = line.strip()
    return bool(stripped) and "|" in stripped and _TABLE_CAPTION.match(line) is None


def _table_blocks(masked: list[str]) -> list[tuple[int, int]]:
    """Indeks header dan baris terakhir setiap tabel pipa."""
    blocks: list[tuple[int, int]] = []
    index = 0
    while index + 1 < len(masked):
        if "|" not in masked[index] or not _is_delimiter_row(masked[index + 1]):
            index += 1
            continue
        end = index + 1
        while end + 1 < len(masked) and _is_table_row(masked[end + 1]):
            end += 1
        blocks.append((index, end))
        index = end + 1
    return blocks


def _caption_index_above(masked: list[str], start: int) -> int | None:
    """Indeks caption tepat di atas header tabel."""
    position = start - 1
    while position >= 0 and not masked[position].strip():
        position -= 1
    if position >= 0 and _TABLE_CAPTION.match(masked[position]) is not None:
        return position
    return None


def _caption_index_below(masked: list[str], end: int) -> int | None:
    """Indeks caption tepat di bawah baris terakhir tabel."""
    position = end + 1
    while position < len(masked) and not masked[position].strip():
        position += 1
    if position < len(masked) and _TABLE_CAPTION.match(masked[position]) is not None:
        return position
    return None


def _source_captions(
    masked: list[str],
    line_roles: tuple[str, ...],
    line_chapters: tuple[int, ...],
) -> tuple[SourceCaption, ...]:
    """Kumpulkan caption tabel dan gambar beserta nomor body-only.

    Caption tabel boleh berada di atas atau di bawah tabel. Urutan caption
    mengikuti posisi baris caption di sumber karena DOCX menulis caption pada
    posisi tersebut relatif terhadap tabel.
    """
    records: list[tuple[int, str, int, str]] = []
    for start, end in _table_blocks(masked):
        caption_index = _caption_index_above(masked, start)
        if caption_index is None:
            caption_index = _caption_index_below(masked, end)
        if caption_index is None:
            continue
        chapter = line_chapters[start]
        if chapter <= 0 or line_roles[start] != "body":
            continue
        title = _TABLE_CAPTION.match(masked[caption_index])
        if title is not None:
            records.append((caption_index, "table", chapter, title.group("title").strip()))
    for index, line in enumerate(masked):
        figure = _FIGURE.fullmatch(line)
        if figure is None:
            continue
        alt = figure.group("alt").strip()
        chapter = line_chapters[index]
        if not alt or chapter <= 0 or line_roles[index] != "body":
            continue
        records.append((index, "figure", chapter, alt))
    counters = {"table": 0, "figure": 0}
    active_chapter = 0
    captions: list[SourceCaption] = []
    for _position, kind, chapter, title in sorted(records):
        if chapter != active_chapter:
            active_chapter = chapter
            counters = {"table": 0, "figure": 0}
        counters[kind] += 1
        captions.append(SourceCaption(kind, chapter, counters[kind], title))
    return tuple(captions)


def _footnote_text(masked: list[str]) -> str:
    """Gabungkan teks definisi footnote satu baris."""
    parts: list[str] = []
    for line in masked:
        match = _FOOTNOTE_DEFINITION.match(line.strip())
        if match is not None:
            parts.append(match.group("text").strip())
    return "\n".join(parts)


def _prose_text(masked: list[str]) -> str:
    """Gabungkan baris prosa yang diproses filter istilah sebagai body atau note.

    Heading, caption, gambar, marker, dan definisi footnote dikeluarkan agar
    oracle tidak menuntut gaya istilah pada tempat yang memang dilewati filter.
    """
    parts: list[str] = []
    for line in masked:
        stripped = line.strip()
        if not stripped:
            continue
        if _HTML_COMMENT.fullmatch(stripped) is not None:
            continue
        if _HEADING_ONE.match(line) is not None:
            continue
        if _TABLE_CAPTION.match(line) is not None:
            continue
        if _FIGURE.fullmatch(line) is not None:
            continue
        if _FOOTNOTE_DEFINITION.match(stripped) is not None:
            continue
        parts.append(stripped)
    return "\n".join(parts)


def _read_terms(path: Path | None) -> tuple[str, ...]:
    """Baca istilah dari ``terms.txt`` dengan aturan komentar sederhana."""
    if path is None:
        return ()
    terms: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        if term and not term.startswith("#"):
            terms.append(term)
    return tuple(terms)


def _load_source(case: FormatFixture) -> SourceModel:
    """Bangun seluruh ekspektasi dari berkas sumber format."""
    text = case.document.read_text(encoding="utf-8")
    front_matter, body = _split_front_matter(text)
    masked = _mask_fenced_lines(body)
    roles, line_roles, line_chapters = _plan_sections(masked)
    return SourceModel(
        front_matter=front_matter,
        roles=_append_generated_sections(
            roles,
            front_matter,
            masked,
            case.document.parent,
            case.reference.parent,
        ),
        captions=_source_captions(masked, line_roles, line_chapters),
        footnote_text=_footnote_text(masked),
        prose_text=_prose_text(masked),
        terms=_read_terms(case.terms),
        equations=_display_math_count(masked),
        appendix=_has_appendix(masked, line_roles),
    )


def _caption_settings(model: SourceModel) -> tuple[str, str, str]:
    """Baca label tabel, label gambar, dan separator dari front matter."""
    captions = model.front_matter["captions"]
    table = str(captions["table"]["label"])
    figure = str(captions["figure"]["label"])
    separator = str(captions.get("separator", " "))
    return table, figure, separator


def _expected_caption_text(
    caption: SourceCaption,
    *,
    table_label: str,
    figure_label: str,
    separator: str,
) -> str:
    """Rangkai teks caption termasuk hasil cache field SEQ."""
    label = table_label if caption.kind == "table" else figure_label
    return f"{label} {caption.chapter}.{caption.number}{separator}{caption.title}"


def _element_text(element: etree._Element) -> str:
    """Gabungkan seluruh ``w:t`` di bawah satu elemen."""
    return "".join(text.text or "" for text in element.iter(W + "t"))


def _paragraph_style(paragraph: etree._Element) -> str | None:
    """Nilai ``w:pStyle`` satu paragraf."""
    style = paragraph.find(f"{W}pPr/{W}pStyle")
    return style.get(W + "val") if style is not None else None


def _sections(root: etree._Element) -> list[etree._Element]:
    """Seluruh ``w:sectPr`` di bawah satu pohon XML."""
    return list(root.iter(W + "sectPr"))


def _geometry(section: etree._Element) -> dict[str, dict[str, str] | None]:
    """Atribut ``w:pgSz`` dan ``w:pgMar`` satu section."""
    return {
        tag: None if (element := section.find(W + tag)) is None else dict(element.attrib)
        for tag in ("pgSz", "pgMar")
    }


def _reference_root(reference: Path) -> etree._Element:
    """Baca ``word/document.xml`` dari reference.docx fixture."""
    with zipfile.ZipFile(reference) as archive:
        return etree.fromstring(archive.read(DOCUMENT_PART))


def _reference_style_ids(reference: Path) -> set[str]:
    """Himpunan ``w:styleId`` dari ``word/styles.xml`` reference fixture."""
    with zipfile.ZipFile(reference) as archive:
        root = etree.fromstring(archive.read(STYLES_PART))
    return {
        style.get(W + "styleId") or ""
        for style in root.findall(W + "style")
        if style.get(W + "styleId")
    }


def _content_parts(package: DocumentPackage) -> tuple[str, ...]:
    """Part yang berisi teks dan boleh merujuk style."""
    names = [DOCUMENT_PART]
    names.extend(
        name
        for name in package.part_names
        if name.startswith(("word/header", "word/footer")) and name.endswith(".xml")
    )
    if package.has_part(FOOTNOTES_PART):
        names.append(FOOTNOTES_PART)
    return tuple(names)


def _style_references(root: etree._Element) -> set[str]:
    """Seluruh nilai ``pStyle`` dan ``rStyle`` yang dirujuk satu part."""
    references: set[str] = set()
    for tag in ("pStyle", "rStyle"):
        for element in root.iter(W + tag):
            value = element.get(W + "val")
            if value:
                references.add(value)
    return references


def _foreign_term_runs(root: etree._Element) -> list[str]:
    """Teks setiap run yang memakai ``rStyle`` ForeignTerm."""
    texts: list[str] = []
    for run in root.iter(W + "r"):
        properties = run.find(W + "rPr")
        if properties is None:
            continue
        style = properties.find(W + "rStyle")
        if style is not None and style.get(W + "val") == FOREIGN_TERM_STYLE:
            texts.append(_element_text(run))
    return texts


def _term_pattern(term: str) -> re.Pattern[str]:
    """Pola whole-word case-insensitive untuk satu istilah."""
    body = r"\s+".join(re.escape(part) for part in term.split())
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def _contains_term(text: str, term: str) -> bool:
    """True bila ``term`` muncul sebagai kata utuh di ``text``."""
    return _term_pattern(term).search(text) is not None


def _has_term_run(runs: list[str], term: str) -> bool:
    """True bila salah satu run berstyle istilah memuat ``term``."""
    normalized = term.casefold()
    return any(" ".join(run.split()).casefold() == normalized for run in runs)


def _paragraphs_with_sections(root: etree._Element) -> list[tuple[int, etree._Element]]:
    """Pasangan indeks section dan paragraf body dalam urutan dokumen."""
    body = root.find(W + "body")
    if body is None:
        return []
    paragraphs: list[tuple[int, etree._Element]] = []
    section = 0
    for paragraph in body.iter(W + "p"):
        paragraphs.append((section, paragraph))
        properties = paragraph.find(W + "pPr")
        if properties is not None and properties.find(W + "sectPr") is not None:
            section += 1
    return paragraphs


def _role_at(model: SourceModel, section: int) -> str | None:
    """Peran section menurut rencana sumber, atau None bila di luar rencana."""
    return model.roles[section] if section < len(model.roles) else None


def _paragraph_instructions(paragraph: etree._Element) -> list[str]:
    """Seluruh teks instruksi field pada satu paragraf."""
    return [element.text or "" for element in paragraph.iter(W + "instrText")]


def _is_main_toc(instruction: str) -> bool:
    r"""True untuk field TOC utama, bukan field ``TOC \f``/``\c`` daftar."""
    return (
        _TOC_INSTRUCTION.search(instruction) is not None
        and "\\f" not in instruction
        and "\\c" not in instruction
    )


def _has_main_toc(paragraph: etree._Element) -> bool:
    """True bila paragraf memuat field TOC utama."""
    return any(_is_main_toc(text) for text in _paragraph_instructions(paragraph))


def _seq_identifiers(root: etree._Element, *, styles: frozenset[str]) -> list[str]:
    """Identifier field SEQ pada paragraf dengan style tertentu."""
    found: list[str] = []
    for paragraph in root.iter(W + "p"):
        if _paragraph_style(paragraph) not in styles:
            continue
        for element in paragraph.iter(W + "instrText"):
            text = element.text or ""
            match = _SEQ_INSTRUCTION.match(text)
            if match is not None:
                found.append(match.group("identifier"))
    return found


def _list_toc_instructions(root: etree._Element) -> list[str]:
    """Instruksi field TOC pada paragraf style daftar."""
    found: list[str] = []
    for paragraph in root.iter(W + "p"):
        if _paragraph_style(paragraph) != "TableofFigures":
            continue
        for element in paragraph.iter(W + "instrText"):
            text = (element.text or "").strip()
            if text.startswith("TOC "):
                found.append(text)
    return found


def _numbering_values(section: etree._Element) -> tuple[str | None, str | None, bool]:
    """Format nomor, nilai start, dan keberadaan ``w:titlePg`` satu section."""
    number = section.find(W + "pgNumType")
    fmt = None if number is None else number.get(W + "fmt")
    start = None if number is None else number.get(W + "start")
    return fmt, start, section.find(W + "titlePg") is not None


def _expected_numbering(roles: tuple[str, ...]) -> list[tuple[str | None, str | None, bool]]:
    """Nilai nomor halaman dan title page yang diharapkan untuk setiap peran."""
    expected: list[tuple[str | None, str | None, bool]] = []
    for index, role in enumerate(roles):
        first = index == 0 or roles[index - 1] != role
        if role == "cover":
            expected.append((None, None, False))
        elif role == "front":
            expected.append(("lowerRoman", "1" if first else None, False))
        elif role == "body":
            expected.append(("decimal", "1" if first else None, True))
        elif role == "back":
            expected.append(("decimal", None, False))
        else:
            raise AssertionError(f"peran section tidak dikenal: {role}")
    return expected


def _heading_num_id(paragraph: etree._Element) -> str | None:
    """Nilai ``w:numPr/w:numId`` satu paragraf."""
    number = paragraph.find(f"{W}pPr/{W}numPr/{W}numId")
    return number.get(W + "val") if number is not None else None


def _bibliography_expectations(case: FormatFixture, name: str) -> list[str]:
    """Rangkai sitasi ``(Nama, Tahun)`` dari entri BibTeX fixture."""
    path = case.directory / name
    assert path.is_file(), f"bibliografi tidak ditemukan: {path}"
    text = path.read_text(encoding="utf-8")
    citations: list[str] = []
    for entry in _BIB_ENTRY.finditer(text):
        body = entry.group("body")
        author = _BIB_AUTHOR.search(body)
        year = _BIB_YEAR.search(body)
        if author is None or year is None:
            continue
        surname = author.group("author").strip().strip("{}").split(",")[0].strip().strip("{}")
        citations.append(f"({surname}, {year.group('year')})")
    return citations


def _attempt_build(source: Path, directory: Path) -> None:
    """Jalankan pipeline pada dokumen negatif; kegagalan dibiarkan naik."""
    run_pipeline(
        source,
        directory / "document.docx",
        PackageAdapter(),
        PipelineOptions(reference=REFERENCE_DOCX),
    )


def test_section_count_matches_source_roles(built: BuiltDocument) -> None:
    """Jumlah section DOCX sama dengan jumlah peran dari marker dan H1."""
    model = _load_source(built.case)
    sections = _sections(built.package.xml(DOCUMENT_PART))

    assert len(sections) == len(model.roles), (
        f"{built.case.name}: section {len(sections)} != peran {model.roles}"
    )


def test_used_styles_defined_in_reference(built: BuiltDocument) -> None:
    """Setiap pStyle dan rStyle yang dipakai ada di styles.xml reference."""
    known = _reference_style_ids(built.case.reference)
    used: set[str] = set()
    for part in _content_parts(built.package):
        used.update(_style_references(built.package.xml(part)))

    assert sorted(used - known) == [], (
        f"{built.case.name}: style tidak terdefinisi di reference: {sorted(used - known)}"
    )


def test_page_geometry_matches_reference(built: BuiltDocument) -> None:
    """PgSz dan pgMar setiap section sama dengan sectPr reference."""
    reference = _sections(_reference_root(built.case.reference))
    expected = _geometry(reference[-1])
    actual = [_geometry(section) for section in _sections(built.package.xml(DOCUMENT_PART))]

    assert actual != [], f"{built.case.name}: output tanpa w:sectPr"
    assert actual == [expected] * len(actual), (
        f"{built.case.name}: geometri {actual} != reference {expected}"
    )


def test_caption_text_matches_source_chapters(built: BuiltDocument) -> None:
    """Caption memakai label, separator, nomor bab body, dan judul sumber."""
    model = _load_source(built.case)
    table_label, figure_label, separator = _caption_settings(model)
    expected = [
        (
            TABLE_CAPTION_STYLE if caption.kind == "table" else FIGURE_CAPTION_STYLE,
            _expected_caption_text(
                caption,
                table_label=table_label,
                figure_label=figure_label,
                separator=separator,
            ),
        )
        for caption in model.captions
    ]
    actual = [
        (_paragraph_style(paragraph), _element_text(paragraph))
        for paragraph in built.package.xml(DOCUMENT_PART).iter(W + "p")
        if _paragraph_style(paragraph) in {TABLE_CAPTION_STYLE, FIGURE_CAPTION_STYLE}
    ]

    assert actual == expected, f"{built.case.name}: caption {actual} != {expected}"


def test_toc_heading_uses_titles_toc(built: BuiltDocument) -> None:
    """Judul TOC memakai ``titles.toc`` dengan pStyle TOCHeading."""
    model = _load_source(built.case)
    title = str(model.front_matter["titles"]["toc"])
    document = built.package.xml(DOCUMENT_PART)
    headings = [
        _element_text(paragraph)
        for paragraph in document.iter(W + "p")
        if _paragraph_style(paragraph) == TOC_HEADING_STYLE
    ]

    assert headings == [title], f"{built.case.name}: judul TOC {headings} != {[title]}"


def test_single_main_toc_field_without_default_title(built: BuiltDocument) -> None:
    """Hanya ada satu field TOC utama dan tidak ada judul bawaan Table of Contents."""
    document = built.package.xml(DOCUMENT_PART)
    main_fields = [
        element.text
        for element in document.iter(W + "instrText")
        if element.text and _is_main_toc(element.text)
    ]
    default_titles = [
        _element_text(paragraph)
        for paragraph in document.iter(W + "p")
        if _element_text(paragraph).strip().casefold() == DEFAULT_TOC_TITLE
    ]

    assert len(main_fields) == 1, f"{built.case.name}: field TOC utama {len(main_fields)}"
    assert default_titles == [], f"{built.case.name}: judul TOC bawaan {default_titles}"


def test_toc_position_between_cover_and_body(built: BuiltDocument) -> None:
    """Field TOC berada setelah blok sampul dan sebelum H1 body pertama."""
    model = _load_source(built.case)
    document = built.package.xml(DOCUMENT_PART)
    paragraphs = _paragraphs_with_sections(document)
    cover_positions = [
        index
        for index, (section, _paragraph) in enumerate(paragraphs)
        if _role_at(model, section) == "cover"
    ]
    body_heading_positions = [
        index
        for index, (section, paragraph) in enumerate(paragraphs)
        if _role_at(model, section) == "body" and _paragraph_style(paragraph) == "Heading1"
    ]
    toc_positions = [
        index for index, (_section, paragraph) in enumerate(paragraphs) if _has_main_toc(paragraph)
    ]

    assert toc_positions != [], f"{built.case.name}: field TOC tidak ditemukan"
    assert body_heading_positions != [], f"{built.case.name}: H1 body tidak ditemukan"
    cover_end = max(cover_positions) if cover_positions else -1
    assert all(position > cover_end for position in toc_positions), (
        f"{built.case.name}: TOC {toc_positions} muncul sebelum akhir sampul {cover_end}"
    )
    assert all(position < body_heading_positions[0] for position in toc_positions), (
        f"{built.case.name}: TOC {toc_positions} muncul setelah H1 body"
    )


def test_media_embedded_and_logo_referenced(built: BuiltDocument) -> None:
    """DOCX memuat media dan byte logo fixture benar-benar tertanam."""
    if built.case.logo is None:
        pytest.skip("fixture tanpa logo")
    media = [name for name in built.package.part_names if name.startswith("word/media/")]
    expected = sha256_file(built.case.logo)
    actual = [hashlib.sha256(built.package.part_bytes(name)).hexdigest() for name in media]

    assert media != [], f"{built.case.name}: DOCX tanpa media"
    assert expected in actual, f"{built.case.name}: logo tidak tertanam dalam {media}"


def test_no_default_title_or_author_paragraph(built: BuiltDocument) -> None:
    """Tidak ada paragraf pStyle Title atau Author dari blok metadata Pandoc."""
    styles = [
        _paragraph_style(paragraph) for paragraph in built.package.xml(DOCUMENT_PART).iter(W + "p")
    ]

    assert [style for style in styles if style in TITLE_STYLES] == []


def test_bibliography_citations_use_author_year_comma(built: BuiltDocument) -> None:
    """Sitasi memakai CSL ``(Nama, Tahun)``, bukan gaya Chicago tanpa koma."""
    model = _load_source(built.case)
    bibliography = model.front_matter.get("bibliography")
    if bibliography is None:
        pytest.skip("fixture tanpa bibliografi")
    citations = _bibliography_expectations(built.case, str(bibliography))
    paragraphs = [
        _element_text(paragraph) for paragraph in built.package.xml(DOCUMENT_PART).iter(W + "p")
    ]

    assert citations != [], f"{built.case.name}: bibliografi tanpa entri terbaca"
    assert [item for item in citations if not any(item in text for text in paragraphs)] == [], (
        f"{built.case.name}: sitasi tanpa koma tidak ditemukan: {citations}"
    )
    chicago = [item.replace(", ", " ") for item in citations]
    assert [item for item in chicago if any(item in text for text in paragraphs)] == [], (
        f"{built.case.name}: sitasi gaya Chicago terdeteksi: {chicago}"
    )


def test_page_numbering_follows_section_roles(built: BuiltDocument) -> None:
    """Nomor halaman mengikuti peran section dan back matter melanjutkan."""
    model = _load_source(built.case)
    actual = [_numbering_values(section) for section in _sections(built.package.xml(DOCUMENT_PART))]
    expected = _expected_numbering(model.roles)

    assert actual == expected, f"{built.case.name}: nomor halaman {actual} != {expected}"


def test_appendix_heading_is_unnumbered(built: BuiltDocument) -> None:
    """Heading Lampiran pada section back memakai ``numId=0``."""
    model = _load_source(built.case)
    if not model.appendix:
        pytest.skip("fixture tanpa heading Lampiran")
    paragraphs = _paragraphs_with_sections(built.package.xml(DOCUMENT_PART))
    headings = [
        paragraph
        for section, paragraph in paragraphs
        if _role_at(model, section) == "back"
        and _paragraph_style(paragraph) == "Heading1"
        and _element_text(paragraph).strip().casefold().startswith("lampiran")
    ]

    assert headings != [], f"{built.case.name}: heading Lampiran tidak ditemukan"
    assert [_heading_num_id(paragraph) for paragraph in headings] == ["0"] * len(headings)


def test_equation_seq_count_matches_display_math(built: BuiltDocument) -> None:
    """Setiap persamaan menerima satu field SEQ Persamaan tanpa field TC."""
    model = _load_source(built.case)
    identifiers = _seq_identifiers(built.package.xml(DOCUMENT_PART), styles=frozenset({"Equation"}))

    assert identifiers == ["Persamaan"] * model.equations, (
        f"{built.case.name}: SEQ persamaan {identifiers} != {model.equations}"
    )


def test_caption_seq_count_matches_source(built: BuiltDocument) -> None:
    """Jumlah field SEQ tabel dan gambar sama dengan jumlah caption sumber."""
    model = _load_source(built.case)
    identifiers = _seq_identifiers(
        built.package.xml(DOCUMENT_PART),
        styles=frozenset({TABLE_CAPTION_STYLE, FIGURE_CAPTION_STYLE}),
    )
    table_label, figure_label, _separator = _caption_settings(model)
    expected = [
        table_label if caption.kind == "table" else figure_label for caption in model.captions
    ]

    assert identifiers == expected, f"{built.case.name}: SEQ caption {identifiers} != {expected}"


def test_caption_lists_use_toc_c_not_tc(built: BuiltDocument) -> None:
    """Daftar tabel/gambar/persamaan memakai TOC c dengan label config."""
    model = _load_source(built.case)
    captions = model.front_matter["captions"]
    expected = {
        str(captions["table"]["label"]),
        str(captions["figure"]["label"]),
    }
    if "equation" in captions:
        expected.add(str(captions["equation"]["label"]))
    instructions = _list_toc_instructions(built.package.xml(DOCUMENT_PART))
    marker = "TOC " + chr(92) + "c "
    forbidden = "TOC " + chr(92) + "f "
    caption_fields = [text for text in instructions if marker in text]
    identifiers = {text.split('"')[1] for text in caption_fields if text.count('"') >= 2}

    assert caption_fields != [], f"{built.case.name}: tidak ada TOC c"
    assert identifiers, f"{built.case.name}: TOC c tanpa identifier"
    assert identifiers <= expected, f"{built.case.name}: identifier {identifiers} != {expected}"
    assert all(forbidden not in text for text in caption_fields), (
        f"{built.case.name}: TOC f pada daftar caption: {caption_fields}"
    )


def test_foreign_terms_styled_in_body_and_footnote(built: BuiltDocument) -> None:
    """Istilah glosarium pada prosa body dan footnote memakai rStyle ForeignTerm."""
    model = _load_source(built.case)
    body_terms = [term for term in model.terms if _contains_term(model.prose_text, term)]
    note_terms = [term for term in model.terms if _contains_term(model.footnote_text, term)]
    body_runs = _foreign_term_runs(built.package.xml(DOCUMENT_PART))
    note_runs = (
        _foreign_term_runs(built.package.xml(FOOTNOTES_PART))
        if built.package.has_part(FOOTNOTES_PART)
        else []
    )

    assert body_terms != [], f"{built.case.name}: fixture tanpa istilah di prosa body"
    assert note_terms != [], f"{built.case.name}: fixture tanpa istilah di footnote"
    assert [term for term in body_terms if not _has_term_run(body_runs, term)] == [], (
        f"{built.case.name}: istilah body tidak bergaya ForeignTerm: {body_runs}"
    )
    assert [term for term in note_terms if not _has_term_run(note_runs, term)] == [], (
        f"{built.case.name}: istilah footnote tidak bergaya ForeignTerm: {note_runs}"
    )


def test_no_forbidden_direct_formatting(built: BuiltDocument) -> None:
    """Tidak ada direct formatting di luar allowlist menurut verify package."""
    violations = [
        violation
        for violation in verify_package(built.package, caption_labels={})
        if violation.code == FORMAT_CODE
    ]

    assert violations == [], f"{built.case.name}: {violations}"


def test_build_does_not_write_update_fields(built: BuiltDocument) -> None:
    """Build tidak menulis ``w:updateFields``; update field dilakukan manual."""
    settings = built.package.xml("word/settings.xml")

    assert settings.find(W + "updateFields") is None


def test_fields_balanced(built: BuiltDocument) -> None:
    """Struktur fldChar seimbang pada dokumen, footnote, header, dan footer."""
    problems: list[str] = []
    for part in _content_parts(built.package):
        problems.extend(
            f"{part}: {problem}" for problem in field_balance_problems(built.package.xml(part))
        )

    assert problems == [], f"{built.case.name}: {problems}"


def test_manifest_hash_matches_output(built: BuiltDocument) -> None:
    """Manifest build memuat hash input dan output yang cocok dengan berkas nyata."""
    payload = json.loads(built.result.manifest.read_text(encoding="utf-8"))
    output = built.result.output

    assert verify_manifest(payload, base_dir=output.parent) is True
    assert payload["input"]["sha256"] == sha256_file(built.case.document)
    assert payload["output"]["sha256"] == sha256_file(output)


def test_body_order_rejects_subheading_before_heading_one(tmp_path: Path) -> None:
    """H2 sebelum H1 pertama pada body ditolak dengan ``CFG-BODY-ORDER``."""
    source = NEGATIVE_ROOT / "body-order" / "document.md"

    with pytest.raises(DocxNextError, match="CFG-BODY-ORDER") as error:
        _attempt_build(source, tmp_path)
    assert error.value.code == "CFG-BODY-ORDER"


def test_missing_caption_label_is_rejected(tmp_path: Path) -> None:
    """Label caption yang hilang ditolak dengan ``CAPTION-CONFIG``."""
    source = NEGATIVE_ROOT / "missing-caption-label" / "document.md"

    with pytest.raises(DocxNextError, match="CAPTION-CONFIG") as error:
        _attempt_build(source, tmp_path)
    assert error.value.code == "CAPTION-CONFIG"
