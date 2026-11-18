"""Penerapan peran section, nomor halaman, dan part footer.

`apply_sections` membaca seluruh ``w:sectPr`` pada ``word/document.xml``,
mencocokkan jumlahnya dengan daftar peran, lalu menulis:

- ``w:pgNumType``: ``lowerRoman`` dengan ``start=1`` untuk section pertama
  setiap rentang front matter, ``decimal`` dengan ``start=1`` untuk section
  pertama setiap rentang body, dan ``decimal`` tanpa ``start`` untuk section
  berikutnya pada rentang yang sama serta untuk back matter; cover tidak
  memakai format nomor;
- ``w:titlePg`` untuk body;
- ``w:footerReference`` default dan first sesuai peran.

Footer baru dibuat sebagai part ``word/footerN.xml`` beserta relationship dan
``Override`` content type. Footer cover kosong, footer lain memuat field
``PAGE``. Modul ini tidak menulis ``rFonts``, ``w:sz``, ``w:jc``, atau
``w:ind``; perataan dan tipografi footer sepenuhnya milik style part.
"""

import posixpath
from collections.abc import Sequence
from dataclasses import dataclass

from lxml import etree

from . import fields
from .docx import (
    DOCUMENT_PART,
    FOOTER_CONTENT_TYPE,
    FOOTER_RELATIONSHIP,
    R_NS,
    W_NS,
    DocumentPackage,
    R,
    W,
)
from .errors import FooterError, SectionError

PPR_ORDER = (
    "pStyle",
    "keepNext",
    "keepLines",
    "pageBreakBefore",
    "framePr",
    "widowControl",
    "numPr",
    "suppressLineNumbers",
    "pBdr",
    "shd",
    "tabs",
    "suppressAutoHyphens",
    "kinsoku",
    "wordWrap",
    "overflowPunct",
    "topLinePunct",
    "autoSpaceDE",
    "autoSpaceDN",
    "bidi",
    "adjustRightInd",
    "snapToGrid",
    "spacing",
    "ind",
    "contextualSpacing",
    "mirrorIndents",
    "suppressOverlap",
    "jc",
    "textDirection",
    "textAlignment",
    "textboxTightWrap",
    "outlineLvl",
    "divId",
    "cnfStyle",
    "rPr",
    "sectPr",
    "pPrChange",
)

HEADING_STYLE_IDS = frozenset({"Heading1", "Heading2", "Heading3"})
UNNUMBERED_ROLES = frozenset({"front", "back"})

SECTPR_ORDER = (
    "headerReference",
    "footerReference",
    "footnotePr",
    "endnotePr",
    "type",
    "pgSz",
    "pgMar",
    "paperSrc",
    "pgBorders",
    "lnNumType",
    "pgNumType",
    "cols",
    "formProt",
    "vAlign",
    "noEndnote",
    "titlePg",
    "textDirection",
    "bidi",
    "rtlGutter",
    "docGrid",
    "printerSettings",
    "sectPrChange",
)


@dataclass(frozen=True)
class Section:
    """Satu ``w:sectPr`` pada dokumen beserta indeks urutnya."""

    index: int
    sect_pr: etree._Element


@dataclass(frozen=True)
class SectionRule:
    """Aturan nomor halaman dan footer untuk satu peran section."""

    number_format: str | None
    number_start: int | None
    title_page: bool
    footer_types: tuple[str, ...]
    page_footer: bool


@dataclass(frozen=True)
class SectionState:
    """Nilai efektif satu section setelah aturan peran diterapkan."""

    index: int
    role: str
    number_format: str | None
    number_start: int | None
    title_page: bool
    footer_ids: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SectionsResult:
    """Hasil penerapan peran section dan daftar part footer yang dibuat."""

    sections: tuple[SectionState, ...]
    created_parts: tuple[str, ...]


ROLE_RULES: dict[str, SectionRule] = {
    "cover": SectionRule(
        number_format=None,
        number_start=None,
        title_page=False,
        footer_types=("default",),
        page_footer=False,
    ),
    "front": SectionRule(
        number_format="lowerRoman",
        number_start=1,
        title_page=False,
        footer_types=("default",),
        page_footer=True,
    ),
    "body": SectionRule(
        number_format="decimal",
        number_start=1,
        title_page=True,
        footer_types=("default", "first"),
        page_footer=True,
    ),
    "back": SectionRule(
        number_format="decimal",
        number_start=None,
        title_page=False,
        footer_types=("default",),
        page_footer=True,
    ),
}


def iter_sections(package: DocumentPackage) -> tuple[Section, ...]:
    """Seluruh ``w:sectPr`` pada body dokumen dalam urutan kemunculan."""

    root = package.xml(DOCUMENT_PART)
    body = root.find(W + "body")
    if body is None:
        raise SectionError("word/document.xml tidak memiliki w:body")
    sections: list[Section] = []
    for element in body.iter(W + "sectPr"):
        parent = element.getparent()
        if parent is not None and parent.tag == W + "sectPrChange":
            continue
        sections.append(Section(index=len(sections), sect_pr=element))
    if not sections:
        raise SectionError("dokumen tidak memiliki w:sectPr")
    return tuple(sections)


def _rule(role: str) -> SectionRule:
    """Aturan peran atau :class:`SectionError` untuk nama yang tidak dikenal."""

    try:
        return ROLE_RULES[role]
    except KeyError as error:
        raise SectionError(f"peran section tidak dikenal: {role!r}") from error


def _insert_ordered(parent: etree._Element, child: etree._Element) -> None:
    """Sisipkan anak ``w:sectPr`` menurut urutan schema ECMA-376."""

    name = etree.QName(child).localname
    if name not in SECTPR_ORDER:
        parent.append(child)
        return
    target = SECTPR_ORDER.index(name)
    position = len(parent)
    for index, existing in enumerate(parent):
        existing_name = etree.QName(existing).localname
        if existing_name in SECTPR_ORDER and SECTPR_ORDER.index(existing_name) > target:
            position = index
            break
    parent.insert(position, child)


def _get_or_add(sect_pr: etree._Element, tag: str) -> etree._Element:
    """Ambil anak ``w:<tag>`` atau sisipkan elemen baru pada urutan schema."""

    existing = sect_pr.find(W + tag)
    if existing is not None:
        return existing
    element = etree.Element(W + tag)
    _insert_ordered(sect_pr, element)
    return element


def _set_numbering(sect_pr: etree._Element, rule: SectionRule, *, start: int | None) -> None:
    """Terapkan ``w:pgNumType``; ``start`` hanya ditulis pada section pembuka rentang."""

    if rule.number_format is None:
        for element in sect_pr.findall(W + "pgNumType"):
            sect_pr.remove(element)
        return
    pg_num = _get_or_add(sect_pr, "pgNumType")
    pg_num.set(W + "fmt", rule.number_format)
    if start is None:
        pg_num.attrib.pop(W + "start", None)
    else:
        pg_num.set(W + "start", str(start))


def _first_in_role_run(roles: Sequence[str]) -> tuple[bool, ...]:
    """Tandai section pertama pada setiap rentang peran yang berurutan.

    Nomor halaman hanya di-restart di section pembuka rentang. Section
    berikutnya dengan peran sama melanjutkan nomor section sebelumnya, sesuai
    perilaku stage lama yang memasang ``start=1`` sekali per kelompok.
    """

    flags: list[bool] = []
    previous: str | None = None
    for role in roles:
        flags.append(role != previous)
        previous = role
    return tuple(flags)


def _set_title_page(sect_pr: etree._Element, enabled: bool) -> None:
    """Tambahkan atau hapus ``w:titlePg`` tanpa atribut nilai eksplisit."""

    existing = sect_pr.find(W + "titlePg")
    if enabled:
        if existing is None:
            _insert_ordered(sect_pr, etree.Element(W + "titlePg"))
        else:
            existing.attrib.pop(W + "val", None)
        return
    if existing is not None:
        sect_pr.remove(existing)


def _footer_references(sect_pr: etree._Element) -> dict[str, str]:
    """Peta jenis footer ke ``r:id`` pada satu ``w:sectPr``."""

    references: dict[str, str] = {}
    for element in sect_pr.findall(W + "footerReference"):
        reference_type = element.get(W + "type") or "default"
        relationship_id = element.get(R + "id")
        if relationship_id:
            references[reference_type] = relationship_id
    return references


def _clear_footer_references(sect_pr: etree._Element) -> None:
    """Hapus seluruh ``w:footerReference`` sebelum ditulis ulang."""

    for element in sect_pr.findall(W + "footerReference"):
        sect_pr.remove(element)


def _footer_matches(
    package: DocumentPackage,
    relationship_id: str,
    *,
    page: bool,
) -> bool:
    """True bila footer target punya status field ``PAGE`` yang diminta."""

    relationship = package.relationship(DOCUMENT_PART, relationship_id)
    if relationship is None or relationship.type != FOOTER_RELATIONSHIP:
        return False
    target = package.resolve_relationship(DOCUMENT_PART, relationship_id)
    if target is None or not package.has_part(target):
        return False
    instructions = fields.read_instructions(package.xml(target))
    has_page = any(instruction.strip().upper() == "PAGE" for instruction in instructions)
    return has_page if page else not has_page


def _next_footer_name(package: DocumentPackage) -> str:
    """Nama ``word/footerN.xml`` pertama yang belum dipakai."""

    number = 1
    while package.has_part(f"word/footer{number}.xml"):
        number += 1
    return f"word/footer{number}.xml"


def _create_footer(package: DocumentPackage, *, page: bool) -> tuple[str, str]:
    """Buat part footer, relationship, dan content type; kembalikan nama dan ``rId``."""

    name = _next_footer_name(package)
    root = etree.Element(W + "ftr", nsmap={"w": W_NS, "r": R_NS})
    paragraph = etree.SubElement(root, W + "p")
    if page:
        fields.write_field(paragraph, fields.PAGE, cached="1")
    package.set_xml(name, root)
    relationship_id = package.add_relationship(
        DOCUMENT_PART,
        FOOTER_RELATIONSHIP,
        posixpath.basename(name),
    )
    package.ensure_content_type(name, FOOTER_CONTENT_TYPE)
    return name, relationship_id


def _apply_footers(
    package: DocumentPackage,
    sect_pr: etree._Element,
    rule: SectionRule,
    cache: dict[bool, tuple[str, str]],
    created: list[str],
) -> tuple[tuple[str, str], ...]:
    """Tulis ulang ``w:footerReference`` sesuai kebutuhan peran."""

    existing = _footer_references(sect_pr)
    selected: list[tuple[str, str]] = []
    for reference_type in rule.footer_types:
        relationship_id = existing.get(reference_type)
        if relationship_id and _footer_matches(
            package,
            relationship_id,
            page=rule.page_footer,
        ):
            selected.append((reference_type, relationship_id))
            continue
        if rule.page_footer not in cache:
            name, new_id = _create_footer(package, page=rule.page_footer)
            cache[rule.page_footer] = (name, new_id)
            created.append(name)
        selected.append((reference_type, cache[rule.page_footer][1]))
    _clear_footer_references(sect_pr)
    for reference_type, relationship_id in selected:
        reference = etree.Element(W + "footerReference")
        reference.set(W + "type", reference_type)
        reference.set(R + "id", relationship_id)
        _insert_ordered(sect_pr, reference)
    return tuple(selected)


def _insert_ppr_child(ppr: etree._Element, child: etree._Element) -> None:
    """Sisipkan anak ``w:pPr`` menurut urutan schema ECMA-376."""

    name = etree.QName(child).localname
    if name not in PPR_ORDER:
        ppr.append(child)
        return
    target = PPR_ORDER.index(name)
    position = len(ppr)
    for index, existing in enumerate(ppr):
        existing_name = etree.QName(existing).localname
        if existing_name in PPR_ORDER and PPR_ORDER.index(existing_name) > target:
            position = index
            break
    ppr.insert(position, child)


def _heading_style(paragraph: etree._Element) -> str | None:
    """Nilai ``w:pStyle`` bila paragraf memakai style heading H1-H3."""

    ppr = paragraph.find(W + "pPr")
    if ppr is None:
        return None
    style = ppr.find(W + "pStyle")
    if style is None:
        return None
    value = style.get(W + "val")
    if value is None:
        return None
    normalized = value.replace(" ", "")
    return normalized if normalized in HEADING_STYLE_IDS else None


def _set_paragraph_unnumbered(paragraph: etree._Element) -> None:
    """Tulis override ``w:numPr``/``w:numId=0`` tanpa mengubah teks paragraf."""

    ppr = paragraph.find(W + "pPr")
    if ppr is None:
        ppr = etree.Element(W + "pPr")
        paragraph.insert(0, ppr)
    num_pr = ppr.find(W + "numPr")
    if num_pr is None:
        num_pr = etree.Element(W + "numPr")
        _insert_ppr_child(ppr, num_pr)
    for child in list(num_pr):
        if isinstance(child.tag, str):
            num_pr.remove(child)
    num_id = etree.SubElement(num_pr, W + "numId")
    num_id.set(W + "val", "0")


def _apply_heading_roles(
    package: DocumentPackage,
    roles: Sequence[str],
) -> None:
    """Matikan numbering H1-H3 pada section berperan ``front`` dan ``back``."""

    body = package.xml(DOCUMENT_PART).find(W + "body")
    if body is None:
        return
    section = 0
    for paragraph in body.iter(W + "p"):
        if (
            section < len(roles)
            and roles[section] in UNNUMBERED_ROLES
            and _heading_style(paragraph) is not None
        ):
            _set_paragraph_unnumbered(paragraph)
        ppr = paragraph.find(W + "pPr")
        if ppr is not None and ppr.find(W + "sectPr") is not None:
            section += 1


def apply_sections(package: DocumentPackage, roles: Sequence[str]) -> SectionsResult:
    """Terapkan peran section berurutan pada seluruh ``w:sectPr``.

    Jumlah ``roles`` wajib sama dengan jumlah section. Peran yang tidak
    dikenal atau jumlah yang tidak cocok menghasilkan :class:`SectionError`.
    Heading H1-H3 pada section ``front`` dan ``back`` memperoleh ``numId=0``
    agar tidak mewarisi numbering bab body. Pemanggil wajib menyimpan paket
    setelah fungsi ini selesai.
    """

    sections = iter_sections(package)
    if len(roles) != len(sections):
        raise SectionError(
            f"jumlah peran {len(roles)} tidak sama dengan jumlah section {len(sections)}"
        )
    cache: dict[bool, tuple[str, str]] = {}
    created: list[str] = []
    states: list[SectionState] = []
    first_flags = _first_in_role_run(roles)
    for section, role, first_in_run in zip(sections, roles, first_flags, strict=True):
        rule = _rule(role)
        footer_ids = _apply_footers(package, section.sect_pr, rule, cache, created)
        number_start = rule.number_start if first_in_run else None
        _set_numbering(section.sect_pr, rule, start=number_start)
        _set_title_page(section.sect_pr, rule.title_page)
        states.append(
            SectionState(
                index=section.index,
                role=role,
                number_format=rule.number_format,
                number_start=number_start,
                title_page=rule.title_page,
                footer_ids=footer_ids,
            )
        )
    _apply_heading_roles(package, roles)
    package.touch(DOCUMENT_PART)
    return SectionsResult(sections=tuple(states), created_parts=tuple(created))


def footer_part(package: DocumentPackage, relationship_id: str) -> str:
    """Path part footer untuk ``rId`` atau :class:`FooterError` bila tidak resolve."""

    relationship = package.relationship(DOCUMENT_PART, relationship_id)
    if relationship is None or relationship.type != FOOTER_RELATIONSHIP:
        raise FooterError(f"relationship footer tidak ditemukan: {relationship_id}")
    target = package.resolve_relationship(DOCUMENT_PART, relationship_id)
    if target is None or not package.has_part(target):
        raise FooterError(f"part footer tidak ditemukan untuk {relationship_id}: {target}")
    return target
