#!/usr/bin/env python3
"""Bangun ``reference.docx`` dari ``base.docx`` Pandoc secara deterministik.

Kontrak:

- Masukan adalah ``base.docx`` hasil
  ``pandoc --print-default-data-file reference.docx``.
- Keluaran memakai ukuran halaman, margin, empat style, tiga footer, dan
  ``sectPr`` yang nilainya didefinisikan di :class:`ReferenceSpec`.
- Setiap nilai tampilan merujuk halaman ``docs/format/panduan-teks.md``.
  Nomor halaman mengacu pada heading ``## Halaman N`` di berkas itu.
- ZIP keluaran memakai timestamp tetap dan urutan part tetap sehingga dua
  build dari masukan yang sama menghasilkan byte identik.
- Jangan mengedit ``reference.docx`` secara langsung; ubah nilai di berkas ini
  lalu jalankan build ulang.
"""

import argparse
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

HERE = Path(__file__).resolve().parent
DEFAULT_BASE = HERE / "base.docx"
DEFAULT_OUTPUT = HERE / "reference.docx"

STATIC_ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
ZIP_COMPRESSION_LEVEL = 9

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


@dataclass(frozen=True)
class ReferenceSpec:
    """Nilai tampilan reference yang dirujuk ke halaman panduan teks."""

    # Lebar A4 210 mm = 11906 twip; panduan-teks.md hal. 5.
    page_width_twips: int = 11906
    # Tinggi A4 297 mm = 16838 twip; panduan-teks.md hal. 5.
    page_height_twips: int = 16838
    # Batas kiri 4 cm = 2268 twip; panduan-teks.md hal. 5.
    margin_left_twips: int = 2268
    # Batas kanan 3 cm = 1701 twip; panduan-teks.md hal. 5.
    margin_right_twips: int = 1701
    # Batas atas 4 cm = 2268 twip; panduan-teks.md hal. 5.
    margin_top_twips: int = 2268
    # Batas bawah 3 cm = 1701 twip; panduan-teks.md hal. 5.
    margin_bottom_twips: int = 1701
    # Jarak header 1,27 cm = 720 twip; panduan-teks.md hal. 5 tidak
    # menyebut angka, nilai mengikuti kontrak format.
    header_distance_twips: int = 720
    # Jarak footer 1,27 cm = 720 twip; panduan-teks.md hal. 5 tidak
    # menyebut angka, nilai mengikuti kontrak format.
    footer_distance_twips: int = 720
    # Gutter 0; panduan-teks.md hal. 5.
    gutter_twips: int = 0
    # Huruf badan Times New Roman; panduan-teks.md hal. 6.
    body_font: str = "Times New Roman"
    # Ukuran badan 12 pt = 24 setengah poin; panduan-teks.md hal. 6.
    body_size_half_points: int = 24
    # Spasi 1,5 baris = 360 twip; panduan-teks.md hal. 6.
    body_line_twips: int = 360
    # Indentasi baris pertama 8 karakter normal = 1,25 cm = 709 twip;
    # panduan-teks.md hal. 6.
    body_first_line_indent_twips: int = 709
    # Judul bab 12 pt = 24 setengah poin; panduan-teks.md hal. 6.
    heading1_size_half_points: int = 24
    # Caption 12 pt = 24 setengah poin; panduan-teks.md hal. 9.
    caption_size_half_points: int = 24
    # Caption satu spasi = 240 twip; panduan-teks.md hal. 9.
    caption_line_twips: int = 240
    # Nomor halaman footer 12 pt = 24 setengah poin; panduan-teks.md hal. 6.
    footer_size_half_points: int = 24
    # Halaman pertama section memakai footer berbeda agar awal bab rata
    # tengah; panduan-teks.md hal. 6.
    title_page: bool = True


SPEC = ReferenceSpec()

FOOTER_PARTS = {
    # Footer halaman biasa, nomor di kanan bawah; panduan-teks.md hal. 6.
    "default": "word/footer-right.xml",
    # Footer halaman pertama bab, nomor di tengah bawah; panduan-teks.md hal. 6.
    "first": "word/footer-center.xml",
    # Footer kosong untuk sampul yang tidak bernomor; panduan-teks.md hal. 6.
    # Part ini dirujuk sebagai even agar tetap terdaftar di package;
    # evenAndOddHeaders tidak diaktifkan pada base.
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
        raise FileNotFoundError(f"base reference tidak ditemukan: {path}")
    with zipfile.ZipFile(path) as archive:
        return {
            info.filename: archive.read(info.filename)
            for info in archive.infolist()
            if not info.is_dir()
        }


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


def _add_style_name(style: etree._Element, value: str) -> None:
    """Tambahkan ``w:name`` pada elemen style."""

    name = etree.SubElement(style, _w("name"))
    name.set(_w("val"), value)


def _add_ppr_property(
    ppr: etree._Element,
    local_name: str,
    values: dict[str, str],
) -> etree._Element:
    """Tambahkan satu properti paragraf dengan atribut ``w:*``."""

    element = etree.SubElement(ppr, _w(local_name))
    for key, value in values.items():
        element.set(_w(key), value)
    return element


def _add_rpr(
    rpr: etree._Element,
    font: str,
    size_half_points: int,
) -> None:
    """Isi run properties dengan font dan ukuran yang sama untuk semua script."""

    fonts = etree.SubElement(rpr, _w("rFonts"))
    fonts.set(_w("ascii"), font)
    fonts.set(_w("hAnsi"), font)
    fonts.set(_w("cs"), font)
    size = etree.SubElement(rpr, _w("sz"))
    size.set(_w("val"), str(size_half_points))
    size_cs = etree.SubElement(rpr, _w("szCs"))
    size_cs.set(_w("val"), str(size_half_points))


def _style_normal(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``Normal``: TNR 12 pt, spasi 1,5, rata kiri-kanan."""

    style = etree.Element(_w("style"))
    style.set(_w("type"), "paragraph")
    style.set(_w("default"), "1")
    style.set(_w("styleId"), "Normal")
    _add_style_name(style, "Normal")
    etree.SubElement(style, _w("qFormat"))

    ppr = etree.SubElement(style, _w("pPr"))
    # Spasi 1,5 baris dan tanpa jarak tambahan; panduan-teks.md hal. 6.
    _add_ppr_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Awal paragraf menjorok 8 karakter normal; panduan-teks.md hal. 6.
    _add_ppr_property(
        ppr,
        "ind",
        {"firstLine": str(spec.body_first_line_indent_twips)},
    )
    # Paragraf rata kiri-kanan; panduan-teks.md hal. 6.
    _add_ppr_property(ppr, "jc", {"val": "both"})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_rpr(rpr, spec.body_font, spec.body_size_half_points)
    return style


def _style_heading1(spec: ReferenceSpec) -> etree._Element:
    """Buat style ``Heading1``: judul bab tebal, rata tengah, 12 pt."""

    style = etree.Element(_w("style"))
    style.set(_w("type"), "paragraph")
    style.set(_w("styleId"), "Heading1")
    _add_style_name(style, "heading 1")
    based_on = etree.SubElement(style, _w("basedOn"))
    based_on.set(_w("val"), "Normal")
    next_style = etree.SubElement(style, _w("next"))
    next_style.set(_w("val"), "BodyText")
    link = etree.SubElement(style, _w("link"))
    link.set(_w("val"), "Heading1Char")
    priority = etree.SubElement(style, _w("uiPriority"))
    priority.set(_w("val"), "9")
    etree.SubElement(style, _w("qFormat"))

    ppr = etree.SubElement(style, _w("pPr"))
    etree.SubElement(ppr, _w("keepNext"))
    etree.SubElement(ppr, _w("keepLines"))
    # Spasi 1,5 baris dan tanpa jarak tambahan; panduan-teks.md hal. 6.
    _add_ppr_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.body_line_twips),
            "lineRule": "auto",
        },
    )
    # Judul bab tidak memakai indentasi baris pertama; panduan-teks.md hal. 6.
    _add_ppr_property(ppr, "ind", {"firstLine": "0"})
    # Judul bab simetris terhadap batas kiri dan kanan; panduan-teks.md hal. 6.
    _add_ppr_property(ppr, "jc", {"val": "center"})
    outline = etree.SubElement(ppr, _w("outlineLvl"))
    outline.set(_w("val"), "0")

    rpr = etree.SubElement(style, _w("rPr"))
    fonts = etree.SubElement(rpr, _w("rFonts"))
    fonts.set(_w("ascii"), spec.body_font)
    fonts.set(_w("hAnsi"), spec.body_font)
    fonts.set(_w("cs"), spec.body_font)
    etree.SubElement(rpr, _w("b"))
    etree.SubElement(rpr, _w("bCs"))
    # Judul dicetak tebal dan hitam; panduan-teks.md hal. 6.
    color = etree.SubElement(rpr, _w("color"))
    color.set(_w("val"), "000000")
    size = etree.SubElement(rpr, _w("sz"))
    size.set(_w("val"), str(spec.heading1_size_half_points))
    size_cs = etree.SubElement(rpr, _w("szCs"))
    size_cs.set(_w("val"), str(spec.heading1_size_half_points))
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

    style = etree.Element(_w("style"))
    style.set(_w("type"), "paragraph")
    style.set(_w("customStyle"), "1")
    style.set(_w("styleId"), style_id)
    _add_style_name(style, name)
    based_on = etree.SubElement(style, _w("basedOn"))
    based_on.set(_w("val"), "Normal")
    etree.SubElement(style, _w("qFormat"))

    ppr = etree.SubElement(style, _w("pPr"))
    if keep_next:
        etree.SubElement(ppr, _w("keepNext"))
    # Caption satu spasi; panduan-teks.md hal. 9.
    _add_ppr_property(
        ppr,
        "spacing",
        {
            "before": "0",
            "after": "0",
            "line": str(spec.caption_line_twips),
            "lineRule": "auto",
        },
    )
    # Caption tidak memakai indentasi; panduan-teks.md hal. 9.
    _add_ppr_property(
        ppr,
        "ind",
        {"left": "0", "right": "0", "firstLine": "0"},
    )
    # Judul tabel rapat kiri, judul gambar di bawah gambar; hal. 9.
    _add_ppr_property(ppr, "jc", {"val": alignment})

    rpr = etree.SubElement(style, _w("rPr"))
    _add_rpr(rpr, spec.body_font, spec.caption_size_half_points)
    return style


def _patch_styles(parts: dict[str, bytes], spec: ReferenceSpec) -> None:
    """Ganti empat style target tanpa mengubah urutan style lain."""

    root = etree.fromstring(parts["word/styles.xml"])
    replacements = {
        "Normal": _style_normal(spec),
        # Judul bab tebal dan rata tengah; panduan-teks.md hal. 6.
        "Heading1": _style_heading1(spec),
        # Judul tabel di atas tabel dan rapat kiri; panduan-teks.md hal. 9.
        "TableCaption": _style_caption(
            spec,
            style_id="TableCaption",
            name="Table Caption",
            alignment="left",
            keep_next=True,
        ),
        # Judul gambar di bawah gambar dan rata tengah; panduan-teks.md hal. 9.
        "ImageCaption": _style_caption(
            spec,
            style_id="ImageCaption",
            name="Image Caption",
            alignment="center",
            keep_next=False,
        ),
    }
    found: set[str] = set()
    for style in list(root.findall(_w("style"))):
        style_id = style.get(_w("styleId"))
        if style_id in replacements:
            style.getparent().replace(style, replacements[style_id])
            found.add(style_id)
    missing = sorted(set(replacements) - found)
    if missing:
        raise ValueError(f"style tidak ditemukan di base: {', '.join(missing)}")
    parts["word/styles.xml"] = _serialize(root)


def _insert_ordered(parent: etree._Element, child: etree._Element, order: tuple[str, ...]) -> None:
    """Sisipkan child sesuai urutan schema, bukan sekadar append."""

    rank = order.index(etree.QName(child).localname)
    for index, existing in enumerate(list(parent)):
        local_name = etree.QName(existing).localname
        if local_name in order and order.index(local_name) > rank:
            parent.insert(index, child)
            return
    parent.append(child)


def _footer_root(
    spec: ReferenceSpec,
    *,
    alignment: str | None,
) -> etree._Element:
    """Buat part footer berisi field ``PAGE`` atau paragraf kosong."""

    footer = etree.Element(_w("ftr"), nsmap={"w": W})
    paragraph = etree.SubElement(footer, _w("p"))
    if alignment is None:
        # Sampul tidak menampilkan nomor halaman; panduan-teks.md hal. 6.
        return footer

    ppr = etree.SubElement(paragraph, _w("pPr"))
    # Footer satu spasi agar tidak menambah tinggi; panduan-teks.md hal. 6.
    _add_ppr_property(
        ppr,
        "spacing",
        {"before": "0", "after": "0", "line": "240", "lineRule": "auto"},
    )
    _add_ppr_property(ppr, "jc", {"val": alignment})

    def add_run() -> etree._Element:
        run = etree.SubElement(paragraph, _w("r"))
        rpr = etree.SubElement(run, _w("rPr"))
        _add_rpr(rpr, spec.body_font, spec.footer_size_half_points)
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

    part_name = "word/_rels/document.xml.rels"
    root = etree.fromstring(parts[part_name])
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

    parts[part_name] = _serialize(root)
    return ids


def _patch_content_types(parts: dict[str, bytes]) -> None:
    """Daftarkan part footer baru sebagai override content type."""

    root = etree.fromstring(parts["[Content_Types].xml"])
    existing = {override.get("PartName") for override in root.findall(f"{{{CT_NS}}}Override")}
    for name in FOOTER_PARTS.values():
        part_name = f"/{name}"
        if part_name in existing:
            continue
        override = etree.SubElement(root, f"{{{CT_NS}}}Override")
        override.set("PartName", part_name)
        override.set("ContentType", FOOTER_CONTENT_TYPE)
    parts["[Content_Types].xml"] = _serialize(root)


def _patch_document(
    parts: dict[str, bytes],
    spec: ReferenceSpec,
    footer_ids: dict[str, str],
) -> None:
    """Tulis geometri halaman, referensi footer, dan ``titlePg``."""

    root = etree.fromstring(parts["word/document.xml"])
    body = root.find(_w("body"))
    if body is None:
        raise ValueError("word/document.xml tidak memiliki w:body")
    sect_pr = body.find(_w("sectPr"))
    if sect_pr is None:
        sect_pr = etree.SubElement(body, _w("sectPr"))

    for local_name in ("footerReference", "pgSz", "pgMar", "titlePg"):
        for element in sect_pr.findall(_w(local_name)):
            sect_pr.remove(element)

    # Footer default kanan, footer first tengah (awal bab), footer even kosong.
    # titlePg mengaktifkan footer first pada halaman pertama section.
    for index, role in enumerate(("default", "first", "even")):
        reference = etree.Element(_w("footerReference"))
        reference.set(_w("type"), role)
        reference.set(_r("id"), footer_ids[role])
        sect_pr.insert(index, reference)

    # Ukuran A4 dan margin 4/3/4/3 cm; panduan-teks.md hal. 5.
    page_size = etree.Element(_w("pgSz"))
    page_size.set(_w("w"), str(spec.page_width_twips))
    page_size.set(_w("h"), str(spec.page_height_twips))
    _insert_ordered(sect_pr, page_size, SECTPR_ORDER)

    page_margin = etree.Element(_w("pgMar"))
    page_margin.set(_w("top"), str(spec.margin_top_twips))
    page_margin.set(_w("right"), str(spec.margin_right_twips))
    page_margin.set(_w("bottom"), str(spec.margin_bottom_twips))
    page_margin.set(_w("left"), str(spec.margin_left_twips))
    page_margin.set(_w("header"), str(spec.header_distance_twips))
    page_margin.set(_w("footer"), str(spec.footer_distance_twips))
    page_margin.set(_w("gutter"), str(spec.gutter_twips))
    _insert_ordered(sect_pr, page_margin, SECTPR_ORDER)

    if spec.title_page:
        _insert_ordered(sect_pr, etree.Element(_w("titlePg")), SECTPR_ORDER)

    parts["word/document.xml"] = _serialize(root)


def build_reference(
    base: Path = DEFAULT_BASE,
    output: Path = DEFAULT_OUTPUT,
    spec: ReferenceSpec = SPEC,
) -> Path:
    """Bangun reference DOCX dari ``base`` dan kembalikan path keluaran."""

    parts = _read_parts(base)
    footer_ids = _patch_relationships(parts)
    _patch_styles(parts, spec)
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

    build_reference(arguments.base, arguments.out)
    print(f"reference: {arguments.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
