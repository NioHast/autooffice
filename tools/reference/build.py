#!/usr/bin/env python3
"""Bangun ``reference.docx`` dari ``base.docx`` Pandoc secara deterministik.

Kontrak:

- Masukan adalah ``base.docx`` hasil
  ``pandoc --print-default-data-file reference.docx``.
- Keluaran memakai ukuran halaman, margin, style inti, numbering heading, tiga
  footer, dan ``sectPr`` yang nilainya didefinisikan di :class:`ReferenceSpec`.
- Setiap nilai tampilan merujuk halaman ``docs/format/panduan.md``. Nomor
  halaman mengikuti konvensi ``hal. N`` di berkas itu.
- ZIP keluaran memakai timestamp tetap dan urutan part tetap sehingga dua
  build dari masukan yang sama menghasilkan byte identik.
- Jangan mengedit ``reference.docx`` secara langsung; ubah nilai di berkas ini
  lalu jalankan build ulang.
"""

import argparse
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"

FOOTER_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"
FOOTER_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"

NUMBERING_PART = "word/numbering.xml"
STYLES_PART = "word/styles.xml"
DOCUMENT_PART = "word/document.xml"
DOCUMENT_RELS_PART = "word/_rels/document.xml.rels"
CONTENT_TYPES_PART = "[Content_Types].xml"

HERE = Path(__file__).resolve().parent
DEFAULT_BASE = HERE / "base.docx"
DEFAULT_OUTPUT = HERE / "reference.docx"

STATIC_ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
ZIP_COMPRESSION_LEVEL = 9

# Id numbering heading harus di bawah batas Pandoc. Pandoc membuang entri
# reference dengan abstractNumId >= 990 atau numId >= 1000.
HEADING_ABSTRACT_ID = 1
HEADING_NUM_ID = 1
HEADING_ABSTRACT_NSID = "0A0015A0"
HEADING_ABSTRACT_TMPL = "0A0015A0"
ARABIC_ABSTRACT_ID = 2
ARABIC_NUM_ID = 2
ARABIC_ABSTRACT_NSID = "0A0015A1"
ARABIC_ABSTRACT_TMPL = "0A0015A1"


@dataclass(frozen=True)
class HeadingNumbering:
    """Satu definisi numbering heading yang dipaketkan di reference."""

    abstract_id: int
    num_id: int
    nsid: str
    tmpl: str
    body: str


HEADING_NUMBERINGS: tuple[HeadingNumbering, ...] = (
    HeadingNumbering(
        HEADING_ABSTRACT_ID,
        HEADING_NUM_ID,
        HEADING_ABSTRACT_NSID,
        HEADING_ABSTRACT_TMPL,
        "BAB_ROMAN",
    ),
    HeadingNumbering(
        ARABIC_ABSTRACT_ID,
        ARABIC_NUM_ID,
        ARABIC_ABSTRACT_NSID,
        ARABIC_ABSTRACT_TMPL,
        "ARABIC_DOTTED",
    ),
)

# Urutan child ``w:sectPr`` menurut ECMA-376. Urutan ini dijaga agar Word
# tidak menolak part saat dibuka.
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

# Urutan child ``w:pPr`` menurut ECMA-376. Properti baru disisipkan sesuai
# urutan ini, bukan sekadar append.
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

# Urutan child ``w:lvl`` menurut ECMA-376.
LVL_ORDER = (
    "start",
    "numFmt",
    "lvlRestart",
    "pStyle",
    "isLgl",
    "suff",
    "lvlText",
    "lvlPicBulletId",
    "legacy",
    "lvlJc",
    "pPr",
    "rPr",
)

# Urutan child ``w:style`` menurut ECMA-376.
STYLE_ORDER = (
    "name",
    "aliases",
    "basedOn",
    "next",
    "link",
    "autoRedefine",
    "hidden",
    "uiPriority",
    "semiHidden",
    "unhideWhenUsed",
    "qFormat",
    "locked",
    "personal",
    "personalCompose",
    "personalReply",
    "rsid",
    "pPr",
    "rPr",
    "tblPr",
    "trPr",
    "tcPr",
    "tblStylePr",
)


class ReferenceInputError(FileNotFoundError):
    """Input reference tidak ditemukan atau tidak dapat dibaca."""

    code = "REF-INPUT"


class ReferenceBuildError(RuntimeError):
    """Part reference tidak dapat dibangun sesuai spesifikasi."""

    code = "REF-BUILD"


@dataclass(frozen=True)
class ReferenceSpec:
    """Nilai tampilan reference yang dirujuk ke halaman panduan teks."""

    # Lebar A4 210 mm = 11906 twip; panduan.md hal. 5 (KRT-01).
    page_width_twips: int = 11906
    # Tinggi A4 297 mm = 16838 twip; panduan.md hal. 5 (KRT-01).
    page_height_twips: int = 16838
    # Batas kiri 4 cm = 2268 twip; panduan.md hal. 5 (KRT-02).
    margin_left_twips: int = 2268
    # Batas kanan 3 cm = 1701 twip; panduan.md hal. 5 (KRT-03).
    margin_right_twips: int = 1701
    # Batas atas 4 cm = 2268 twip; panduan.md hal. 5 (KRT-04).
    margin_top_twips: int = 2268
    # Batas bawah 3 cm = 1701 twip; panduan.md hal. 5 (KRT-05).
    margin_bottom_twips: int = 1701
    # Jarak header 1,27 cm = 720 twip; panduan.md hal. 5 tidak menetapkan
    # angka ini, nilai mengikuti kontrak format.
    header_distance_twips: int = 720
    # Jarak footer 1,27 cm = 720 twip; panduan.md hal. 5 tidak menetapkan
    # angka ini, nilai mengikuti kontrak format.
    footer_distance_twips: int = 720
    # Gutter 0; panduan.md hal. 5 tidak mengatur gutter.
    gutter_twips: int = 0
    # Huruf badan Times New Roman; panduan.md hal. 5, 6 (FNT-01).
    body_font: str = "Times New Roman"
    # Ukuran badan 12 pt = 24 setengah poin; panduan.md hal. 5, 6 (FNT-02).
    body_size_half_points: int = 24
    # Spasi 1,5 baris = 360 twip; panduan.md hal. 6 (FNT-03).
    body_line_twips: int = 360
    # Indentasi baris pertama 8 karakter normal = 1,25 cm = 709 twip;
    # panduan.md hal. 6 (FNT-05).
    body_first_line_indent_twips: int = 709
    # Judul bab 12 pt = 24 setengah poin; panduan.md hal. 6 (FNT-02).
    heading1_size_half_points: int = 24
    # Subjudul dan anak subjudul 12 pt = 24 setengah poin; panduan.md hal. 6
    # (FNT-02) tidak membedakan ukuran heading.
    heading2_size_half_points: int = 24
    # Anak subjudul 12 pt = 24 setengah poin; panduan.md hal. 6 (FNT-02).
    heading3_size_half_points: int = 24
    # Jarak sebelum subjudul 240 twip = 1 baris; panduan.md hal. 6 tidak
    # menetapkan angka ini, nilai mengikuti kontrak format.
    heading_space_before_twips: int = 240
    # Caption 12 pt = 24 setengah poin; panduan.md hal. 8 (GMB-03) dan
    # hal. 9 (TBL-04).
    caption_size_half_points: int = 24
    # Caption satu spasi = 240 twip; panduan.md hal. 9 (TBL-07, GMB-06).
    caption_line_twips: int = 240
    # Nomor halaman footer 12 pt = 24 setengah poin; panduan.md hal. 6
    # (FNT-02).
    footer_size_half_points: int = 24
    # Halaman pertama section memakai footer berbeda agar awal bab rata
    # tengah; panduan.md hal. 6 (HLM-03, HLM-06).
    title_page: bool = True
    # Font kode Courier New 10 pt; panduan.md tidak menetapkan font kode,
    # nilai mengikuti kontrak format dan panduan.md hal. 5 (FNT-01).
    code_font: str = "Courier New"
    # Ukuran kode 10 pt = 20 setengah poin; panduan.md tidak menetapkan
    # ukuran kode, nilai mengikuti kontrak format.
    code_size_half_points: int = 20
    # Abstrak 10 pt = 20 setengah poin; panduan.md hal. 14 (FRT-29) tidak
    # menetapkan ukuran, nilai mengikuti kontrak format.
    abstract_size_half_points: int = 20
    # Abstrak satu spasi = 240 twip; panduan.md hal. 6 (FNT-04).
    abstract_line_twips: int = 240
    # Tab kanan daftar isi = lebar teks A4 dikurangi margin kiri dan kanan:
    # 11906 - 2268 - 1701 = 7937 twip; panduan.md hal. 5 dan hal. 27
    # (DFT-07).
    toc_right_tab_twips: int = 7937
    # Indentasi tingkat daftar isi 240 twip per tingkat; panduan.md hal. 14
    # tidak menetapkan angka ini, nilai mengikuti kontrak format.
    toc_indent_twips: int = 240
    # Tab kanan nomor persamaan = lebar teks A4 dikurangi margin kiri dan
    # kanan: 11906 - 2268 - 1701 = 7937 twip; panduan.md hal. 8 (PSN-06).
    equation_right_tab_twips: int = 7937
    # Persamaan menjorok dua tabulasi = 2 x 720 twip = 1440 twip;
    # panduan.md hal. 8 (PSN-05).
    equation_indent_twips: int = 1440
    # Tabel selebar bidang teks 100%; panduan.md hal. 9 (TBL-01) menetapkan
    # tabel rata tengah terhadap batas kiri dan kanan halaman.
    table_width_pct: int = 5000
    # Border tabel 1 pt hitam; panduan.md hal. 9 tidak mengatur border tabel,
    # nilai ini permintaan pengguna.
    table_border_size_eighth_points: int = 8
    table_border_color: str = "000000"
    # Margin sel tabel; panduan.md hal. 9 tidak mengatur margin sel, nilai
    # mengikuti kontrak format.
    table_cell_margin_top_twips: int = 80
    table_cell_margin_left_twips: int = 120
    table_cell_margin_bottom_twips: int = 80
    table_cell_margin_right_twips: int = 120
    # Spasi isi sel tabel; panduan.md hal. 9 tidak mengatur spasi dalam tabel,
    # nilai mengikuti Compact dan BodyText yang berlaku.
    table_cell_space_before_twips: int = 36
    table_cell_space_after_twips: int = 36
    table_cell_line_twips: int = 360
    # Indentasi butir daftar 720 twip; panduan.md tidak menetapkan angka ini,
    # nilai mengikuti kontrak format.
    list_indent_twips: int = 720
    # Indentasi daftar pustaka 709 twip dengan hanging 709 twip;
    # panduan.md hal. 12 tidak menetapkan indentasi, nilai mengikuti
    # kontrak format.
    bibliography_indent_twips: int = 709
    # Jarak antar-entri daftar pustaka 120 twip; panduan.md hal. 12 tidak
    # menetapkan angka ini, nilai mengikuti kontrak format.
    bibliography_after_twips: int = 120


SPEC = ReferenceSpec()


@dataclass(frozen=True)
class CoverStyle:
    """Nilai satu style sampul yang dirujuk div ``custom-style`` di naskah."""

    style_id: str
    # Style induk pada ``word/styles.xml``; baris lanjutan memakai
    # ``CoverLine`` agar ukuran dan perataan sampul tetap seragam.
    based_on: str = "Normal"
    # Jarak sebelum paragraf twip; ``None`` berarti properti tidak ditulis.
    space_before_twips: int | None = None
    # Jarak antarbaris twip; ``None`` berarti properti tidak ditulis.
    line_twips: int | None = None
    # Ukuran huruf setengah poin; ``None`` berarti mewarisi ``based_on``.
    size_half_points: int | None = None
    # Tebal huruf untuk judul dan institusi.
    bold: bool = False


# Delapan style sampul dipakai div ``custom-style`` di ``examples/*/document.md``.
# Nilai diambil dari reference lama
# ``src/autooffice/docx/data/formats/undip-msi/reference.docx`` agar tampilan
# sampul tetap parity. Panduan.md hal. 5 (KRT-06..KRT-08), hal. 10 (FRT-09), dan
# hal. 13 (FRT-10) mengatur isi sampul; hal. 19-20 (FRT-11..FRT-13) memberi
# contoh judul kapital dan institusi pada baris terpisah. Panduan tidak
# menetapkan ukuran huruf maupun jarak vertikal sampul (hal. 5, 10, 13), jadi
# angka mengikuti kontrak format dan reference lama.
COVER_STYLES: tuple[CoverStyle, ...] = (
    # Judul sampul kapital, tebal, 14 pt, dan berjarak atas satu baris lebih;
    # panduan.md hal. 19-20 (FRT-13).
    CoverStyle(
        "CoverTitle",
        space_before_twips=567,
        line_twips=300,
        size_half_points=28,
        bold=True,
    ),
    # Subjudul sampul mengikuti judul dengan jarak atas lebih kecil.
    CoverStyle(
        "CoverSubtitle",
        space_before_twips=170,
        line_twips=300,
        size_half_points=28,
        bold=True,
    ),
    # Baris nama penulis melanjutkan ukuran 12 pt dari ``CoverLine``.
    CoverStyle(
        "CoverName",
        based_on="CoverLine",
        space_before_twips=170,
        line_twips=300,
    ),
    # Institusi tujuan ditulis kapital tebal 14 pt pada baris terpisah;
    # panduan.md hal. 10 dan 13 (FRT-09, FRT-10).
    CoverStyle(
        "CoverInstitution",
        line_twips=300,
        size_half_points=28,
        bold=True,
    ),
    # Mata kuliah atau maksud proposal di bawah baris identitas.
    CoverStyle(
        "CoverCourse",
        based_on="CoverLine",
        space_before_twips=454,
        line_twips=300,
    ),
    # Dosen pembimbing dengan jarak sedang di atas nama penulis.
    CoverStyle(
        "CoverLecturer",
        based_on="CoverLine",
        space_before_twips=227,
        line_twips=300,
    ),
    # Paragraf gambar lambang; hanya jarak bawah yang dinolkan agar gambar
    # dapat diratakan tengah; panduan.md hal. 10 dan 13 (FRT-09, FRT-10).
    CoverStyle("CoverImage"),
    # Baris teks sampul 12 pt rata tengah; nilai sama dengan reference lama.
    CoverStyle("CoverLine", line_twips=300, size_half_points=24),
)


FOOTER_PARTS = {
    # Footer halaman biasa, nomor di kanan bawah; panduan.md hal. 6 (HLM-05).
    "default": "word/footer-right.xml",
    # Footer halaman pertama section, nomor di tengah bawah; panduan.md
    # hal. 6 (HLM-06).
    "first": "word/footer-center.xml",
    # Footer kosong untuk halaman tanpa nomor; panduan.md hal. 6 (HLM-03).
    # Part ini tetap dirujuk sebagai even agar terdaftar di package;
    # evenAndOddHeaders tidak diaktifkan.
    "even": "word/footer-empty.xml",
}


def _w(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""

    return f"{{{W}}}{local_name}"


def _r(local_name: str) -> str:
    """Kembalikan nama atribut relationship."""

    return f"{{{R}}}{local_name}"


def _xml(local_name: str) -> str:
    """Kembalikan nama atribut XML bawaan."""

    return f"{{{XML_NS}}}{local_name}"


def _serialize(root: etree._Element) -> bytes:
    """Serialisasi XML tanpa timestamp agar byte keluaran stabil."""

    return etree.tostring(root, encoding="UTF-8", xml_declaration=True)


def _read_parts(path: Path) -> dict[str, bytes]:
    """Baca seluruh part DOCX dalam urutan arsip asal."""

    if not path.is_file():
        raise ReferenceInputError(f"REF-INPUT: base reference tidak ditemukan: {path}")
    try:
        with zipfile.ZipFile(path) as archive:
            return {
                info.filename: archive.read(info.filename)
                for info in archive.infolist()
                if not info.is_dir()
            }
    except zipfile.BadZipFile as error:
        raise ReferenceInputError(f"REF-INPUT: base reference bukan DOCX: {path}") from error


def _write_parts(parts: dict[str, bytes], path: Path) -> None:
    """Tulis DOCX dengan timestamp dan urutan part yang tetap."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        path,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=ZIP_COMPRESSION_LEVEL,
    ) as archive:
        for name in sorted(parts):
            info = zipfile.ZipInfo(name, date_time=STATIC_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, parts[name])


def _insert_ordered(
    parent: etree._Element,
    child: etree._Element,
    order: tuple[str, ...],
) -> None:
    """Sisipkan child sesuai urutan schema, bukan sekadar append."""

    rank = order.index(etree.QName(child).localname)
    for index, existing in enumerate(list(parent)):
        local_name = etree.QName(existing).localname
        if local_name in order and order.index(local_name) > rank:
            parent.insert(index, child)
            return
    parent.append(child)


def _sectpr_insert(sect_pr: etree._Element, child: etree._Element) -> None:
    """Sisipkan child ``sectPr`` dengan urutan schema yang dijaga."""

    rank = SECTPR_ORDER.index(etree.QName(child).localname)
    for index, existing in enumerate(list(sect_pr)):
        local_name = etree.QName(existing).localname
        if local_name in SECTPR_ORDER and SECTPR_ORDER.index(local_name) > rank:
            sect_pr.insert(index, child)
            return
    sect_pr.append(child)


def _add_style_name(style: etree._Element, value: str) -> None:
    """Tambahkan ``w:name`` pada elemen style."""

    name = etree.SubElement(style, _w("name"))
    name.set(_w("val"), value)


def _add_style_child(style: etree._Element, local_name: str, value: str) -> None:
    """Tambahkan child style sederhana berisi ``w:val``."""

    child = etree.SubElement(style, _w(local_name))
    child.set(_w("val"), value)


def _new_style(
    style_id: str,
    *,
    style_type: str = "paragraph",
    custom: bool = False,
) -> etree._Element:
    """Buat kerangka ``w:style`` baru."""

    style = etree.Element(_w("style"))
    style.set(_w("type"), style_type)
    if style_type == "paragraph" and style_id == "Normal":
        style.set(_w("default"), "1")
    if custom:
        style.set(_w("customStyle"), "1")
    style.set(_w("styleId"), style_id)
    return style


def _add_bool(element: etree._Element, local_name: str) -> None:
    """Tambahkan properti boolean tanpa atribut nilai."""

    etree.SubElement(element, _w(local_name))


def _add_property(
    parent: etree._Element,
    local_name: str,
    values: dict[str, str],
) -> etree._Element:
    """Tambahkan satu properti paragraf dengan atribut ``w:*``."""

    element = etree.SubElement(parent, _w(local_name))
    for key, value in values.items():
        element.set(_w(key), value)
    return element


def _add_run_properties(
    rpr: etree._Element,
    *,
    font: str | None = None,
    size_half_points: int | None = None,
    bold: bool = False,
    italic: bool = False,
    color: str | None = None,
    underline: str | None = None,
    language: str | None = None,
) -> None:
    """Isi run properties sesuai urutan schema ``w:rPr``."""

    if font is not None:
        fonts = etree.SubElement(rpr, _w("rFonts"))
        fonts.set(_w("ascii"), font)
        fonts.set(_w("hAnsi"), font)
        fonts.set(_w("cs"), font)
    if bold:
        _add_bool(rpr, "b")
        _add_bool(rpr, "bCs")
    if italic:
        _add_bool(rpr, "i")
        _add_bool(rpr, "iCs")
    if color is not None:
        _add_property(rpr, "color", {"val": color})
    if size_half_points is not None:
        _add_property(rpr, "sz", {"val": str(size_half_points)})
        _add_property(rpr, "szCs", {"val": str(size_half_points)})
    if underline is not None:
        _add_property(rpr, "u", {"val": underline})
    if language is not None:
        _add_property(rpr, "lang", {"val": language})


def _add_numbering(
    ppr: etree._Element,
    *,
    level: int | None,
    num_id: int,
) -> None:
    """Tambahkan ``w:numPr`` pada style atau paragraf."""

    num_pr = etree.Element(_w("numPr"))
    if level is not None:
        ilvl = etree.SubElement(num_pr, _w("ilvl"))
        ilvl.set(_w("val"), str(level))
    num = etree.SubElement(num_pr, _w("numId"))
    num.set(_w("val"), str(num_id))
    _insert_ordered(ppr, num_pr, PPR_ORDER)


def _style_normal(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``Normal``: TNR 12 pt, spasi 1,5, rata kiri-kanan."""

    style = _new_style("Normal")
    _add_style_name(style, "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Spasi 1,5 baris dan tanpa jarak tambahan; panduan.md hal. 6 (FNT-03).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Paragraf rata kiri-kanan; panduan.md hal. 6 (FNT-06).
    _add_property(ppr, "jc", {"val": "both"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
    )
    return style


def _style_body_text(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``BodyText``: badan berindentasi awal paragraf."""

    style = _new_style("BodyText")
    _add_style_name(style, "Body Text")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "link", "BodyTextChar")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Spasi 1,5 baris dan tanpa jarak tambahan; panduan.md hal. 6 (FNT-03).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Awal paragraf menjorok 8 karakter normal; panduan.md hal. 6 (FNT-05).
    _add_property(ppr, "ind", {"firstLine": str(spec.body_first_line_indent_twips)})
    # Paragraf rata kiri-kanan; panduan.md hal. 6 (FNT-06).
    _add_property(ppr, "jc", {"val": "both"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
    )
    return style


def _style_heading(spec: ReferenceSpec, level: int) -> etree._Element:
    """Buat style ``Heading1`` sampai ``Heading3`` dengan numbering native."""

    sizes = {
        1: spec.heading1_size_half_points,
        2: spec.heading2_size_half_points,
        3: spec.heading3_size_half_points,
    }
    style = _new_style(f"Heading{level}")
    _add_style_name(style, f"heading {level}")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "next", "BodyText")
    _add_style_child(style, "link", f"Heading{level}Char")
    _add_style_child(style, "uiPriority", "9")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    _add_bool(ppr, "keepNext")
    _add_bool(ppr, "keepLines")
    # Numbering BAB I, 1.1., dan 1.1.1.; panduan.md hal. 6 (HDG-01, HDG-03).
    _add_numbering(ppr, level=level - 1, num_id=HEADING_NUM_ID)
    before = "0" if level == 1 else str(spec.heading_space_before_twips)
    # Spasi 1,5 baris; panduan.md hal. 6 (FNT-03, HDG-06).
    _add_property(
        ppr,
        "spacing",
        {
            "before": before,
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    if level == 1:
        # Judul bab tidak memakai indentasi baris pertama; panduan.md hal. 6
        # (HDG-04).
        _add_property(ppr, "ind", {"firstLine": "0"})
        # Judul bab simetris terhadap batas kiri dan kanan; panduan.md hal. 6
        # (HDG-04).
        _add_property(ppr, "jc", {"val": "center"})
    else:
        # Subjudul rata kiri; panduan.md hal. 6 tidak menetapkan perataan
        # subjudul, nilai mengikuti kontrak format.
        _add_property(ppr, "jc", {"val": "left"})
    _add_property(ppr, "outlineLvl", {"val": str(level - 1)})

    rpr = etree.SubElement(style, _w("rPr"))
    # Judul bab tebal dan hitam; panduan.md hal. 6 (HDG-06).
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=sizes[level],
        bold=True,
        color="000000",
    )
    return style


def _style_caption(
    spec: ReferenceSpec,
    *,
    style_id: str,
    name: str,
    alignment: str,
    keep_next: bool,
) -> etree._Element:
    """Buat style caption tabel atau gambar berukuran 12 pt."""

    style = _new_style(style_id, custom=True)
    _add_style_name(style, name)
    _add_style_child(style, "basedOn", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    if keep_next:
        _add_bool(ppr, "keepNext")
    # Caption satu spasi; panduan.md hal. 9 (TBL-07, GMB-06).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.caption_line_twips),
            "lineRule": "auto",
        },
    )
    # Caption tidak memakai indentasi; panduan.md hal. 9 (TBL-03).
    _add_property(
        ppr,
        "ind",
        {"left": "0", "right": "0", "firstLine": "0"},
    )
    # Judul tabel rapat kiri; panduan.md hal. 9 (TBL-03). Judul gambar
    # mengikuti perataan gambar; panduan.md hal. 8 (GMB-01).
    _add_property(ppr, "jc", {"val": alignment})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.caption_size_half_points,
    )
    return style


def _style_equation(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``Equation``: persamaan menjorok dua tab dengan tab kanan nomor."""

    style = _new_style("Equation", custom=True)
    _add_style_name(style, "Equation")
    _add_style_child(style, "basedOn", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    tabs = etree.SubElement(ppr, _w("tabs"))
    # Nomor persamaan rata pada tepi kanan teks; panduan.md hal. 8 (PSN-06).
    right = etree.SubElement(tabs, _w("tab"))
    right.set(_w("val"), "right")
    right.set(_w("pos"), str(spec.equation_right_tab_twips))
    # Spasi 1,5 baris; panduan.md hal. 6 (FNT-03).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Persamaan menjorok dua tabulasi dari margin kiri; panduan.md hal. 8
    # (PSN-05).
    _add_property(
        ppr,
        "ind",
        {
            "left": str(spec.equation_indent_twips),
            "right": "0",
            "firstLine": "0",
        },
    )
    # Persamaan rata kiri agar tab kanan menempatkan nomor; panduan.md hal. 8
    # (PSN-06).
    _add_property(ppr, "jc", {"val": "left"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
        color="000000",
    )
    return style


def _style_source_code(spec: ReferenceSpec) -> etree._Element:
    """Buat style blok kode monokrom."""

    style = _new_style("SourceCode")
    _add_style_name(style, "Source Code")
    _add_style_child(style, "basedOn", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Blok kode satu spasi; panduan.md tidak menetapkan spasi kode, nilai
    # mengikuti kontrak format.
    _add_property(
        ppr,
        "spacing",
        {"before": "0", "after": "0", "line": "240", "lineRule": "auto"},
    )
    # Blok kode tidak memakai indentasi; panduan.md tidak menetapkan
    # indentasi kode, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "ind",
        {"left": "0", "right": "0", "firstLine": "0"},
    )
    # Blok kode rata kiri; panduan.md tidak menetapkan perataan kode, nilai
    # mengikuti kontrak format.
    _add_property(ppr, "jc", {"val": "left"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.code_font,
        size_half_points=spec.code_size_half_points,
        color="000000",
    )
    return style


def _style_verbatim_char(spec: ReferenceSpec) -> etree._Element:
    """Buat style karakter kode sebaris monokrom."""

    style = _new_style("VerbatimChar", style_type="character", custom=True)
    _add_style_name(style, "Verbatim Char")
    _add_style_child(style, "basedOn", "BodyTextChar")

    rpr = etree.SubElement(style, _w("rPr"))
    # Kode sebaris memakai font dan ukuran yang sama dengan blok kode;
    # panduan.md tidak menetapkan font kode, nilai mengikuti kontrak format
    # dan panduan.md hal. 5 (FNT-01).
    _add_run_properties(
        rpr,
        font=spec.code_font,
        size_half_points=spec.code_size_half_points,
        color="000000",
    )
    return style


def _style_toc_entry(spec: ReferenceSpec, level: int) -> etree._Element:
    """Buat style ``TOC1`` sampai ``TOC3`` dengan tab pemandu titik."""

    style = _new_style(f"TOC{level}")
    _add_style_name(style, f"toc {level}")
    _add_style_child(style, "basedOn", "Normal" if level == 1 else f"TOC{level - 1}")
    _add_style_child(style, "next", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    tabs = etree.SubElement(ppr, _w("tabs"))
    if level > 1:
        # Tab kiri untuk indentasi bertingkat; panduan.md hal. 14 tidak
        # menetapkan angka ini, nilai mengikuti kontrak format.
        left = etree.SubElement(tabs, _w("tab"))
        left.set(_w("val"), "left")
        left.set(_w("pos"), str((level - 1) * spec.toc_indent_twips))
    # Titik pemandu menuju nomor halaman; panduan.md hal. 27 (DFT-07).
    right = etree.SubElement(tabs, _w("tab"))
    right.set(_w("val"), "right")
    right.set(_w("leader"), "dot")
    right.set(_w("pos"), str(spec.toc_right_tab_twips))
    # Entri daftar isi satu spasi; panduan.md hal. 14 tidak menetapkan
    # angka ini, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "spacing",
        {"before": "0", "after": "0", "line": "240", "lineRule": "auto"},
    )
    _add_property(
        ppr,
        "ind",
        {
            "left": str((level - 1) * spec.toc_indent_twips),
            "right": "0",
            "firstLine": "0",
        },
    )
    # Entri daftar isi rata kiri; panduan.md hal. 14 tidak menetapkan
    # perataan entri, nilai mengikuti kontrak format.
    _add_property(ppr, "jc", {"val": "left"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
        color="000000",
    )
    return style


def _style_toc_heading(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TOCHeading`` tanpa numbering bab."""

    style = _new_style("TOCHeading")
    _add_style_name(style, "TOC Heading")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "next", "Normal")
    _add_style_child(style, "uiPriority", "39")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Judul daftar isi tidak boleh mendapat label BAB; panduan.md hal. 6
    # (HDG-01) dan ADR 0015.
    _add_numbering(ppr, level=None, num_id=0)
    # Spasi 1,5 baris; panduan.md hal. 6 (FNT-03).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    _add_property(ppr, "ind", {"firstLine": "0"})
    # Judul daftar isi rata tengah; panduan.md hal. 27 tidak menetapkan
    # perataan judul daftar, nilai mengikuti kontrak format.
    _add_property(ppr, "jc", {"val": "center"})
    _add_property(ppr, "outlineLvl", {"val": "9"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
        bold=True,
        color="000000",
    )
    return style


def _style_list_heading(spec: ReferenceSpec) -> etree._Element:
    """Buat style judul daftar tabel dan gambar tanpa numbering bab."""

    style = _new_style("ListHeading")
    _add_style_name(style, "List Heading")
    _add_style_child(style, "basedOn", "TOCHeading")
    _add_style_child(style, "next", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Judul daftar tabel/gambar tidak boleh mendapat label BAB; panduan.md
    # hal. 27-31 (DFT-06).
    _add_numbering(ppr, level=None, num_id=0)
    # Judul daftar 1,5 spasi tanpa jarak tambahan; panduan.md hal. 6
    # (FNT-03) dan hal. 27-31 (DFT-06).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    _add_property(ppr, "ind", {"firstLine": "0"})
    # Judul daftar rata tengah; panduan.md hal. 27-31 (DFT-06).
    _add_property(ppr, "jc", {"val": "center"})
    _add_property(ppr, "outlineLvl", {"val": "9"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
        bold=True,
        color="000000",
    )
    return style


def _style_table_of_figures(spec: ReferenceSpec) -> etree._Element:
    """Buat style entri daftar tabel dan gambar."""

    style = _new_style("TableofFigures")
    _add_style_name(style, "table of figures")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "next", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    tabs = etree.SubElement(ppr, _w("tabs"))
    # Titik pemandu menuju nomor halaman; panduan.md hal. 28-29 (DFT-07).
    right = etree.SubElement(tabs, _w("tab"))
    right.set(_w("val"), "right")
    right.set(_w("leader"), "dot")
    right.set(_w("pos"), str(spec.toc_right_tab_twips))
    # Entri daftar tabel/gambar 1,5 spasi; panduan.md hal. 14 tidak
    # menetapkan angka ini, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    _add_property(
        ppr,
        "ind",
        {"left": "0", "right": "0", "firstLine": "0"},
    )
    _add_property(ppr, "jc", {"val": "left"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
        color="000000",
    )
    return style


def _add_table_borders(tbl_pr: etree._Element, spec: ReferenceSpec) -> None:
    """Tambahkan border penuh 1 pt hitam pada ``w:tblPr``."""

    borders = etree.SubElement(tbl_pr, _w("tblBorders"))
    # Border tabel tidak diatur panduan.md; ukuran dan warna hitam merupakan
    # permintaan pengguna, bukan aturan panduan.
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = etree.SubElement(borders, _w(side))
        border.set(_w("val"), "single")
        border.set(_w("sz"), str(spec.table_border_size_eighth_points))
        border.set(_w("space"), "0")
        border.set(_w("color"), spec.table_border_color)


def _add_table_no_borders(tbl_pr: etree._Element) -> None:
    """Tambahkan border kosong pada ``w:tblPr`` untuk ``TableLayout``/``FigureTable``."""

    borders = etree.SubElement(tbl_pr, _w("tblBorders"))
    # Tabel layout dan tabel gambar tidak menggambar border; border 1 pt milik
    # tabel isi tidak boleh membingkainya.
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = etree.SubElement(borders, _w(side))
        border.set(_w("val"), "nil")


def _add_table_cell_margins(tbl_pr: etree._Element, spec: ReferenceSpec) -> None:
    """Tambahkan margin sel pada ``w:tblPr``."""

    cell_margin = etree.SubElement(tbl_pr, _w("tblCellMar"))
    # Margin sel tidak diatur panduan.md; nilai mengikuti kontrak format,
    # topik tabel panduan.md hal. 9.
    margins = (
        ("top", spec.table_cell_margin_top_twips),
        ("left", spec.table_cell_margin_left_twips),
        ("bottom", spec.table_cell_margin_bottom_twips),
        ("right", spec.table_cell_margin_right_twips),
    )
    for side, width in margins:
        margin = etree.SubElement(cell_margin, _w(side))
        margin.set(_w("w"), str(width))
        margin.set(_w("type"), "dxa")


def _add_table_first_row(style: etree._Element) -> None:
    """Tambahkan perataan vertikal sel header pada format kondisional tabel."""

    first_row = etree.SubElement(style, _w("tblStylePr"))
    first_row.set(_w("type"), "firstRow")
    first_tcpr = etree.SubElement(first_row, _w("tcPr"))
    # Perataan vertikal sel adalah properti tabel; perataan horizontal dan
    # tebal huruf ditangani style paragraf per peran karena style paragraf
    # mengalahkan format kondisional tabel.
    _add_property(first_tcpr, "vAlign", {"val": "center"})


def _style_table(spec: ReferenceSpec) -> etree._Element:
    """Buat style tabel dengan border penuh dan header dengan perataan vertikal."""

    style = _new_style("Table", style_type="table")
    _add_style_name(style, "Table")
    _add_style_child(style, "basedOn", "TableNormal")
    _add_style_child(style, "uiPriority", "59")
    _add_bool(style, "qFormat")

    tbl_pr = etree.SubElement(style, _w("tblPr"))
    _add_property(tbl_pr, "tblInd", {"w": "0", "type": "dxa"})
    _add_table_borders(tbl_pr, spec)
    _add_table_cell_margins(tbl_pr, spec)
    _add_table_first_row(style)
    return style


def _style_figure_table(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``FigureTable``: tabel bergambar selebar bidang teks.

    Pandoc membungkus gambar yang tidak berupa satu paragraf gambar ke dalam
    tabel dengan ``w:tblStyle`` ``FigureTable`` agar gambar dapat diratakan.
    Panduan hanya menetapkan tabel rata tengah dan selebar batas kiri-kanan
    halaman; panduan.md hal. 9 (TBL-01). Tabel ini tidak memakai border agar
    bingkai gambar tidak mendapat border 1 pt milik tabel isi.
    """

    style = _new_style("FigureTable", style_type="table")
    _add_style_name(style, "FigureTable")
    _add_style_child(style, "basedOn", "Table")
    _add_style_child(style, "uiPriority", "59")
    _add_bool(style, "qFormat")

    tbl_pr = etree.SubElement(style, _w("tblPr"))
    # Tabel selebar bidang teks 100%; panduan.md hal. 9 (TBL-01).
    _add_property(
        tbl_pr,
        "tblW",
        {"w": str(spec.table_width_pct), "type": "pct"},
    )
    # Tabel rata tengah terhadap batas kiri dan kanan halaman; panduan.md
    # hal. 9 (TBL-01).
    _add_property(tbl_pr, "jc", {"val": "center"})
    _add_property(tbl_pr, "tblInd", {"w": "0", "type": "dxa"})
    _add_table_no_borders(tbl_pr)
    _add_table_cell_margins(tbl_pr, spec)
    return style


def _style_table_cell_role(
    spec: ReferenceSpec,
    style_id: str,
    *,
    alignment: str,
    bold: bool,
) -> etree._Element:
    """Buat style paragraf satu peran sel tabel tanpa indentasi."""

    style = _new_style(style_id, custom=True)
    _add_style_name(style, style_id)
    _add_style_child(style, "basedOn", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    _add_property(
        ppr,
        "spacing",
        {
            "before": str(spec.table_cell_space_before_twips),
            "after": str(spec.table_cell_space_after_twips),
            "line": str(spec.table_cell_line_twips),
            "lineRule": "auto",
        },
    )
    _add_property(ppr, "ind", {"left": "0", "right": "0", "firstLine": "0"})
    _add_property(ppr, "jc", {"val": alignment})

    if bold:
        rpr = etree.SubElement(style, _w("rPr"))
        _add_bool(rpr, "b")
        _add_bool(rpr, "bCs")
    return style


def _style_table_header(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TableHeader``: header tabel rata tengah dan tebal.

    Rata tengah dan tebal adalah permintaan pengguna; panduan.md hal. 9 hanya
    mengatur caption dan posisi tabel, bukan perataan atau tebal isi tabel.
    """

    return _style_table_cell_role(spec, "TableHeader", alignment="center", bold=True)


def _style_table_cell(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TableCell``: isi tabel rata kiri tanpa indentasi."""

    return _style_table_cell_role(spec, "TableCell", alignment="left", bold=False)


def _style_table_cell_right(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TableCellRight``: isi tabel rata kanan tanpa indentasi."""

    return _style_table_cell_role(spec, "TableCellRight", alignment="right", bold=False)


def _style_table_cell_center(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TableCellCenter``: isi tabel rata tengah tanpa indentasi."""

    return _style_table_cell_role(spec, "TableCellCenter", alignment="center", bold=False)


def _style_table_layout(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``TableLayout`` untuk tabel tata letak tanpa border.

    Tabel tata letak ditandai ``<!-- tabel-transparan -->``. Style ini memakai
    margin sel yang sama dengan tabel isi, tetapi seluruh border ``nil`` dan
    tidak memasang format kondisional baris.
    """

    style = _new_style("TableLayout", style_type="table")
    _add_style_name(style, "TableLayout")
    _add_style_child(style, "basedOn", "TableNormal")
    _add_style_child(style, "uiPriority", "59")
    _add_bool(style, "qFormat")

    tbl_pr = etree.SubElement(style, _w("tblPr"))
    _add_property(tbl_pr, "tblInd", {"w": "0", "type": "dxa"})
    _add_table_no_borders(tbl_pr)
    _add_table_cell_margins(tbl_pr, spec)
    return style


def _style_figure() -> etree._Element:
    """Buat style paragraf gambar yang mewarisi ``Normal``."""

    style = _new_style("Figure", custom=True)
    _add_style_name(style, "Figure")
    # Paragraf gambar mengikuti perataan gambar; panduan.md hal. 8 (GMB-01).
    _add_style_child(style, "basedOn", "Normal")
    return style


def _style_list_paragraph(spec: ReferenceSpec) -> etree._Element:
    """Buat style butir daftar dengan indentasi kiri."""

    style = _new_style("ListParagraph")
    _add_style_name(style, "List Paragraph")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "uiPriority", "34")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Indentasi butir daftar; panduan.md tidak menetapkan angka ini, nilai
    # mengikuti kontrak format.
    _add_property(ppr, "ind", {"left": str(spec.list_indent_twips)})
    _add_bool(ppr, "contextualSpacing")
    return style


def _style_hyperlink() -> etree._Element:
    """Buat style karakter tautan hitam tanpa garis bawah."""

    style = _new_style("Hyperlink", style_type="character")
    _add_style_name(style, "Hyperlink")
    _add_style_child(style, "basedOn", "DefaultParagraphFont")

    rpr = etree.SubElement(style, _w("rPr"))
    # Tautan tidak diatur panduan.md; nilai mengikuti kontrak format dan
    # warna teks panduan.md hal. 6 (tidak mengatur warna tautan).
    _add_run_properties(rpr, color="000000", underline="none")
    return style


def _style_bibliography(spec: ReferenceSpec) -> etree._Element:
    """Buat style daftar pustaka dengan indentasi menggantung."""

    style = _new_style("Bibliography")
    _add_style_name(style, "Bibliography")
    _add_style_child(style, "basedOn", "Normal")
    _add_style_child(style, "next", "Bibliography")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Entri daftar pustaka 1,5 spasi; panduan.md hal. 12 tidak menetapkan
    # angka ini, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": str(spec.bibliography_after_twips),
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Indentasi menggantung daftar pustaka; panduan.md hal. 12 tidak
    # menetapkan indentasi, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "ind",
        {
            "left": str(spec.bibliography_indent_twips),
            "hanging": str(spec.bibliography_indent_twips),
        },
    )
    # Daftar pustaka rata kiri-kanan; panduan.md hal. 12 tidak menetapkan
    # perataan, nilai mengikuti kontrak format.
    _add_property(ppr, "jc", {"val": "both"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.body_size_half_points,
    )
    return style


def _style_foreign_term() -> etree._Element:
    """Buat style karakter istilah asing italik."""

    style = _new_style("ForeignTerm", style_type="character", custom=True)
    _add_style_name(style, "Foreign Term")
    _add_style_child(style, "basedOn", "DefaultParagraphFont")

    rpr = etree.SubElement(style, _w("rPr"))
    # Istilah asing dicetak miring; panduan.md tidak menetapkan gaya ini,
    # nilai mengikuti kontrak format.
    _add_run_properties(rpr, italic=True, language="en-US")
    return style


def _style_abstract(spec: ReferenceSpec, style_id: str) -> etree._Element:
    """Buat style abstrak satu spasi berukuran 10 pt."""

    style = _new_style(style_id)
    _add_style_name(style, style_id)
    _add_style_child(style, "basedOn", "Normal")
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    # Abstrak satu spasi; panduan.md hal. 6 (FNT-04).
    _add_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.abstract_line_twips),
            "lineRule": "auto",
        },
    )
    if style_id == "AbstractBody":
        # Awal paragraf abstrak menjorok; panduan.md hal. 6 (FNT-05).
        _add_property(
            ppr,
            "ind",
            {"left": "0", "right": "0", "firstLine": str(spec.body_first_line_indent_twips)},
        )
    else:
        _add_property(ppr, "ind", {"left": "0", "right": "0", "firstLine": "0"})
    # Abstrak rata kiri-kanan; panduan.md hal. 14 (FRT-30) tidak menetapkan
    # perataan, nilai mengikuti kontrak format.
    _add_property(ppr, "jc", {"val": "both"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_run_properties(
        rpr,
        font=spec.body_font,
        size_half_points=spec.abstract_size_half_points,
        color="000000",
    )
    return style


def _style_abstract_body_en() -> etree._Element:
    """Buat style abstrak Inggris yang mewarisi tata letak ``AbstractBody``."""

    style = _new_style("AbstractBodyEn")
    _add_style_name(style, "AbstractBodyEn")
    _add_style_child(style, "basedOn", "AbstractBody")

    rpr = etree.SubElement(style, _w("rPr"))
    # Abstrak Inggris italic; panduan.md hal. 15 (FRT-34) tidak menetapkan
    # gaya, nilai mengikuti kontrak format.
    _add_run_properties(rpr, italic=True, language="en-US")
    return style


def _style_abstract_keyword_text() -> etree._Element:
    """Buat style karakter teks kata kunci italik."""

    style = _new_style("AbstractKeywordText", style_type="character", custom=True)
    _add_style_name(style, "AbstractKeywordText")
    _add_style_child(style, "basedOn", "DefaultParagraphFont")

    rpr = etree.SubElement(style, _w("rPr"))
    # Teks kata kunci abstrak dicetak miring; panduan.md hal. 32-33
    # (FRT-33, FRT-35) tidak menetapkan gaya, nilai mengikuti kontrak format.
    _add_run_properties(rpr, italic=True)
    return style


def _style_cover(spec: ReferenceSpec, cover: CoverStyle) -> etree._Element:
    """Buat satu style sampul dari nilai pada :data:`COVER_STYLES`.

    Sampul tidak ditulis ulang oleh filter; Pandoc hanya memetakan div
    ``custom-style`` menjadi ``w:pStyle``. Karena itu ukuran, ketebalan,
    perataan, dan jarak harus didefinisikan di reference.
    """

    style = _new_style(cover.style_id, custom=True)
    _add_style_name(style, cover.style_id)
    _add_style_child(style, "basedOn", cover.based_on)
    _add_bool(style, "qFormat")

    ppr = etree.SubElement(style, _w("pPr"))
    spacing: dict[str, str] = {}
    if cover.space_before_twips is not None:
        spacing["before"] = str(cover.space_before_twips)
    # Semua baris sampul menolkan jarak bawah; panduan.md hal. 5, 10, dan 13
    # tidak menetapkan jarak antarbaris sampul, nilai mengikuti reference lama.
    spacing["after"] = "0"
    if cover.line_twips is not None:
        spacing["line"] = str(cover.line_twips)
        spacing["lineRule"] = "auto"
    _add_property(ppr, "spacing", spacing)
    # Teks sampul rata tengah; panduan.md hal. 19-20 (FRT-13).
    _add_property(ppr, "jc", {"val": "center"})

    if cover.size_half_points is not None:
        rpr = etree.SubElement(style, _w("rPr"))
        _add_run_properties(
            rpr,
            font=spec.body_font,
            size_half_points=cover.size_half_points,
            bold=cover.bold,
            color="000000",
        )
    return style


def _style_replacements(spec: ReferenceSpec) -> dict[str, etree._Element]:
    """Peta ``styleId`` ke elemen style final yang harus ada di reference."""

    return {
        "Normal": _style_normal(spec),
        "BodyText": _style_body_text(spec),
        "Heading1": _style_heading(spec, 1),
        "Heading2": _style_heading(spec, 2),
        "Heading3": _style_heading(spec, 3),
        # Judul tabel di atas tabel dan rapat kiri; panduan.md hal. 9 (TBL-02,
        # TBL-03).
        "TableCaption": _style_caption(
            spec,
            style_id="TableCaption",
            name="Table Caption",
            alignment="left",
            keep_next=True,
        ),
        # Judul gambar di bawah gambar; panduan.md hal. 8 (GMB-02).
        "ImageCaption": _style_caption(
            spec,
            style_id="ImageCaption",
            name="Image Caption",
            alignment="center",
            keep_next=False,
        ),
        "SourceCode": _style_source_code(spec),
        "VerbatimChar": _style_verbatim_char(spec),
        "TOC1": _style_toc_entry(spec, 1),
        "TOC2": _style_toc_entry(spec, 2),
        "TOC3": _style_toc_entry(spec, 3),
        "TOCHeading": _style_toc_heading(spec),
        "ListHeading": _style_list_heading(spec),
        "TableofFigures": _style_table_of_figures(spec),
        "Table": _style_table(spec),
        "TableHeader": _style_table_header(spec),
        "TableCell": _style_table_cell(spec),
        "TableCellRight": _style_table_cell_right(spec),
        "TableCellCenter": _style_table_cell_center(spec),
        "TableLayout": _style_table_layout(spec),
        "FigureTable": _style_figure_table(spec),
        "Figure": _style_figure(),
        "ListParagraph": _style_list_paragraph(spec),
        "Hyperlink": _style_hyperlink(),
        "Bibliography": _style_bibliography(spec),
        "ForeignTerm": _style_foreign_term(),
        "AbstractBody": _style_abstract(spec, "AbstractBody"),
        "AbstractKeywords": _style_abstract(spec, "AbstractKeywords"),
        "AbstractBodyEn": _style_abstract_body_en(),
        "AbstractKeywordText": _style_abstract_keyword_text(),
        "Equation": _style_equation(spec),
        **{cover.style_id: _style_cover(spec, cover) for cover in COVER_STYLES},
    }


def _patch_styles(parts: dict[str, bytes], spec: ReferenceSpec) -> None:
    """Ganti atau tambahkan style target tanpa mengubah style lain."""

    root = etree.fromstring(parts[STYLES_PART])
    replacements = _style_replacements(spec)
    existing = {
        style.get(_w("styleId")): style
        for style in root.findall(_w("style"))
        if style.get(_w("styleId")) is not None
    }
    for style_id, replacement in replacements.items():
        current = existing.get(style_id)
        if current is not None:
            current.getparent().replace(current, replacement)
        else:
            root.append(replacement)
    parts[STYLES_PART] = _serialize(root)


def _level_text(level: int, body: str) -> tuple[str, str, str]:
    """Kembalikan ``(numFmt, lvlText, suff)`` untuk level heading 1-based."""

    if level == 1:
        if body == "ARABIC_DOTTED":
            # Bab 1. untuk struktur berpenomoran Arab bertitik.
            return ("decimal", "%1.", "space")
        # BAB I memakai angka Romawi kapital; panduan.md hal. 6 (HDG-01).
        return ("upperRoman", "BAB %1", "nothing")
    if level == 2:
        # Subjudul 1.1.; panduan.md hal. 6 (HDG-03, HDG-08).
        return ("decimal", "%1.%2.", "tab")
    # Anak subjudul 1.1.1.; panduan.md hal. 6 (HDG-03, HDG-08).
    return ("decimal", "%1.%2.%3.", "tab")


def _add_level_child(parent: etree._Element, local_name: str, value: str) -> etree._Element:
    """Tambahkan child level sesuai urutan schema ``w:lvl``."""

    child = etree.Element(_w(local_name))
    if value:
        child.set(_w("val"), value)
    _insert_ordered(parent, child, LVL_ORDER)
    return child


def _level_element(level: int, body: str) -> etree._Element:
    """Buat satu level numbering heading."""

    num_fmt, level_text, suffix = _level_text(level, body)
    element = etree.Element(_w("lvl"))
    element.set(_w("ilvl"), str(level - 1))
    _add_level_child(element, "start", "1")
    _add_level_child(element, "numFmt", num_fmt)
    _add_level_child(element, "pStyle", f"Heading{level}")
    if level > 1:
        # Level 2-3 menampilkan %1 sebagai angka desimal, bukan Romawi;
        # panduan.md hal. 6 (HDG-03).
        _add_level_child(element, "isLgl", "")
    _add_level_child(element, "suff", suffix)
    _add_level_child(element, "lvlText", level_text)
    _add_level_child(element, "lvlJc", "left")

    ppr = etree.SubElement(element, _w("pPr"))
    tabs = etree.SubElement(ppr, _w("tabs"))
    tab = etree.SubElement(tabs, _w("tab"))
    tab.set(_w("val"), "num")
    tab.set(_w("pos"), "0" if level == 1 else "720")
    ind = etree.SubElement(ppr, _w("ind"))
    if level == 1:
        # Judul bab tidak menjorok; panduan.md hal. 6 (HDG-04).
        ind.set(_w("left"), "0")
        ind.set(_w("firstLine"), "0")
    else:
        # Subjudul menjorok satu tingkat; panduan.md hal. 6 tidak menetapkan
        # angka ini, nilai mengikuti kontrak format.
        ind.set(_w("left"), "709")
        ind.set(_w("hanging"), "709")
    return element


def _abstract_numbering(definition: HeadingNumbering) -> etree._Element:
    """Buat ``w:abstractNum`` untuk Heading1 sampai Heading3."""

    abstract = etree.Element(_w("abstractNum"))
    abstract.set(_w("abstractNumId"), str(definition.abstract_id))
    nsid = etree.SubElement(abstract, _w("nsid"))
    nsid.set(_w("val"), definition.nsid)
    multi = etree.SubElement(abstract, _w("multiLevelType"))
    multi.set(_w("val"), "multilevel")
    template = etree.SubElement(abstract, _w("tmpl"))
    template.set(_w("val"), definition.tmpl)
    for level in (1, 2, 3):
        abstract.append(_level_element(level, definition.body))
    return abstract


def _patch_numbering(parts: dict[str, bytes]) -> None:
    """Tambahkan definisi numbering heading Roman dan Arab bertitik."""

    root = etree.fromstring(parts[NUMBERING_PART])
    abstract_ids = {element.get(_w("abstractNumId")) for element in root.findall(_w("abstractNum"))}
    num_ids = {element.get(_w("numId")) for element in root.findall(_w("num"))}
    for definition in HEADING_NUMBERINGS:
        if str(definition.abstract_id) in abstract_ids or str(definition.num_id) in num_ids:
            raise ReferenceBuildError("REF-BUILD: id numbering heading bertabrakan dengan base")

    for definition in HEADING_NUMBERINGS:
        abstract = _abstract_numbering(definition)
        first_num = root.find(_w("num"))
        if first_num is not None:
            first_num.addprevious(abstract)
        else:
            root.append(abstract)

        num = etree.Element(_w("num"))
        num.set(_w("numId"), str(definition.num_id))
        abstract_ref = etree.SubElement(num, _w("abstractNumId"))
        abstract_ref.set(_w("val"), str(definition.abstract_id))
        cleanup = root.find(_w("numIdMacAtCleanup"))
        if cleanup is not None:
            cleanup.addprevious(num)
        else:
            root.append(num)
    parts[NUMBERING_PART] = _serialize(root)


def _footer_root(
    spec: ReferenceSpec,
    *,
    alignment: str | None,
) -> etree._Element:
    """Buat part footer berisi field ``PAGE`` atau paragraf kosong."""

    footer = etree.Element(_w("ftr"), nsmap={"w": W})
    paragraph = etree.SubElement(footer, _w("p"))
    if alignment is None:
        # Halaman tanpa nomor tidak menampilkan field; panduan.md hal. 6
        # (HLM-03).
        return footer

    ppr = etree.SubElement(paragraph, _w("pPr"))
    # Footer satu spasi agar tidak menambah tinggi; panduan.md hal. 6
    # tidak menetapkan angka ini, nilai mengikuti kontrak format.
    _add_property(
        ppr,
        "spacing",
        {"before": "0", "after": "0", "line": "240", "lineRule": "auto"},
    )
    # Nomor halaman body di kanan bawah, awal bab di tengah bawah;
    # panduan.md hal. 6 (HLM-05, HLM-06).
    _add_property(ppr, "jc", {"val": alignment})

    def add_run() -> etree._Element:
        run = etree.SubElement(paragraph, _w("r"))
        rpr = etree.SubElement(run, _w("rPr"))
        _add_run_properties(
            rpr,
            font=spec.body_font,
            size_half_points=spec.footer_size_half_points,
        )
        return run

    begin_run = add_run()
    begin = etree.SubElement(begin_run, _w("fldChar"))
    begin.set(_w("fldCharType"), "begin")

    instruction_run = add_run()
    instruction = etree.SubElement(instruction_run, _w("instrText"))
    instruction.set(_xml("space"), "preserve")
    instruction.text = " PAGE "

    separate_run = add_run()
    separate = etree.SubElement(separate_run, _w("fldChar"))
    separate.set(_w("fldCharType"), "separate")

    value_run = add_run()
    value = etree.SubElement(value_run, _w("t"))
    value.text = "1"

    end_run = add_run()
    end = etree.SubElement(end_run, _w("fldChar"))
    end.set(_w("fldCharType"), "end")
    return footer


def _next_relationship_id(used: set[str]) -> str:
    """Pilih ``rIdN`` terkecil yang belum dipakai."""

    number = 1
    while f"rId{number}" in used:
        number += 1
    return f"rId{number}"


def _patch_relationships(parts: dict[str, bytes]) -> dict[str, str]:
    """Tambahkan relationship footer dan kembalikan id per peran."""

    root = etree.fromstring(parts[DOCUMENT_RELS_PART])
    targets = {role: Path(name).name for role, name in FOOTER_PARTS.items()}

    for relationship in list(root):
        if (
            relationship.get("Type") == FOOTER_REL_TYPE
            and relationship.get("Target") in targets.values()
        ):
            root.remove(relationship)

    used = {relationship.get("Id", "") for relationship in root}
    ids: dict[str, str] = {}
    for role in ("default", "first", "even"):
        relationship_id = _next_relationship_id(used)
        used.add(relationship_id)
        ids[role] = relationship_id
        relationship = etree.SubElement(root, f"{{{REL_NS}}}Relationship")
        relationship.set("Id", relationship_id)
        relationship.set("Type", FOOTER_REL_TYPE)
        relationship.set("Target", targets[role])

    parts[DOCUMENT_RELS_PART] = _serialize(root)
    return ids


def _patch_content_types(parts: dict[str, bytes]) -> None:
    """Daftarkan part footer baru sebagai override content type."""

    root = etree.fromstring(parts[CONTENT_TYPES_PART])
    existing = {override.get("PartName") for override in root.findall(f"{{{CT_NS}}}Override")}
    for name in FOOTER_PARTS.values():
        part_name = f"/{name}"
        if part_name in existing:
            continue
        override = etree.SubElement(root, f"{{{CT_NS}}}Override")
        override.set("PartName", part_name)
        override.set("ContentType", FOOTER_CONTENT_TYPE)
    parts[CONTENT_TYPES_PART] = _serialize(root)


def _patch_document(
    parts: dict[str, bytes],
    spec: ReferenceSpec,
    footer_ids: dict[str, str],
) -> None:
    """Tulis geometri halaman, referensi footer, dan ``titlePg``."""

    root = etree.fromstring(parts[DOCUMENT_PART])
    body = root.find(_w("body"))
    if body is None:
        raise ReferenceBuildError("REF-BUILD: word/document.xml tidak memiliki w:body")
    sect_pr = body.find(_w("sectPr"))
    if sect_pr is None:
        sect_pr = etree.SubElement(body, _w("sectPr"))

    for local_name in ("footerReference", "pgSz", "pgMar", "titlePg"):
        for element in sect_pr.findall(_w(local_name)):
            sect_pr.remove(element)

    # Footer default kanan, footer first tengah (awal bab), footer even kosong.
    # titlePg mengaktifkan footer first pada halaman pertama section;
    # panduan.md hal. 6 (HLM-03, HLM-05, HLM-06).
    for role in ("default", "first", "even"):
        reference = etree.Element(_w("footerReference"))
        reference.set(_w("type"), role)
        reference.set(_r("id"), footer_ids[role])
        _sectpr_insert(sect_pr, reference)

    # Ukuran A4 dan margin 4/3/4/3 cm; panduan.md hal. 5 (KRT-01..KRT-05).
    page_size = etree.Element(_w("pgSz"))
    page_size.set(_w("w"), str(spec.page_width_twips))
    page_size.set(_w("h"), str(spec.page_height_twips))
    _sectpr_insert(sect_pr, page_size)

    # Margin dan jarak footer; panduan.md hal. 5 (KRT-02..KRT-05) untuk
    # margin, sedangkan jarak header/footer tidak diatur.
    page_margin = etree.Element(_w("pgMar"))
    page_margin.set(_w("top"), str(spec.margin_top_twips))
    page_margin.set(_w("right"), str(spec.margin_right_twips))
    page_margin.set(_w("bottom"), str(spec.margin_bottom_twips))
    page_margin.set(_w("left"), str(spec.margin_left_twips))
    page_margin.set(_w("header"), str(spec.header_distance_twips))
    page_margin.set(_w("footer"), str(spec.footer_distance_twips))
    page_margin.set(_w("gutter"), str(spec.gutter_twips))
    _sectpr_insert(sect_pr, page_margin)

    if spec.title_page:
        _sectpr_insert(sect_pr, etree.Element(_w("titlePg")))

    parts[DOCUMENT_PART] = _serialize(root)


def build_reference(
    base: Path = DEFAULT_BASE,
    output: Path = DEFAULT_OUTPUT,
    spec: ReferenceSpec = SPEC,
) -> Path:
    """Bangun reference DOCX dari ``base`` dan kembalikan path keluaran."""

    parts = _read_parts(base)
    footer_ids = _patch_relationships(parts)
    _patch_styles(parts, spec)
    _patch_numbering(parts)
    _patch_content_types(parts)
    _patch_document(parts, spec, footer_ids)

    parts[FOOTER_PARTS["default"]] = _serialize(_footer_root(spec, alignment="right"))
    parts[FOOTER_PARTS["first"]] = _serialize(_footer_root(spec, alignment="center"))
    parts[FOOTER_PARTS["even"]] = _serialize(_footer_root(spec, alignment=None))

    _write_parts(parts, output)
    return output


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; mengembalikan kode keluar proses."""

    parser = argparse.ArgumentParser(
        description="Bangun reference DOCX deterministik dari base.docx.",
    )
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    arguments = parser.parse_args(argv)

    try:
        build_reference(arguments.base, arguments.out)
    except ReferenceInputError as error:
        print(error, file=sys.stderr)
        return 2
    except ReferenceBuildError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"reference: {arguments.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
