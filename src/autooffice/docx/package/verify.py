r"""Verifikasi read-only paket DOCX sebelum dinyatakan siap.

Pemeriksaan yang dijalankan:

1. paragraf body tidak memakai direct formatting terlarang, yaitu ``rFonts``,
   ``w:sz``, ``w:jc``, atau ``w:ind``, kecuali paragraf caption, isi tabel,
   dan blok kode; paragraf berstyle ``Bibliography`` dan turunannya hanya
   dikecualikan dari ``w:jc``/``w:ind`` karena Pandoc dan citeproc menulis
   indentasi serta perataan entri daftar pustaka secara langsung, sedangkan
   ``rFonts`` dan ``w:sz`` tetap diperiksa;
2. setiap ``pStyle``, ``rStyle``, dan ``tblStyle`` yang dirujuk dokumen,
   footer, header, atau footnote ada di ``word/styles.xml``;
3. setiap section memiliki ``w:footerReference`` default yang menunjuk part
   footer nyata;
4. struktur ``w:fldChar`` seimbang;
5. referensi footnote dan part footnote konsisten;
6. caption non-layout di luar sel tabel memuat tepat satu field ``SEQ``
   dengan cache numerik; caption berprefix label aktif tanpa field ditolak,
   sedangkan caption tanpa prefix (mis. caption otomatis nonaktif) boleh;
7. daftar caption memakai ``TOC \\c`` dan hanya lampiran boleh ``TOC \\f``;
8. reference memiliki style wajib dengan tipe yang benar.

Modul ini tidak memutasi paket, tidak menulis berkas, dan tidak menjalankan
Word. Pelanggaran dikembalikan sebagai :class:`Violation`; :func:`verify_or_raise`
melempar :class:`PackageVerifyError` bila daftar tidak kosong.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from lxml import etree

from ..caption_prefix import ENGLISH_LABELS, find_prefix
from ..reference_styles import REQUIRED_REFERENCE_STYLES
from . import fields
from .docx import (
    DOCUMENT_PART,
    FOOTER_RELATIONSHIP,
    FOOTNOTES_PART,
    FOOTNOTES_RELATIONSHIP,
    STYLES_PART,
    DocumentPackage,
    W,
)
from .errors import (
    FieldError,
    FooterError,
    FootnoteError,
    PackageError,
    PackageVerifyError,
    SectionError,
)
from .footnotes import referenced_footnote_ids, verify_references
from .sections import iter_sections

FORMAT_CODE = PackageVerifyError.default_code
SECTION_CODE = SectionError.default_code
FOOTER_CODE = FooterError.default_code
FIELD_CODE = FieldError.default_code
FOOTNOTE_CODE = FootnoteError.default_code
ABSOLUTE_PATH_CODE = "PACKAGE-ABSOLUTE-PATH"
ABSOLUTE_PATH_PATTERN = re.compile(
    r"^(?:[A-Za-z]:[\\/]|\\\\|\\[^\\]|/[^/]|//|file:///[^/])",
    re.IGNORECASE,
)
CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
CORE_PROPERTIES_PART = "docProps/core.xml"

PARAGRAPH_FORMATTING_TAGS = ("jc", "ind")
RUN_FORMATTING_TAGS = ("rFonts", "sz")
STYLE_REFERENCE_TAGS = ("pStyle", "rStyle", "tblStyle")
EXEMPT_STYLE_TOKENS = ("caption", "table", "code", "verbatim", "source")
BIBLIOGRAPHY_STYLE_TOKEN = "bibliography"
CAPTION_STYLES = frozenset({"TableCaption", "ImageCaption"})
EQUATION_STYLE = "Equation"
LIST_STYLE = "TableofFigures"
SEQ_PATTERN = re.compile(r"^SEQ\s+(?P<identifier>\S+)(?:\s|$)")
SEQ_RESULT_PATTERN = re.compile(r"^\d+$")
LITERAL_CAPTION_PATTERN = re.compile(r"^\s*\S+\s+\d+\.\d+\b")
LITERAL_EQUATION_PATTERN = re.compile(r"^\s*\(\d+\.\d+\)")
REQUIRED_EQUATION_PATTERN = re.compile(r"^\s*\(\d+\.")
APPENDIX_TOC_SWITCH = '\\f "Appendix"'
LAYOUT_TABLE_STYLES = frozenset({"TableLayout", "FigureTable"})
REFERENCE_FIX = "Gunakan reference bawaan atau jalankan `uv run python tools/reference/build.py`."


@dataclass(frozen=True)
class _CaptionExpectation:
    """Status verifikasi caption dan label aktif untuk parser prefix."""

    required: bool
    labels: Mapping[str, str]


@dataclass(frozen=True)
class Violation:
    """Satu pelanggaran verifikasi dengan kode, part, dan pesan."""

    code: str
    part: str
    message: str


def _style_exempt(style_id: str | None) -> bool:
    """True untuk style caption, tabel, atau kode yang boleh punya format langsung."""

    if not style_id:
        return False
    normalized = style_id.casefold()
    return any(token in normalized for token in EXEMPT_STYLE_TOKENS)


def _is_bibliography_style(style_id: str | None) -> bool:
    """True untuk style id daftar pustaka seperti ``Bibliography``."""

    if not style_id:
        return False
    return BIBLIOGRAPHY_STYLE_TOKEN in style_id.casefold()


def _paragraph_style(paragraph: etree._Element) -> str | None:
    """``w:pStyle/@w:val`` sebuah paragraf."""

    properties = paragraph.find(W + "pPr")
    if properties is None:
        return None
    style = properties.find(W + "pStyle")
    return style.get(W + "val") if style is not None else None


def _style_parents(styles: etree._Element) -> dict[str, str]:
    """Peta ``w:styleId`` ke ``w:basedOn/@w:val`` dari ``w:styles``."""

    parents: dict[str, str] = {}
    for style in styles.findall(W + "style"):
        style_id = style.get(W + "styleId")
        based_on = style.find(W + "basedOn")
        if style_id and based_on is not None and based_on.get(W + "val"):
            parents[style_id] = based_on.get(W + "val") or ""
    return parents


def _inherits_bibliography(style_id: str, parents: dict[str, str]) -> bool:
    """True bila ``style_id`` adalah style daftar pustaka atau turunannya."""

    current: str | None = style_id
    while current:
        if _is_bibliography_style(current):
            return True
        current = parents.get(current)
    return False


def _bibliography_style_ids(package: DocumentPackage) -> set[str]:
    """Style daftar pustaka dan turunannya menurut rantai ``w:basedOn``.

    Pandoc dan citeproc menulis indentasi serta perataan entri daftar pustaka
    sebagai format langsung. Format itu sah, jadi paragraf dengan style ini
    dikecualikan dari pemeriksaan ``w:jc``/``w:ind``; pemeriksaan ``rFonts``
    dan ``w:sz`` tetap berlaku.
    """

    if not package.has_part(STYLES_PART):
        return set()
    parents = _style_parents(package.xml(STYLES_PART))
    return {
        style_id for style_id in _style_ids(package) if _inherits_bibliography(style_id, parents)
    }


def _inside_table(paragraph: etree._Element) -> bool:
    """True bila paragraf berada di dalam ``w:tbl``."""

    parent = paragraph.getparent()
    while parent is not None:
        if parent.tag == W + "tbl":
            return True
        parent = parent.getparent()
    return False


def _paragraph_exempt(paragraph: etree._Element) -> bool:
    """Paragraf caption, tabel, dan kode dikecualikan dari pemeriksaan format."""

    return _inside_table(paragraph) or _style_exempt(_paragraph_style(paragraph))


def _run_exempt(run: etree._Element) -> bool:
    """Run dengan style kode dikecualikan dari pemeriksaan format langsung."""

    properties = run.find(W + "rPr")
    if properties is None:
        return False
    style = properties.find(W + "rStyle")
    return _style_exempt(style.get(W + "val") if style is not None else None)


def _formatting_violations(
    properties: etree._Element | None,
    tags: tuple[str, ...],
    message: str,
) -> list[Violation]:
    """Pelanggaran untuk tag format langsung pada satu ``w:rPr``/``w:pPr``."""

    if properties is None:
        return []
    return [
        Violation(FORMAT_CODE, DOCUMENT_PART, f"{message}: {tag}")
        for tag in tags
        if properties.find(W + tag) is not None
    ]


def _paragraph_violations(
    paragraph: etree._Element,
    position: int,
    bibliography_styles: set[str],
) -> list[Violation]:
    """Pelanggaran format langsung pada satu paragraf dan run-runnya.

    Paragraf berstyle daftar pustaka tidak diperiksa ``w:jc``/``w:ind`` karena
    keduanya bagian keluaran citeproc, tetapi ``rFonts``/``w:sz`` tetap
    diperiksa pada paragraf dan run-runnya.
    """

    if _paragraph_exempt(paragraph):
        return []
    label = f"paragraf body {position}"
    properties = paragraph.find(W + "pPr")
    style_id = _paragraph_style(paragraph)
    violations = (
        []
        if style_id in bibliography_styles
        else _formatting_violations(properties, PARAGRAPH_FORMATTING_TAGS, label)
    )
    if properties is not None:
        violations.extend(
            _formatting_violations(
                properties.find(W + "rPr"),
                RUN_FORMATTING_TAGS,
                f"{label} (rPr paragraf)",
            )
        )
    for run in paragraph.iter(W + "r"):
        if _run_exempt(run):
            continue
        violations.extend(
            _formatting_violations(
                run.find(W + "rPr"),
                RUN_FORMATTING_TAGS,
                f"{label} (rPr run)",
            )
        )
    return violations


def _body_violations(package: DocumentPackage) -> list[Violation]:
    """Direct formatting terlarang pada seluruh paragraf body."""

    root = package.xml(DOCUMENT_PART)
    body = root.find(W + "body")
    if body is None:
        return [Violation(FORMAT_CODE, DOCUMENT_PART, "word/document.xml tanpa w:body")]
    bibliography_styles = _bibliography_style_ids(package)
    violations: list[Violation] = []
    for position, paragraph in enumerate(body.iter(W + "p"), start=1):
        violations.extend(_paragraph_violations(paragraph, position, bibliography_styles))
    return violations


def _style_types(package: DocumentPackage) -> dict[str, str | None]:
    """Peta ``styleId`` ke atribut ``w:type`` pada ``styles.xml``."""
    if not package.has_part(STYLES_PART):
        return {}
    root = package.xml(STYLES_PART)
    return {
        style.get(W + "styleId"): style.get(W + "type")
        for style in root.findall(W + "style")
        if style.get(W + "styleId") is not None
    }


def _style_ids(package: DocumentPackage) -> set[str]:
    """Himpunan ``w:styleId`` dari ``word/styles.xml``."""

    root = package.xml(STYLES_PART)
    return {
        style.get(W + "styleId") or ""
        for style in root.findall(W + "style")
        if style.get(W + "styleId")
    }


def _style_parts(package: DocumentPackage) -> tuple[str, ...]:
    """Part yang boleh merujuk style: dokumen, footnote, header, dan footer."""

    names = [DOCUMENT_PART]
    for name in package.part_names:
        if name == FOOTNOTES_PART or name.startswith(("word/header", "word/footer")):
            names.append(name)
    return tuple(names)


def _style_violations(package: DocumentPackage) -> list[Violation]:
    """Style yang dirujuk tetapi tidak terdefinisi di ``styles.xml``."""

    if not package.has_part(STYLES_PART):
        return [Violation(FORMAT_CODE, STYLES_PART, "part styles.xml tidak ada")]
    known = _style_ids(package)
    violations: list[Violation] = []
    seen: set[tuple[str, str]] = set()
    for part in _style_parts(package):
        root = package.xml(part)
        for tag in STYLE_REFERENCE_TAGS:
            for element in root.iter(W + tag):
                reference = element.get(W + "val")
                if not reference or reference in known or (part, reference) in seen:
                    continue
                seen.add((part, reference))
                violations.append(
                    Violation(
                        FORMAT_CODE,
                        part,
                        f"style {reference!r} tidak terdefinisi di word/styles.xml",
                    )
                )
    return violations


def _section_violations(package: DocumentPackage) -> list[Violation]:
    """Setiap section wajib punya footer default yang resolve."""

    try:
        sections = iter_sections(package)
    except SectionError as error:
        return [Violation(SECTION_CODE, DOCUMENT_PART, str(error))]
    violations: list[Violation] = []
    for section in sections:
        references = section.sect_pr.findall(W + "footerReference")
        reference_types = {element.get(W + "type") or "default" for element in references}
        if "default" not in reference_types:
            violations.append(
                Violation(
                    FOOTER_CODE,
                    DOCUMENT_PART,
                    f"section {section.index} tidak punya footerReference default",
                )
            )
        for reference in references:
            relationship_id = reference.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            if not relationship_id:
                violations.append(
                    Violation(
                        FOOTER_CODE,
                        DOCUMENT_PART,
                        f"section {section.index} punya footerReference tanpa r:id",
                    )
                )
                continue
            relationship = package.relationship(DOCUMENT_PART, relationship_id)
            target = package.resolve_relationship(DOCUMENT_PART, relationship_id)
            if (
                relationship is None
                or relationship.type != FOOTER_RELATIONSHIP
                or target is None
                or not package.has_part(target)
            ):
                violations.append(
                    Violation(
                        FOOTER_CODE,
                        DOCUMENT_PART,
                        f"footerReference {relationship_id} section {section.index} tidak resolve",
                    )
                )
    return violations


def _field_violations(package: DocumentPackage) -> list[Violation]:
    """Struktur field tidak seimbang pada dokumen dan part pendamping."""

    violations: list[Violation] = []
    for part in _style_parts(package):
        for problem in fields.field_balance_problems(package.xml(part)):
            violations.append(Violation(FIELD_CODE, part, problem))
    return violations


def _text_outside_fields(paragraph: etree._Element) -> str:
    """Teks ``w:t`` di luar hasil field kompleks."""
    parts: list[str] = []
    depth = 0
    for element in paragraph.iter():
        if element.tag == W + "fldChar":
            kind = element.get(W + "fldCharType")
            if kind == "begin":
                depth += 1
            elif kind == "end" and depth:
                depth -= 1
            continue
        if element.tag == W + "t" and depth == 0:
            parts.append(element.text or "")
    return "".join(parts)


def _field_violation(message: str) -> Violation:
    """Bangun pelanggaran field pada ``word/document.xml``."""
    return Violation(FIELD_CODE, DOCUMENT_PART, message)


def _literal_pattern(style: str) -> re.Pattern[str]:
    """Pola nomor literal untuk style caption atau persamaan."""
    if style == EQUATION_STYLE:
        return LITERAL_EQUATION_PATTERN
    return LITERAL_CAPTION_PATTERN


def _without_seq_violations(
    label: str,
    style: str,
    literal: str,
    instructions: list[str],
    expectation: _CaptionExpectation,
) -> list[Violation]:
    """Pelanggaran caption/persamaan tanpa field ``SEQ``.

    Teks pendamping tanpa prefix label aktif (misalnya judul biasa saat
    caption nonaktif) dilewati. Caption berprefix label aktif tetap wajib
    berfield.
    """
    violations: list[Violation] = []
    if any(instruction.startswith("TC ") for instruction in instructions):
        violations.append(
            _field_violation(f"{label} memuat field TC; daftar caption memakai TOC \\c")
        )
    if not literal.strip():
        return violations
    if expectation.required:
        if style == EQUATION_STYLE:
            if REQUIRED_EQUATION_PATTERN.match(literal) is None:
                return violations
        elif (
            find_prefix(
                literal,
                (*expectation.labels.values(), *ENGLISH_LABELS),
            )
            is None
        ):
            return violations
        violations.append(_field_violation(f"{label} tidak memuat field SEQ: {literal.strip()!r}"))
        return violations
    if _literal_pattern(style).match(literal) is not None:
        violations.append(
            _field_violation(f"{label} memuat nomor literal tanpa field SEQ: {literal.strip()!r}")
        )
    return violations


def _seq_violations(
    label: str,
    style: str,
    literal: str,
    instructions: list[str],
    seq: list[fields.Field],
) -> list[Violation]:
    """Pelanggaran isi field ``SEQ`` pada caption/persamaan."""
    if len(seq) != 1:
        return [_field_violation(f"{label} memuat {len(seq)} field SEQ; wajib tepat satu")]
    violations: list[Violation] = []
    seq_field = seq[0]
    match = SEQ_PATTERN.match(seq_field.instruction)
    identifier = match.group("identifier") if match is not None else ""
    if "\\s 1" not in seq_field.instruction:
        violations.append(
            _field_violation(f"{label} field SEQ tanpa reset '\\\\s 1': {seq_field.instruction!r}")
        )
    if SEQ_RESULT_PATTERN.fullmatch(seq_field.result.strip()) is None:
        violations.append(
            _field_violation(f"{label} field SEQ tanpa cache numerik: {seq_field.result.strip()!r}")
        )
    first = literal.strip().split(maxsplit=1)[0] if literal.strip() else ""
    if style in CAPTION_STYLES and first != identifier:
        violations.append(
            _field_violation(
                f"{label} label {first!r} tidak sama dengan identifier SEQ {identifier!r}"
            )
        )
    if any(instruction.startswith("TC ") for instruction in instructions):
        violations.append(
            _field_violation(f"{label} masih memuat field TC; daftar caption memakai TOC \\c")
        )
    if _literal_pattern(style).match(literal) is not None:
        violations.append(
            _field_violation(f"{label} memuat nomor literal di luar field: {literal.strip()!r}")
        )
    return violations


def _next_table_is_layout(paragraph: etree._Element) -> bool:
    """True bila paragraf caption diikuti tabel layout tanpa nomor."""
    sibling = paragraph.getnext()
    while sibling is not None and not isinstance(sibling.tag, str):
        sibling = sibling.getnext()
    if sibling is None or sibling.tag != W + "tbl":
        return False
    properties = sibling.find(W + "tblPr")
    if properties is None:
        return False
    style = properties.find(W + "tblStyle")
    return style is not None and style.get(W + "val") in LAYOUT_TABLE_STYLES


def _caption_violations(
    package: DocumentPackage,
    *,
    require_caption_fields: bool,
    caption_labels: Mapping[str, str] | None,
) -> list[Violation]:
    """Caption dan persamaan wajib memakai field ``SEQ`` native.

    Nomor bab boleh literal Arab karena tidak ada switch ``STYLEREF`` yang
    memaksa angka Arab saat heading memakai Romawi. Field ``SEQ`` wajib punya
    cache numerik agar daftar dan viewer non-Word tidak menerima angka kosong.
    Caption tabel layout tanpa ``SEQ`` dilewati.
    """
    body = package.xml(DOCUMENT_PART).find(W + "body")
    if body is None:
        return []
    expectation = _CaptionExpectation(
        required=require_caption_fields,
        labels={} if caption_labels is None else caption_labels,
    )
    violations: list[Violation] = []
    for position, paragraph in enumerate(body.iter(W + "p"), start=1):
        if _inside_table(paragraph):
            continue
        style = _paragraph_style(paragraph)
        if style not in CAPTION_STYLES and style != EQUATION_STYLE:
            continue
        read = list(fields.read_fields(paragraph))
        instructions = [item.instruction for item in read]
        seq = [item for item in read if SEQ_PATTERN.match(item.instruction)]
        literal = _text_outside_fields(paragraph)
        label = f"caption {position} ({style})"
        if not seq:
            if _next_table_is_layout(paragraph):
                continue
            violations.extend(
                _without_seq_violations(
                    label,
                    style,
                    literal,
                    instructions,
                    expectation,
                )
            )
            continue
        violations.extend(_seq_violations(label, style, literal, instructions, seq))
    return violations


def _list_field_violations(package: DocumentPackage) -> list[Violation]:
    r"""Daftar caption memakai ``TOC \c``; hanya lampiran boleh ``TOC \f``."""
    body = package.xml(DOCUMENT_PART).find(W + "body")
    if body is None:
        return []
    violations: list[Violation] = []
    for position, paragraph in enumerate(body.iter(W + "p"), start=1):
        style = _paragraph_style(paragraph)
        for field in fields.read_fields(paragraph):
            instruction = field.instruction
            if not instruction.startswith("TOC"):
                continue
            if "\\f" in instruction and APPENDIX_TOC_SWITCH not in instruction:
                violations.append(
                    Violation(
                        FIELD_CODE,
                        DOCUMENT_PART,
                        f"field TOC daftar paragraf {position} memakai \\f yang bukan "
                        f"lampiran: {instruction!r}",
                    )
                )
            elif style == LIST_STYLE and "\\c" not in instruction and "\\f" not in instruction:
                violations.append(
                    Violation(
                        FIELD_CODE,
                        DOCUMENT_PART,
                        f"field TOC daftar paragraf {position} tanpa switch \\c atau \\f",
                    )
                )
    return violations


def _footnote_violations(package: DocumentPackage) -> list[Violation]:
    """Referensi footnote menggantung dan part footnote tanpa relationship."""

    violations: list[Violation] = []
    if package.has_part(FOOTNOTES_PART):
        relationships = package.relationships(DOCUMENT_PART)
        connected = any(
            relationship.type == FOOTNOTES_RELATIONSHIP
            and package.resolve_relationship(DOCUMENT_PART, relationship.id) == FOOTNOTES_PART
            for relationship in relationships
        )
        if not connected:
            violations.append(
                Violation(
                    FOOTNOTE_CODE,
                    DOCUMENT_PART,
                    "word/footnotes.xml tidak punya relationship dari document.xml",
                )
            )
    elif referenced_footnote_ids(package):
        violations.append(
            Violation(
                FOOTNOTE_CODE,
                DOCUMENT_PART,
                "ada w:footnoteReference tetapi word/footnotes.xml tidak ada",
            )
        )
    for problem in verify_references(package):
        violations.append(Violation(FOOTNOTE_CODE, FOOTNOTES_PART, problem))
    return violations


def _metadata_values(part_name: str, root: etree._Element) -> Iterator[tuple[str, str]]:
    r"""Hasilkan nama properti dan nilai teks dari part metadata.

    Nilai di dalam ``vt:vector`` ikut diperiksa karena tetap dapat membawa
    path absolut. Nilai yang dimulai backslash seperti ``\alpha`` juga
    ditandai: metadata engine tidak wajar dimulai dengan backslash, dan
    membedakannya dari rooted Windows tidak mungkin tanpa menebak.
    """
    if part_name == CUSTOM_PROPERTIES_PART:
        for property_element in root:
            name = property_element.get("name") or etree.QName(property_element).localname
            for element in property_element.iter():
                value = (element.text or "").strip()
                if value:
                    yield name, value
        return
    for element in root.iter():
        value = (element.text or "").strip()
        if value:
            yield etree.QName(element).localname, value


def _absolute_path_violations(package: DocumentPackage) -> list[Violation]:
    """Tolak path absolut yang bocor ke custom atau core properties."""
    violations: list[Violation] = []
    for part_name in (CUSTOM_PROPERTIES_PART, CORE_PROPERTIES_PART):
        if not package.has_part(part_name):
            continue
        root = package.xml(part_name)
        for name, value in _metadata_values(part_name, root):
            if ABSOLUTE_PATH_PATTERN.match(value) is not None:
                violations.append(
                    Violation(
                        ABSOLUTE_PATH_CODE,
                        part_name,
                        f"properti {name} memuat path absolut: {value}",
                    )
                )
    return violations


def verify_reference_styles(package: DocumentPackage) -> None:
    """Pastikan reference punya style wajib dengan tipe yang benar.

    Pesan menyertakan langkah perbaikan karena reference yang salah biasanya
    berasal dari salinan lama atau file yang diedit manual.
    """
    if not package.has_part(STYLES_PART):
        raise PackageVerifyError(f"reference tidak memiliki {STYLES_PART}. {REFERENCE_FIX}")
    present = _style_types(package)
    missing = sorted(set(REQUIRED_REFERENCE_STYLES) - set(present))
    wrong_type = sorted(
        f"{style_id} (tipe {present[style_id]}, harus {style_type})"
        for style_id, style_type in REQUIRED_REFERENCE_STYLES.items()
        if style_id in present and present[style_id] != style_type
    )
    if not missing and not wrong_type:
        return
    details: list[str] = []
    if missing:
        details.append("tidak ada: " + ", ".join(missing))
    if wrong_type:
        details.append("tipe salah: " + "; ".join(wrong_type))
    raise PackageVerifyError(
        "reference tidak memiliki style wajib bertipe benar ("
        + "; ".join(details)
        + "). "
        + REFERENCE_FIX
    )


def verify_package(
    package: DocumentPackage,
    *,
    require_caption_fields: bool = False,
    caption_labels: Mapping[str, str] | None = None,
) -> tuple[Violation, ...]:
    """Jalankan seluruh pemeriksaan read-only dan kembalikan pelanggaran."""

    try:
        violations: list[Violation] = []
        violations.extend(_absolute_path_violations(package))
        violations.extend(_body_violations(package))
        violations.extend(_style_violations(package))
        violations.extend(_section_violations(package))
        violations.extend(_field_violations(package))
        violations.extend(
            _caption_violations(
                package,
                require_caption_fields=require_caption_fields,
                caption_labels=caption_labels,
            )
        )
        violations.extend(_list_field_violations(package))
        violations.extend(_footnote_violations(package))
    except PackageError as error:
        return (Violation(error.code, "", str(error)),)
    return tuple(violations)


def verify_or_raise(
    package: DocumentPackage,
    *,
    require_caption_fields: bool = False,
    caption_labels: Mapping[str, str] | None = None,
) -> None:
    """Lempar :class:`PackageVerifyError` bila verifikasi menemukan pelanggaran."""

    problems = verify_package(
        package,
        require_caption_fields=require_caption_fields,
        caption_labels=caption_labels,
    )
    if not problems:
        return
    details = "; ".join(f"{problem.code} {problem.part}: {problem.message}" for problem in problems)
    code = (
        ABSOLUTE_PATH_CODE
        if any(problem.code == ABSOLUTE_PATH_CODE for problem in problems)
        else PackageVerifyError.default_code
    )
    raise PackageVerifyError(f"{len(problems)} pelanggaran: {details}", code=code)
