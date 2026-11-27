"""Kontrak package pass DOCX: buka, simpan, sectPr, footer, field, dan footnote.

Kasus di modul ini menjalankan operasi nyata pada ``reference.docx`` milik
format ``undip-msi`` yang dipaketkan di ``docx/data/formats``. Setiap
kasus mengembalikan ``True`` bila invariant terpenuhi atau melempar exception
domain dengan kode yang tercantum pada ``error_codes``.

Hash referensi dibaca dari berkas nyata, sehingga path atau isi
``reference.docx`` yang bergeser menggagalkan kasus
``reference_package_is_pinned`` sebelum kasus package lain berjalan.
"""

import hashlib
import tempfile
from pathlib import Path

from lxml import etree

from autooffice.docx.contracts import Case, Contract, Invariant
from autooffice.docx.package import (
    DOCUMENT_PART,
    FOOTER_RELATIONSHIP,
    DocumentPackage,
    PackageOpenError,
    PackageSaveError,
    add_footnote_with_reference,
    apply_sections,
    fields,
    footnote_ids,
    iter_sections,
    referenced_footnote_ids,
    verify_references,
)
from autooffice.docx.package.docx import W

REFERENCE = (
    Path(__file__).resolve().parents[4]
    / "src/autooffice/docx/data/formats/undip-msi/reference.docx"
)
REFERENCE_SHA256 = "2940daabad23b746e26fdec33538ef852dff2f9b2801ae1e2aec2cebf4bad503"


def _reference() -> DocumentPackage:
    """Buka DOCX reference read-only sebagai bahan kasus kontrak."""

    return DocumentPackage.load(REFERENCE)


def _reference_pinned() -> bool:
    """Hash ``reference.docx`` yang dipaketkan sama dengan hash kontrak."""

    return hashlib.sha256(REFERENCE.read_bytes()).hexdigest() == REFERENCE_SHA256


def _roundtrip_stable() -> bool:
    """Simpan lalu buka ulang: byte setiap part dan arsip deterministik sama."""

    package = _reference()
    saved = package.to_bytes()
    reloaded = DocumentPackage.from_bytes(saved)
    same_parts = all(
        reloaded.part_bytes(name) == package.part_bytes(name) for name in package.part_names
    )
    return same_parts and reloaded.to_bytes() == saved


def _atomic_write() -> bool:
    """Save gagal tidak mengubah berkas lama dan tidak meninggalkan part sementara."""

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        original = root / "original.docx"
        _reference().save(original, caption_labels={}, verify=False)
        before = original.read_bytes()
        blocked = root / "blocked.docx"
        blocked.mkdir()
        try:
            _reference().save(blocked, caption_labels={}, verify=False)
        except PackageSaveError:
            pass
        else:
            return False
        leftovers = tuple(root.glob("*.tmp")) + tuple(root.glob(".*.tmp"))
        return original.read_bytes() == before and blocked.is_dir() and not leftovers


def _read_numbering(sect_pr: etree._Element) -> tuple[str | None, int | None, bool]:
    """Baca format, start, dan status ``w:titlePg`` satu ``w:sectPr``."""

    pg_num = sect_pr.find(W + "pgNumType")
    number_format = pg_num.get(W + "fmt") if pg_num is not None else None
    raw_start = pg_num.get(W + "start") if pg_num is not None else None
    number_start = int(raw_start) if raw_start is not None else None
    return number_format, number_start, sect_pr.find(W + "titlePg") is not None


def _sectpr_per_role() -> bool:
    """Setiap peran menghasilkan format nomor dan ``titlePg`` yang benar."""

    expected = {
        "cover": (None, None, False),
        "front": ("lowerRoman", 1, False),
        "body": ("decimal", 1, True),
        "back": ("decimal", None, False),
    }
    package = _reference()
    for role, values in expected.items():
        apply_sections(package, (role,))
        if _read_numbering(iter_sections(package)[0].sect_pr) != values:
            return False
    return True


def _footer_reference_resolves() -> bool:
    """Setiap footerReference menunjuk relationship footer dan part yang ada."""

    package = _reference()
    apply_sections(package, ("body",))
    for section in iter_sections(package):
        for reference in section.sect_pr.findall(W + "footerReference"):
            relationship_id = reference.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            if not relationship_id:
                return False
            relationship = package.relationship(DOCUMENT_PART, relationship_id)
            target = package.resolve_relationship(DOCUMENT_PART, relationship_id)
            if (
                relationship is None
                or relationship.type != FOOTER_RELATIONSHIP
                or target is None
                or not package.has_part(target)
            ):
                return False
    return True


def _field_runs_preserved() -> bool:
    """Instruksi PAGE, TOC terpecah, dan SEQ terbaca utuh setelah serialisasi."""

    package = _reference()
    body = package.xml(DOCUMENT_PART).find(W + "body")
    if body is None:
        return False
    final = body.find(W + "sectPr")
    paragraph = etree.Element(W + "p")
    if final is None:
        body.append(paragraph)
    else:
        body.insert(body.index(final), paragraph)
    fields.write_field(paragraph, "PAGE", cached="1")
    fields.write_field_chunks(
        paragraph,
        ("TOC ", '\\o "1-3" \\h \\z \\u'),
        cached="Daftar Isi",
    )
    fields.write_field(paragraph, "SEQ Gambar \\* ARABIC", cached="1")
    package.touch(DOCUMENT_PART)
    expected = (
        "PAGE",
        'TOC \\o "1-3" \\h \\z \\u',
        "SEQ Gambar \\* ARABIC",
    )
    return fields.read_instructions(package.xml(DOCUMENT_PART))[-3:] == expected


def _footnote_part_preserved() -> bool:
    """Footnote lama dan baru tetap konsisten setelah save dan buka ulang."""

    package = _reference()
    original = set(footnote_ids(package))
    body = package.xml(DOCUMENT_PART).find(W + "body")
    if body is None:
        return False
    final = body.find(W + "sectPr")
    paragraph = etree.Element(W + "p")
    if final is None:
        body.append(paragraph)
    else:
        body.insert(body.index(final), paragraph)
    note_id = add_footnote_with_reference(package, paragraph, "Catatan kontrak.")
    reloaded = DocumentPackage.from_bytes(package.to_bytes())
    notes = set(footnote_ids(reloaded))
    references = set(referenced_footnote_ids(reloaded))
    return (
        original <= notes
        and note_id in notes
        and note_id in references
        and not verify_references(reloaded)
    )


def _invalid_zip_is_rejected() -> object:
    """Input bukan ZIP harus gagal dengan ``PACKAGE-OPEN``."""

    return DocumentPackage.from_bytes(b"bukan berkas zip")


CONTRACT = Contract(
    lane="1.2-package-layer",
    scope=("src/autooffice/docx/package/**",),
    implemented=True,
    invariants=(
        Invariant("roundtrip_stable", _roundtrip_stable),
        Invariant("atomic_write", _atomic_write),
    ),
    error_codes=(
        "PACKAGE-OPEN",
        "PACKAGE-SECTPR",
        "PACKAGE-FOOTER",
        "PACKAGE-FIELD",
        "PACKAGE-FOOTNOTE",
        "PACKAGE-SAVE",
        "PACKAGE-VERIFY",
        "PACKAGE-ABSOLUTE-PATH",
    ),
    budget_ms=200,
    config=(),
    literals=(),
    cases=(
        Case("reference_package_is_pinned", _reference_pinned, True),
        Case("untouched_package_roundtrip", _roundtrip_stable, True),
        Case("atomic_save_preserves_original_on_failure", _atomic_write, True),
        Case("sectpr_per_role", _sectpr_per_role, True),
        Case("footer_reference_resolves", _footer_reference_resolves, True),
        Case("field_runs_preserved", _field_runs_preserved, True),
        Case("footnote_part_preserved", _footnote_part_preserved, True),
        Case("invalid_zip_is_rejected", _invalid_zip_is_rejected, PackageOpenError, "PACKAGE-OPEN"),
    ),
)
