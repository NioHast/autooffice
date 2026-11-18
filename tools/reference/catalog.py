#!/usr/bin/env python3
"""Hasilkan katalog yang dapat dibaca dari ``reference.docx``.

Katalog ditulis dalam dua bentuk:

- ``docs/format/reference-catalog.md`` untuk dibaca manusia;
- ``tools/reference/reference-catalog.json`` untuk dibaca mesin.

Katalog memuat seluruh isi ``reference.docx``, termasuk style bawaan
``base.docx`` yang tidak ditulis di ``build.py``. Opsi ``--check``
menghasilkan ulang katalog di memori lalu membandingkannya dengan berkas
yang tersimpan, sehingga katalog yang basi terdeteksi sebagai drift.

Kode keluar ``--check`` adalah 0 bila sama, 1 bila berbeda, dan 2 bila
reference tidak ditemukan. Pembacaan DOCX hanya memakai ``zipfile`` dan
``lxml``; tidak ada COM atau Microsoft Word.
"""

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
FORMATS_DIR = REPO_ROOT / "src" / "autooffice" / "docx_next" / "data" / "formats"
DEFAULT_REFERENCE = FORMATS_DIR / "undip-msi" / "reference.docx"
DEFAULT_MARKDOWN = REPO_ROOT / "docs" / "format" / "reference-catalog.md"
DEFAULT_JSON = HERE / "reference-catalog.json"

STYLES_PART = "word/styles.xml"
NUMBERING_PART = "word/numbering.xml"
DOCUMENT_PART = "word/document.xml"
DOCUMENT_RELS_PART = "word/_rels/document.xml.rels"
THEME_PART = "word/theme/theme1.xml"

SCHEMA_VERSION = 1

FONT_KEYS = (
    "ascii",
    "hAnsi",
    "cs",
    "eastAsia",
    "asciiTheme",
    "hAnsiTheme",
    "cstheme",
    "eastAsiaTheme",
)
EXPLICIT_FONT_KEYS = ("ascii", "hAnsi", "cs", "eastAsia")
THEME_FONT_KEYS = ("asciiTheme", "hAnsiTheme", "cstheme", "eastAsiaTheme")

SPACING_ORDER = ("before", "after", "line", "lineRule")
INDENT_ORDER = ("left", "right", "firstLine", "hanging")
PAGE_MARGIN_ORDER = ("top", "right", "bottom", "left", "header", "footer", "gutter")
PAGE_SIZE_ORDER = ("w", "h", "orient")
FOOTER_ROLE_ORDER = {"default": 0, "first": 1, "even": 2}

INTEGER_PATTERN = re.compile(r"-?\d+")


class CatalogError(RuntimeError):
    """Part reference tidak dapat dibaca sebagai katalog."""

    code = "REF-CATALOG"


def _w(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""

    return f"{{{W}}}{local_name}"


def _r(local_name: str) -> str:
    """Kembalikan nama atribut relationship."""

    return f"{{{R}}}{local_name}"


def _a(local_name: str) -> str:
    """Kembalikan nama tag DrawingML."""

    return f"{{{A}}}{local_name}"


def _read_parts(path: Path) -> dict[str, bytes]:
    """Baca seluruh part DOCX sebagai peta nama ke byte."""

    try:
        with zipfile.ZipFile(path) as archive:
            return {
                info.filename: archive.read(info.filename)
                for info in archive.infolist()
                if not info.is_dir()
            }
    except zipfile.BadZipFile as error:
        raise CatalogError(f"REF-CATALOG: bukan DOCX: {path}") from error


def _xml(parts: dict[str, bytes], name: str) -> etree._Element:
    """Baca satu part XML dan beri pesan error yang jelas bila tidak ada."""

    data = parts.get(name)
    if data is None:
        raise CatalogError(f"REF-CATALOG: part tidak ditemukan: {name}")
    try:
        return etree.fromstring(data)
    except etree.XMLSyntaxError as error:
        raise CatalogError(f"REF-CATALOG: XML tidak valid: {name}") from error


def _display_path(path: Path) -> str:
    """Kembalikan path relatif repo, atau nama berkas untuk path luar repo."""

    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.name


def _int(value: str | None) -> int | None:
    """Ubah nilai atribut menjadi int bila berbentuk angka."""

    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _scalar(value: str) -> int | str:
    """Ubah nilai numerik menjadi int, selain itu biarkan string."""

    if INTEGER_PATTERN.fullmatch(value):
        return int(value)
    return value


def _attributes(element: etree._Element | None) -> dict[str, int | str] | None:
    """Kembalikan seluruh atribut elemen dengan urutan nama yang stabil."""

    if element is None:
        return None
    items = sorted(element.attrib.items(), key=lambda item: etree.QName(item[0]).localname)
    return {etree.QName(key).localname: _scalar(value) for key, value in items}


def _val(element: etree._Element | None) -> str | None:
    """Kembalikan atribut ``w:val`` dari elemen."""

    if element is None:
        return None
    return element.get(_w("val"))


def _child_val(parent: etree._Element | None, local_name: str) -> str | None:
    """Kembalikan ``w:val`` dari child bernama tertentu."""

    if parent is None:
        return None
    return _val(parent.find(_w(local_name)))


def _on_off(element: etree._Element | None) -> bool | None:
    """Kembalikan nilai properti boolean OOXML, atau None bila tidak ditulis."""

    if element is None:
        return None
    value = element.get(_w("val"))
    if value is None:
        return True
    return value.lower() not in {"0", "false", "off"}


def _tabs(parent: etree._Element | None) -> list[dict[str, int | str]]:
    """Kembalikan daftar tab pada ``w:pPr`` sesuai urutan dokumen."""

    if parent is None:
        return []
    container = parent.find(_w("tabs"))
    if container is None:
        return []
    tabs: list[dict[str, int | str]] = []
    for tab in container.findall(_w("tab")):
        attributes = _attributes(tab)
        if attributes is not None:
            tabs.append(attributes)
    return tabs


def _font(style: etree._Element) -> dict[str, str | None]:
    """Kembalikan font eksplisit dan font tema dari ``w:rFonts``."""

    record: dict[str, str | None] = dict.fromkeys(FONT_KEYS)
    rpr = style.find(_w("rPr"))
    fonts = rpr.find(_w("rFonts")) if rpr is not None else None
    if fonts is None:
        return record
    for key in FONT_KEYS:
        record[key] = fonts.get(_w(key))
    return record


def _num_pr(ppr: etree._Element | None) -> dict[str, int | None] | None:
    """Kembalikan ``w:numPr`` sebagai nomor dan tingkat numbering."""

    if ppr is None:
        return None
    element = ppr.find(_w("numPr"))
    if element is None:
        return None
    return {
        "ilvl": _int(_val(element.find(_w("ilvl")))),
        "numId": _int(_val(element.find(_w("numId")))),
    }


def _style_record(style: etree._Element) -> dict[str, object]:
    """Rangkum satu ``w:style`` menjadi record katalog."""

    ppr = style.find(_w("pPr"))
    rpr = style.find(_w("rPr"))
    return {
        "styleId": style.get(_w("styleId")),
        "name": _child_val(style, "name"),
        "type": style.get(_w("type")),
        "basedOn": _child_val(style, "basedOn"),
        "font": _font(style),
        "size": _int(_child_val(rpr, "sz")),
        "bold": _on_off(rpr.find(_w("b")) if rpr is not None else None),
        "italic": _on_off(rpr.find(_w("i")) if rpr is not None else None),
        "color": _child_val(rpr, "color"),
        "spacing": _attributes(ppr.find(_w("spacing")) if ppr is not None else None),
        "ind": _attributes(ppr.find(_w("ind")) if ppr is not None else None),
        "tabs": _tabs(ppr),
        "jc": _child_val(ppr, "jc"),
        "keepNext": _on_off(ppr.find(_w("keepNext")) if ppr is not None else None),
        "keepLines": _on_off(ppr.find(_w("keepLines")) if ppr is not None else None),
        "outlineLvl": _int(_child_val(ppr, "outlineLvl")),
        "numPr": _num_pr(ppr),
    }


def _styles(parts: dict[str, bytes]) -> list[dict[str, object]]:
    """Kembalikan seluruh style, diurutkan menurut ``styleId``."""

    root = _xml(parts, STYLES_PART)
    records = [
        _style_record(style)
        for style in root.findall(_w("style"))
        if style.get(_w("styleId")) is not None
    ]
    records.sort(key=lambda record: str(record["styleId"]))
    return records


def _level_record(level: etree._Element) -> dict[str, object]:
    """Rangkum satu ``w:lvl`` numbering."""

    ppr = level.find(_w("pPr"))
    return {
        "level": _int(level.get(_w("ilvl"))),
        "start": _int(_child_val(level, "start")),
        "numFmt": _child_val(level, "numFmt"),
        "pStyle": _child_val(level, "pStyle"),
        "isLgl": _on_off(level.find(_w("isLgl"))),
        "suff": _child_val(level, "suff"),
        "lvlText": _child_val(level, "lvlText"),
        "lvlJc": _child_val(level, "lvlJc"),
        "ind": _attributes(ppr.find(_w("ind")) if ppr is not None else None),
        "tabs": _tabs(ppr),
    }


def _numbering(parts: dict[str, bytes]) -> list[dict[str, object]]:
    """Kembalikan abstractNum beserta num dan level 0-8 yang dimilikinya."""

    root = _xml(parts, NUMBERING_PART)
    numbers: dict[int, list[int]] = {}
    for num in root.findall(_w("num")):
        num_id = _int(num.get(_w("numId")))
        abstract_id = _int(_val(num.find(_w("abstractNumId"))))
        if num_id is None or abstract_id is None:
            continue
        numbers.setdefault(abstract_id, []).append(num_id)

    records: list[dict[str, object]] = []
    for abstract in root.findall(_w("abstractNum")):
        abstract_id = _int(abstract.get(_w("abstractNumId")))
        if abstract_id is None:
            continue
        levels = [_level_record(level) for level in abstract.findall(_w("lvl"))]
        levels.sort(key=lambda level: -1 if level["level"] is None else int(level["level"]))
        records.append(
            {
                "abstractNumId": abstract_id,
                "numIds": sorted(numbers.get(abstract_id, [])),
                "levels": levels,
            }
        )
    records.sort(key=lambda record: int(record["abstractNumId"]))
    return records


def _relationships(parts: dict[str, bytes]) -> dict[str, dict[str, str]]:
    """Peta ``rId`` ke tipe dan target relationship document."""

    root = _xml(parts, DOCUMENT_RELS_PART)
    relationships: dict[str, dict[str, str]] = {}
    for relationship in root:
        relationship_id = relationship.get("Id")
        if relationship_id is None:
            continue
        relationships[relationship_id] = {
            "type": relationship.get("Type") or "",
            "target": relationship.get("Target") or "",
        }
    return relationships


def _part_target(target: str) -> str:
    """Ubah target relationship relatif menjadi nama part di dalam package."""

    cleaned = target.replace("\\", "/")
    if cleaned.startswith("/"):
        return cleaned.lstrip("/")
    return f"word/{cleaned}"


def _section(
    parts: dict[str, bytes],
    relationships: dict[str, dict[str, str]],
) -> dict[str, object] | None:
    """Rangkum ``w:sectPr`` dokumen: ukuran, margin, titlePg, dan footer."""

    root = _xml(parts, DOCUMENT_PART)
    section = root.find(f"{_w('body')}/{_w('sectPr')}")
    if section is None:
        return None

    references: list[dict[str, object]] = []
    for reference in section.findall(_w("footerReference")):
        relationship_id = reference.get(_r("id"))
        target = relationships.get(relationship_id or "", {}).get("target")
        references.append(
            {
                "type": reference.get(_w("type")),
                "relationshipId": relationship_id,
                "part": _part_target(target) if target else None,
            }
        )

    return {
        "pgSz": _attributes(section.find(_w("pgSz"))),
        "pgMar": _attributes(section.find(_w("pgMar"))),
        "titlePg": bool(_on_off(section.find(_w("titlePg")))),
        "footerReferences": references,
    }


def _footer_parts(parts: dict[str, bytes]) -> list[str]:
    """Nama part footer di dalam package, diurutkan."""

    return sorted(
        name for name in parts if name.startswith("word/footer") and name.endswith(".xml")
    )


def _footer_fields(root: etree._Element) -> list[str]:
    """Instruksi field pada footer, sesuai urutan kemunculan."""

    fields: list[str] = []
    for element in root.iter():
        if element.tag == _w("instrText"):
            text = element.text or ""
        elif element.tag == _w("fldSimple"):
            text = element.get(_w("instr")) or ""
        else:
            continue
        normalized = " ".join(text.split())
        if normalized:
            fields.append(normalized)
    return fields


def _footer_alignment(root: etree._Element) -> str | None:
    """Perataan paragraf pertama footer yang punya ``w:jc``."""

    for paragraph in root.iter(_w("p")):
        value = _child_val(paragraph.find(_w("pPr")), "jc")
        if value is not None:
            return value
    return None


def _footers(
    parts: dict[str, bytes],
    section: dict[str, object] | None,
) -> list[dict[str, object]]:
    """Rangkum setiap part footer beserta peran, perataan, dan field."""

    roles: dict[str, list[str]] = {}
    if section is not None:
        for reference in section["footerReferences"]:
            part = reference["part"]
            role = reference["type"]
            if isinstance(part, str) and isinstance(role, str):
                roles.setdefault(part, []).append(role)

    records: list[dict[str, object]] = []
    for name in _footer_parts(parts):
        root = _xml(parts, name)
        part_roles = sorted(set(roles.get(name, [])))
        records.append(
            {
                "part": name,
                "type": part_roles[0] if part_roles else None,
                "alignment": _footer_alignment(root),
                "fields": _footer_fields(root),
            }
        )
    records.sort(
        key=lambda record: (
            FOOTER_ROLE_ORDER.get(str(record["type"]), len(FOOTER_ROLE_ORDER)),
            str(record["part"]),
        )
    )
    return records


def _typeface(parent: etree._Element, local_name: str) -> str | None:
    """Kembalikan atribut ``typeface`` child font tema."""

    element = parent.find(_a(local_name))
    if element is None:
        return None
    return element.get("typeface")


def _theme(parts: dict[str, bytes]) -> dict[str, object] | None:
    """Font major dan minor dari ``word/theme/theme1.xml``."""

    if THEME_PART not in parts:
        return None
    root = _xml(parts, THEME_PART)
    scheme = root.find(f".//{_a('fontScheme')}")
    if scheme is None:
        return None

    def font(local_name: str) -> dict[str, str | None] | None:
        element = scheme.find(_a(local_name))
        if element is None:
            return None
        return {
            "latin": _typeface(element, "latin"),
            "eastAsia": _typeface(element, "ea"),
            "complexScript": _typeface(element, "cs"),
        }

    return {"major": font("majorFont"), "minor": font("minorFont")}


def build_catalog(reference: Path) -> dict[str, object]:
    """Baca ``reference`` dan kembalikan katalog sebagai data yang siap ditulis."""

    data = reference.read_bytes()
    parts = _read_parts(reference)
    relationships = _relationships(parts)
    section = _section(parts, relationships)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "source": {
            "path": _display_path(reference),
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "partCount": len(parts),
        },
        "theme": _theme(parts),
        "sectPr": section,
        "footers": _footers(parts, section),
        "numbering": _numbering(parts),
        "styles": _styles(parts),
    }


def _inline(value: str) -> str:
    """Escape nilai agar aman di dalam sel tabel Markdown."""

    return value.replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def _cell(value: object) -> str:
    """Format nilai skalar untuk sel tabel; nilai kosong menjadi em dash."""

    if value is None:
        return "—"
    if value is True:
        return "ya"
    if value is False:
        return "tidak"
    if isinstance(value, list):
        if not value:
            return "—"
        return ", ".join(_inline(str(item)) for item in value)
    text = str(value)
    return _inline(text) if text else "—"


def _quoted(value: object) -> str:
    """Format nilai teks dengan tanda kutip agar spasi terlihat."""

    if value is None:
        return "—"
    return _inline(f'"{value}"')


def _format_attributes(
    attributes: dict[str, int | str] | None,
    order: tuple[str, ...],
) -> str:
    """Format peta atribut sebagai pasangan kunci=nilai yang ringkas."""

    if not attributes:
        return "—"
    keys = [key for key in order if key in attributes]
    keys.extend(sorted(key for key in attributes if key not in order))
    return " ".join(f"{key}={attributes[key]}" for key in keys)


def _format_font(font: dict[str, str | None]) -> str:
    """Ringkas font eksplisit, atau font tema bila hanya tema yang ditulis."""

    explicit = [(key, font.get(key)) for key in EXPLICIT_FONT_KEYS if font.get(key)]
    values = {value for _, value in explicit}
    if len(values) == 1 and len(explicit) == 3:
        return _cell(next(iter(values)))
    if explicit:
        return _inline("; ".join(f"{key}={value}" for key, value in explicit))
    themes = [font.get(key) for key in THEME_FONT_KEYS if font.get(key)]
    if themes:
        unique = list(dict.fromkeys(theme for theme in themes if theme is not None))
        return _inline("tema " + "/".join(unique))
    return "—"


def _format_tabs(tabs: list[dict[str, int | str]]) -> str:
    """Format daftar tab sebagai ``val@pos``."""

    if not tabs:
        return "—"
    parts: list[str] = []
    for tab in tabs:
        text = f"{tab.get('val', '?')}@{tab.get('pos', '?')}"
        if tab.get("leader"):
            text += f" leader={tab['leader']}"
        parts.append(_inline(text))
    return ", ".join(parts)


def _format_num_pr(num_pr: dict[str, int | None] | None) -> str:
    """Format ``w:numPr`` sebagai ``numId`` dan ``ilvl``."""

    if not num_pr:
        return "—"
    parts: list[str] = []
    if num_pr.get("numId") is not None:
        parts.append(f"numId={num_pr['numId']}")
    if num_pr.get("ilvl") is not None:
        parts.append(f"ilvl={num_pr['ilvl']}")
    return ", ".join(parts) or "—"


def _theme_summary(theme: dict[str, object] | None) -> str:
    """Ringkasan font major dan minor untuk tabel header."""

    if not theme:
        return "—"
    parts: list[str] = []
    for role in ("major", "minor"):
        font = theme.get(role)
        if isinstance(font, dict) and font.get("latin"):
            parts.append(f"{role} `{font['latin']}`")
    return ", ".join(parts) or "—"


def _markdown_table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> list[str]:
    """Susun tabel Markdown dari header dan baris yang sudah diformat."""

    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def _numbering_summary(numbering: list[dict[str, object]]) -> str:
    """Ringkasan jumlah abstractNum, num, dan level."""

    num_count = sum(len(item["numIds"]) for item in numbering)
    level_count = sum(len(item["levels"]) for item in numbering)
    return f"{len(numbering)} abstractNum, {num_count} num, {level_count} level"


def render_markdown(catalog: dict[str, object]) -> str:
    """Render katalog sebagai Markdown deterministik."""

    source = catalog["source"]
    styles = catalog["styles"]
    numbering = catalog["numbering"]
    footers = catalog["footers"]
    section = catalog["sectPr"]
    theme = catalog["theme"]

    style_count = len(styles)

    lines: list[str] = [
        "# Katalog reference.docx",
        "",
        "Berkas ini dihasilkan oleh `tools/reference/catalog.py` dari",
        f"`{source['path']}`.",
        "Jangan sunting manual: ubah `build.py` lalu jalankan ulang katalog.",
        "Katalog memuat seluruh isi reference, termasuk style bawaan",
        "`base.docx` yang tidak ditulis di `build.py`.",
        "",
    ]
    lines.extend(
        _markdown_table(
            ("Ringkasan", "Nilai"),
            [
                ("Sumber", f"`{source['path']}`"),
                ("SHA-256", f"`{source['sha256']}`"),
                ("Ukuran", f"{source['bytes']} byte ({source['partCount']} part)"),
                ("Style", str(style_count)),
                ("Numbering", _numbering_summary(numbering)),
                ("Footer", str(len(footers))),
                ("Tema", _theme_summary(theme)),
            ],
        )
    )
    lines.extend(
        [
            "",
            "## Daftar isi",
            "",
            "- [Tema](#tema)",
            "- [Halaman (sectPr)](#halaman-sectpr)",
            "- [Footer](#footer)",
            "- [Style](#style)",
            "- [Numbering](#numbering)",
            "- [Catatan](#catatan)",
            "",
            "## Tema",
            "",
        ]
    )
    if theme:
        theme_rows: list[tuple[str, ...]] = []
        for role in ("major", "minor"):
            font = theme.get(role) or {}
            theme_rows.append(
                (
                    role,
                    _cell(font.get("latin")),
                    _cell(font.get("eastAsia")),
                    _cell(font.get("complexScript")),
                )
            )
        lines.extend(_markdown_table(("Peran", "latin", "eastAsia", "complexScript"), theme_rows))
    else:
        lines.append("Tema tidak tersedia di dalam package.")
    lines.extend(["", "## Halaman (sectPr)", ""])
    if section:
        lines.extend(
            _markdown_table(
                ("Properti", "Nilai"),
                [
                    ("pgSz", _format_attributes(section["pgSz"], PAGE_SIZE_ORDER)),
                    ("pgMar", _format_attributes(section["pgMar"], PAGE_MARGIN_ORDER)),
                    ("titlePg", _cell(section["titlePg"])),
                ],
            )
        )
        lines.extend(["", "Referensi footer:", ""])
        lines.extend(
            _markdown_table(
                ("Tipe", "r:id", "Part"),
                [
                    (
                        _cell(reference["type"]),
                        _cell(reference["relationshipId"]),
                        _cell(reference["part"]),
                    )
                    for reference in section["footerReferences"]
                ],
            )
        )
    else:
        lines.append("Section `w:sectPr` tidak ditemukan.")
    lines.extend(["", "## Footer", ""])
    lines.extend(
        _markdown_table(
            ("Part", "Tipe", "Perataan", "Field"),
            [
                (
                    f"`{footer['part']}`",
                    _cell(footer["type"]),
                    _cell(footer["alignment"]),
                    _cell(footer["fields"]),
                )
                for footer in footers
            ],
        )
    )
    lines.extend(
        [
            "",
            "## Style",
            "",
            "`styleId` diurutkan menaik. Nilai — berarti properti tidak ditulis pada",
            "style tersebut dan dapat diwarisi dari `basedOn`. Ukuran memakai",
            "setengah poin apa adanya (`w:sz`).",
            "",
            "### Identitas dan font",
            "",
        ]
    )
    lines.extend(
        _markdown_table(
            ("styleId", "Nama", "Tipe", "basedOn", "Font", "Ukuran", "Bold", "Italic", "Warna"),
            [
                (
                    _cell(style["styleId"]),
                    _cell(style["name"]),
                    _cell(style["type"]),
                    _cell(style["basedOn"]),
                    _format_font(style["font"]),
                    _cell(style["size"]),
                    _cell(style["bold"]),
                    _cell(style["italic"]),
                    _cell(style["color"]),
                )
                for style in styles
            ],
        )
    )
    lines.extend(["", "### Properti paragraf", ""])
    lines.extend(
        _markdown_table(
            (
                "styleId",
                "Spacing",
                "Ind",
                "jc",
                "keepNext",
                "keepLines",
                "outlineLvl",
                "numPr",
                "Tabs",
            ),
            [
                (
                    _cell(style["styleId"]),
                    _format_attributes(style["spacing"], SPACING_ORDER),
                    _format_attributes(style["ind"], INDENT_ORDER),
                    _cell(style["jc"]),
                    _cell(style["keepNext"]),
                    _cell(style["keepLines"]),
                    _cell(style["outlineLvl"]),
                    _format_num_pr(style["numPr"]),
                    _format_tabs(style["tabs"]),
                )
                for style in styles
            ],
        )
    )
    lines.extend(
        [
            "",
            "## Numbering",
            "",
            "Setiap baris mewakili satu level `w:lvl`; level diurutkan menaik.",
            "",
        ]
    )
    numbering_rows: list[tuple[str, ...]] = []
    for record in numbering:
        for level in record["levels"]:
            numbering_rows.append(
                (
                    _cell(record["abstractNumId"]),
                    _cell(record["numIds"]),
                    _cell(level["level"]),
                    _cell(level["numFmt"]),
                    _quoted(level["lvlText"]),
                    _cell(level["suff"]),
                    _cell(level["pStyle"]),
                    _cell(level["isLgl"]),
                    _format_attributes(level["ind"], INDENT_ORDER),
                    _format_tabs(level["tabs"]),
                )
            )
    lines.extend(
        _markdown_table(
            (
                "abstractNumId",
                "numId",
                "Level",
                "numFmt",
                "lvlText",
                "suff",
                "pStyle",
                "isLgl",
                "Ind",
                "Tabs",
            ),
            numbering_rows,
        )
    )
    lines.extend(
        [
            "",
            "## Catatan",
            "",
            "- Jalankan `python tools/reference/catalog.py` setelah `build.py` atau",
            "  `reference.docx` berubah.",
            "- `python tools/reference/catalog.py --check` keluar 1 bila katalog",
            "  berbeda dari hasil pembacaan `reference.docx` dan 2 bila reference",
            "  tidak ditemukan.",
        ]
    )
    return "\n".join(lines) + "\n"


def render_json(catalog: dict[str, object]) -> str:
    """Render katalog sebagai JSON deterministik."""

    return json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"


def _first_difference(expected: str, actual: bytes) -> str:
    """Cari baris pertama yang berbeda untuk pesan drift yang ringkas."""

    try:
        actual_text = actual.decode("utf-8")
    except UnicodeDecodeError:
        return "isi bukan UTF-8"
    expected_lines = expected.splitlines()
    actual_lines = actual_text.splitlines()
    for number, (left, right) in enumerate(zip(expected_lines, actual_lines, strict=False), 1):
        if left != right:
            return f"baris {number}: {left[:120]!r} != {right[:120]!r}"
    if len(expected_lines) != len(actual_lines):
        return f"jumlah baris {len(expected_lines)} != {len(actual_lines)}"
    return "beda line ending atau byte"


def find_differences(
    catalog: dict[str, object],
    markdown_path: Path,
    json_path: Path,
) -> tuple[str, ...]:
    """Bandingkan katalog di memori dengan berkas yang tersimpan."""

    differences: list[str] = []
    outputs = (
        (markdown_path, render_markdown(catalog)),
        (json_path, render_json(catalog)),
    )
    for path, expected in outputs:
        try:
            actual = path.read_bytes()
        except FileNotFoundError:
            differences.append(f"{path}: berkas tidak ada")
            continue
        if actual != expected.encode("utf-8"):
            differences.append(f"{path}: {_first_difference(expected, actual)}")
    return tuple(differences)


def write_outputs(catalog: dict[str, object], markdown_path: Path, json_path: Path) -> None:
    """Tulis kedua bentuk katalog dengan line ending LF."""

    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(render_markdown(catalog), encoding="utf-8", newline="\n")
    json_path.write_text(render_json(catalog), encoding="utf-8", newline="\n")


def _summary(catalog: dict[str, object]) -> str:
    """Ringkasan jumlah isi katalog untuk keluaran CLI."""

    styles = catalog["styles"]
    numbering = catalog["numbering"]
    footers = catalog["footers"]
    num_count = sum(len(item["numIds"]) for item in numbering)
    level_count = sum(len(item["levels"]) for item in numbering)
    return (
        f"{len(styles)} style, {len(numbering)} abstractNum, {num_count} num, "
        f"{level_count} level, {len(footers)} footer"
    )


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; mengembalikan kode keluar proses."""

    parser = argparse.ArgumentParser(
        description="Hasilkan katalog reference.docx dalam bentuk Markdown dan JSON.",
    )
    parser.add_argument("--reference", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN)
    parser.add_argument("--json", dest="json_path", type=Path, default=DEFAULT_JSON)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Bandingkan hasil di memori dengan berkas yang ada; jangan menulis.",
    )
    arguments = parser.parse_args(argv)

    if not arguments.reference.is_file():
        print(
            f"REF-CATALOG: reference tidak ditemukan: {arguments.reference}",
            file=sys.stderr,
        )
        return 2

    try:
        catalog = build_catalog(arguments.reference)
    except (CatalogError, KeyError) as error:
        print(error, file=sys.stderr)
        return 1

    if arguments.check:
        differences = find_differences(catalog, arguments.markdown, arguments.json_path)
        if differences:
            for difference in differences:
                print(f"BEDA {difference}")
            print("BEDA: katalog tidak mutakhir; jalankan python tools/reference/catalog.py")
            return 1
        print(f"OK: {_summary(catalog)}")
        print(f"OK: {arguments.markdown} dan {arguments.json_path} sama dengan reference")
        return 0

    try:
        write_outputs(catalog, arguments.markdown, arguments.json_path)
    except OSError as error:
        print(f"REF-CATALOG: gagal menulis katalog: {error}", file=sys.stderr)
        return 1
    print(f"katalog: {arguments.markdown}")
    print(f"katalog: {arguments.json_path}")
    print(f"OK: {_summary(catalog)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
