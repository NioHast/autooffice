"""Baca dan tulis part ``word/footnotes.xml`` beserta referensinya.

Footnote bernomor positif memakai id unik dan dihubungkan ke
``w:footnoteReference`` di ``word/document.xml``. Catatan pemisah
``separator`` (id -1) dan ``continuationSeparator`` (id 0) tidak dihitung
sebagai catatan isi dan tidak boleh dirujuk.

Bila part footnote belum ada, :func:`add_footnote` membuat part, relationship
``footnotes`` dari ``word/document.xml``, dan ``Override`` content type.
Penulisan catatan memakai referensi style ``FootnoteText`` dan
``FootnoteReference``; modul ini tidak menulis font, ukuran, perataan, atau
indentasi langsung.
"""

from dataclasses import dataclass

from lxml import etree

from .docx import (
    DOCUMENT_PART,
    FOOTNOTES_CONTENT_TYPE,
    FOOTNOTES_PART,
    FOOTNOTES_RELATIONSHIP,
    R_NS,
    W_NS,
    DocumentPackage,
    W,
)
from .errors import FootnoteError

SEPARATOR_ID = -1
CONTINUATION_SEPARATOR_ID = 0
FOOTNOTE_TEXT_STYLE = "FootnoteText"
FOOTNOTE_REFERENCE_STYLE = "FootnoteReference"


@dataclass(frozen=True)
class Footnote:
    """Satu ``w:footnote`` pada part footnote."""

    id: int
    note_type: str | None
    text: str


def _note_id(element: etree._Element) -> int:
    """Id integer sebuah ``w:footnote``; error bila atribut hilang/rusak."""

    raw = element.get(W + "id")
    if raw is None:
        raise FootnoteError("w:footnote tanpa atribut w:id")
    try:
        return int(raw)
    except ValueError as error:
        raise FootnoteError(f"w:id footnote bukan integer: {raw!r}") from error


def read_footnotes(package: DocumentPackage) -> tuple[Footnote, ...]:
    """Seluruh footnote pada paket; tuple kosong bila part belum ada."""

    if not package.has_part(FOOTNOTES_PART):
        return ()
    root = package.xml(FOOTNOTES_PART)
    notes: list[Footnote] = []
    for element in root.findall(W + "footnote"):
        notes.append(
            Footnote(
                id=_note_id(element),
                note_type=element.get(W + "type"),
                text="".join(element.itertext()).strip(),
            )
        )
    return tuple(notes)


def footnote_ids(package: DocumentPackage) -> tuple[int, ...]:
    """Id footnote pada part, termasuk separator negatif, dalam urutan dokumen."""

    return tuple(note.id for note in read_footnotes(package))


def referenced_footnote_ids(package: DocumentPackage) -> tuple[int, ...]:
    """Id yang dirujuk ``w:footnoteReference`` di ``word/document.xml``."""

    root = package.xml(DOCUMENT_PART)
    referenced: list[int] = []
    for element in root.iter(W + "footnoteReference"):
        raw = element.get(W + "id")
        if raw is None:
            raise FootnoteError("w:footnoteReference tanpa atribut w:id")
        try:
            referenced.append(int(raw))
        except ValueError as error:
            raise FootnoteError(f"w:id referensi footnote bukan integer: {raw!r}") from error
    return tuple(referenced)


def verify_references(package: DocumentPackage) -> tuple[str, ...]:
    """Daftar referensi menggantung dan footnote isi yang tidak dirujuk."""

    notes = set(footnote_ids(package))
    references = referenced_footnote_ids(package)
    problems: list[str] = []
    for note_id in references:
        if note_id not in notes:
            problems.append(f"referensi footnote {note_id} tidak punya w:footnote")
    referenced = set(references)
    for note in read_footnotes(package):
        if note.id >= 1 and note.id not in referenced:
            problems.append(f"w:footnote {note.id} tidak dirujuk di word/document.xml")
    return tuple(problems)


def _add_separator(root: etree._Element, note_id: int, note_type: str) -> None:
    """Tambahkan footnote pemisah standar tanpa format langsung."""

    note = etree.SubElement(root, W + "footnote")
    note.set(W + "id", str(note_id))
    note.set(W + "type", note_type)
    paragraph = etree.SubElement(note, W + "p")
    run = etree.SubElement(paragraph, W + "r")
    tag = "separator" if note_type == "separator" else "continuationSeparator"
    etree.SubElement(run, W + tag)


def _ensure_footnotes_part(package: DocumentPackage) -> None:
    """Buat part footnote, relationship, dan content type bila belum ada."""

    if not package.has_part(FOOTNOTES_PART):
        root = etree.Element(W + "footnotes", nsmap={"w": W_NS, "r": R_NS})
        _add_separator(root, SEPARATOR_ID, "separator")
        _add_separator(root, CONTINUATION_SEPARATOR_ID, "continuationSeparator")
        package.set_xml(FOOTNOTES_PART, root)
    package.ensure_content_type(FOOTNOTES_PART, FOOTNOTES_CONTENT_TYPE)
    relationships = package.relationships(DOCUMENT_PART)
    if any(
        relationship.type == FOOTNOTES_RELATIONSHIP
        and package.resolve_relationship(DOCUMENT_PART, relationship.id) == FOOTNOTES_PART
        for relationship in relationships
    ):
        return
    package.add_relationship(DOCUMENT_PART, FOOTNOTES_RELATIONSHIP, "footnotes.xml")


def add_footnote(
    package: DocumentPackage,
    text: str,
    *,
    style: str = FOOTNOTE_TEXT_STYLE,
) -> int:
    """Tambahkan footnote isi baru dan kembalikan id yang dipakai.

    Id baru adalah id positif terbesar ditambah satu. Part footnote dibuat
    lengkap dengan separator bila paket belum memilikinya.
    """

    _ensure_footnotes_part(package)
    root = package.xml(FOOTNOTES_PART)
    existing = [note.id for note in read_footnotes(package) if note.id > 0]
    note_id = max(existing, default=0) + 1
    note = etree.SubElement(root, W + "footnote")
    note.set(W + "id", str(note_id))
    paragraph = etree.SubElement(note, W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    paragraph_style = etree.SubElement(properties, W + "pStyle")
    paragraph_style.set(W + "val", style)
    marker_run = etree.SubElement(paragraph, W + "r")
    marker_properties = etree.SubElement(marker_run, W + "rPr")
    marker_style = etree.SubElement(marker_properties, W + "rStyle")
    marker_style.set(W + "val", FOOTNOTE_REFERENCE_STYLE)
    etree.SubElement(marker_run, W + "footnoteRef")
    text_run = etree.SubElement(paragraph, W + "r")
    text_element = etree.SubElement(text_run, W + "t")
    text_element.text = text
    package.touch(FOOTNOTES_PART)
    return note_id


def add_footnote_reference(
    package: DocumentPackage,
    paragraph: etree._Element,
    note_id: int,
) -> None:
    """Tambahkan ``w:footnoteReference`` ke paragraf setelah id divalidasi."""

    if note_id not in set(footnote_ids(package)):
        raise FootnoteError(f"footnote {note_id} tidak ditemukan")
    run = etree.SubElement(paragraph, W + "r")
    reference = etree.SubElement(run, W + "footnoteReference")
    reference.set(W + "id", str(note_id))
    package.touch(DOCUMENT_PART)


def add_footnote_with_reference(
    package: DocumentPackage,
    paragraph: etree._Element,
    text: str,
) -> int:
    """Buat footnote isi lalu tambahkan referensinya pada paragraf."""

    note_id = add_footnote(package, text)
    add_footnote_reference(package, paragraph, note_id)
    return note_id
