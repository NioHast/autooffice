#!/usr/bin/env python3
"""Pembanding dua DOCX untuk parity harness.

Alat membaca ``word/document.xml``, footer yang dirujuk dari paket DOCX, serta
part metadata ``docProps/custom.xml``, ``docProps/core.xml``, dan
``docProps/app.xml``. Paragraf, section, tabel, jumlah paragraf/tabel/caption,
dan nilai properti metadata kemudian dibandingkan. Nilai yang tidak bermakna
untuk parity dinormalkan sebelum dibandingkan: ``rId``, ``rsid``, timestamp,
cache field, dan urutan atribut.

``dcterms:created`` dan ``dcterms:modified`` dibandingkan apa adanya, tanpa
normalisasi timestamp. Pipeline menetapkan ``SOURCE_DATE_EPOCH`` sehingga
keduanya stabil, tetapi dua build di luar pipeline tersebut dapat menghasilkan
nilai berbeda.

Pemakaian:
    python tools/parity/compare_docx.py OLD NEW [--json PATH]

Kode keluar 0 bila dokumen identik, 1 bila ada beda, dan 2 bila terjadi error.
Alat hanya memakai modul standar dan ``lxml``.
"""

import argparse
import hashlib
import json
import posixpath
import re
import sys
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"

DOCUMENT_PART = "word/document.xml"
DOCUMENT_RELS_PART = "word/_rels/document.xml.rels"

CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
CORE_PROPERTIES_PART = "docProps/core.xml"
APP_PROPERTIES_PART = "docProps/app.xml"
METADATA_PARTS = (CUSTOM_PROPERTIES_PART, CORE_PROPERTIES_PART, APP_PROPERTIES_PART)

CORE_PROPERTIES_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"
CORE_NAMESPACE_PREFIXES = {
    CORE_PROPERTIES_NS: "cp",
    DC_NS: "dc",
    DCTERMS_NS: "dcterms",
}

# Statistik turunan isi dokumen tidak dibandingkan sebagai metadata: nilainya
# sudah tercermin pada bagian document dan dapat berubah karena cara aplikasi
# menghitung, bukan karena isi dokumen berbeda.
APP_DERIVED_PROPERTIES = frozenset(
    {
        "Characters",
        "CharactersWithSpaces",
        "HeadingPairs",
        "Lines",
        "Pages",
        "Paragraphs",
        "TitlesOfParts",
        "Words",
    }
)

# Waktu edit bukan statistik turunan isi; ia diabaikan agar durasi sesi
# penyuntingan tidak menjadi noise parity.
APP_EDIT_TIME_PROPERTIES = frozenset({"TotalTime"})
APP_IGNORED_PROPERTIES = APP_DERIVED_PROPERTIES | APP_EDIT_TIME_PROPERTIES

W_BODY = W + "body"
W_PPR = W + "pPr"
W_PSTYLE = W + "pStyle"
W_JC = W + "jc"
W_SPACING = W + "spacing"
W_IND = W + "ind"
W_TR = W + "tr"
W_TC = W + "tc"
W_TBLPR = W + "tblPr"
W_TBLBORDERS = W + "tblBorders"
W_TBLCELLMAR = W + "tblCellMar"
W_TCPR = W + "tcPr"
W_TCMAR = W + "tcMar"
W_PGSZ = W + "pgSz"
W_PGMAR = W + "pgMar"
W_PGNUMTYPE = W + "pgNumType"
W_TITLEPG = W + "titlePg"
W_FOOTER_REFERENCE = W + "footerReference"
W_VAL = W + "val"
W_TYPE = W + "type"
W_INSTR = W + "instr"
W_FLDCHARTYPE = W + "fldCharType"
R_ID = R + "id"

CATEGORIES = ("paragraphs", "sections", "tables", "counts", "metadata")
PARAGRAPH_FIELDS = ("style", "text", "jc", "spacing", "ind", "fields")
SECTION_FIELDS = ("pgSz", "pgMar", "pgNumType", "titlePg", "footerReference")
TABLE_FIELDS = ("borders", "cellMargins", "cellMarginsByCell")
COUNT_FIELDS = ("paragraphs", "sections", "tables", "captions")
CAPTION_STYLES = frozenset({"caption", "tablecaption", "imagecaption"})

_STYLE_SEPARATOR_RE = re.compile(r"[\s_\-]+")
_TIMESTAMP_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?"
)


class CompareError(Exception):
    """Input bukan DOCX yang dapat dibaca."""


@dataclass(frozen=True)
class _Relationship:
    rel_type: str
    target: str
    mode: str


@dataclass(frozen=True)
class _MetadataPart:
    values: dict[str, str]
    order: tuple[str, ...]
    pids: dict[str, str]


@dataclass(frozen=True)
class _Docx:
    document: etree._Element
    footer_digests: dict[str, str]
    metadata: dict[str, _MetadataPart]


@dataclass
class _FieldState:
    parts: list[str]
    in_result: bool = False


def _local_name(tag: object) -> str:
    """Kembalikan nama lokal dari Clark-notation atau ``prefix:local``."""

    if not isinstance(tag, str):
        return ""
    if tag.startswith("{"):
        return tag.rsplit("}", 1)[-1]
    return tag.rsplit(":", 1)[-1]


def _attribute_key(name: str) -> str:
    """Kembalikan kunci atribut yang stabil dan dapat diserialkan ke JSON."""

    if not name.startswith("{"):
        return name
    namespace, _, local = name[1:].partition("}")
    if namespace == W_NS:
        return local
    if namespace == R_NS:
        return f"r:{local}"
    return name


def _attributes(element: etree._Element | None) -> dict[str, str] | None:
    """Baca atribut sebagai dict terurut; drop nilai yang tidak bermakna."""

    if element is None:
        return None
    values: dict[str, str] = {}
    for raw_name, value in element.attrib.items():
        key = _attribute_key(raw_name)
        if key.casefold().startswith("rsid"):
            continue
        if raw_name.startswith(R):
            values[key] = "<rId>"
        elif _TIMESTAMP_RE.fullmatch(value.strip()):
            values[key] = "<timestamp>"
        else:
            values[key] = value
    return dict(sorted(values.items()))


def _child_attributes(element: etree._Element | None) -> dict[str, dict[str, str]] | None:
    """Baca atribut setiap child langsung sebagai mapping nama lokal."""

    if element is None:
        return None
    values: dict[str, dict[str, str]] = {}
    for child in element:
        if not isinstance(child.tag, str):
            continue
        values[_local_name(child.tag)] = _attributes(child) or {}
    return dict(sorted(values.items())) or None


def _normalize_instruction(value: str | None) -> str:
    """Rapatkan whitespace instruksi field tanpa mengubah isinya."""

    return " ".join((value or "").split())


def _normalize_style(style: str | None) -> str:
    """Normalisasi style ID seperti normalisasi nama style OOXML."""

    if not style:
        return ""
    return _STYLE_SEPARATOR_RE.sub("", style).casefold()


def _is_caption_style(style: str | None) -> bool:
    return _normalize_style(style) in CAPTION_STYLES


def _field_content(element: etree._Element) -> tuple[str, list[str]]:
    """Kumpulkan teks di luar cache field dan instruksi field berurutan."""

    text_parts: list[str] = []
    instructions: list[str] = []
    stack: list[_FieldState] = []

    def visit(node: etree._Element) -> None:
        for child in node:
            if not isinstance(child.tag, str):
                continue
            tag = _local_name(child.tag)
            if tag == "fldChar":
                kind = child.get(W_FLDCHARTYPE)
                if kind == "begin":
                    stack.append(_FieldState(parts=[]))
                elif kind == "separate" and stack:
                    stack[-1].in_result = True
                elif kind == "end" and stack:
                    state = stack.pop()
                    if not any(item.in_result for item in stack):
                        instructions.append(_normalize_instruction("".join(state.parts)))
                continue
            cached = any(item.in_result for item in stack)
            if tag == "fldSimple":
                if not cached:
                    instructions.append(_normalize_instruction(child.get(W_INSTR)))
                continue
            if cached:
                visit(child)
                continue
            if tag == "instrText":
                if stack:
                    stack[-1].parts.append(child.text or "")
                continue
            if tag == "t":
                text_parts.append(child.text or "")
                continue
            if tag == "tab":
                text_parts.append("\t")
                continue
            if tag in ("br", "cr"):
                text_parts.append("\n")
                continue
            visit(child)

    visit(element)
    return "".join(text_parts), instructions


def _canonical(element: etree._Element, stack: list[bool]) -> Any:
    """Serialisasi kanonis yang mengabaikan field cache, rsid, dan urutan atribut."""

    tag = _local_name(element.tag)
    if tag == "fldChar":
        kind = element.get(W_FLDCHARTYPE)
        if kind == "begin":
            stack.append(False)
        elif kind == "separate" and stack:
            stack[-1] = True
        elif kind == "end" and stack:
            stack.pop()
        return None
    if tag in ("fldSimple", "instrText"):
        return None
    if any(stack):
        for child in element:
            _canonical(child, stack)
        return None
    if tag == "t":
        return ("t", element.text or "")
    if tag in ("tab", "br", "cr"):
        return (tag,)
    attributes = _attributes(element) or {}
    children = []
    for child in element:
        if not isinstance(child.tag, str):
            continue
        value = _canonical(child, stack)
        if value is not None:
            children.append(value)
    return (tag, tuple(attributes.items()), tuple(children))


def _footer_digest(root: etree._Element) -> str:
    """Hash isi footer setelah normalisasi, bukan nama part atau rId-nya."""

    _, instructions = _field_content(root)
    payload = json.dumps(
        [_canonical(root, []), sorted(instructions)],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _read_part(archive: zipfile.ZipFile, path: Path, name: str) -> bytes:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise CompareError(f"{path}: bagian {name} tidak ditemukan") from exc
    if info.flag_bits & 0x1:
        raise CompareError(f"{path}: bagian {name} terenkripsi")
    try:
        return archive.read(info)
    except (zipfile.BadZipFile, OSError, RuntimeError, zlib.error) as exc:
        raise CompareError(f"{path}: bagian {name} tidak dapat dibaca: {exc}") from exc


def _read_xml(archive: zipfile.ZipFile, path: Path, name: str) -> etree._Element:
    data = _read_part(archive, path, name)
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        recover=False,
    )
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError as exc:
        raise CompareError(f"{path}: XML rusak pada {name}: {exc}") from exc


def _read_relationships(archive: zipfile.ZipFile, path: Path) -> dict[str, _Relationship]:
    if DOCUMENT_RELS_PART not in archive.namelist():
        return {}
    root = _read_xml(archive, path, DOCUMENT_RELS_PART)
    relationships: dict[str, _Relationship] = {}
    for element in root:
        if _local_name(element.tag) != "Relationship":
            continue
        rel_id = element.get("Id")
        if not rel_id:
            continue
        relationships[rel_id] = _Relationship(
            rel_type=element.get("Type") or "",
            target=element.get("Target") or "",
            mode=element.get("TargetMode") or "Internal",
        )
    return relationships


def _footer_reference_ids(document: etree._Element, path: Path) -> set[str]:
    rel_ids: set[str] = set()
    for reference in document.iter(W_FOOTER_REFERENCE):
        rel_id = reference.get(R_ID)
        if not rel_id:
            raise CompareError(f"{path}: footerReference tanpa r:id")
        rel_ids.add(rel_id)
    return rel_ids


def _resolve_part(target: str) -> str:
    normalized = target.replace("\\", "/")
    if normalized.startswith("/"):
        part = posixpath.normpath(normalized.lstrip("/"))
    else:
        part = posixpath.normpath(posixpath.join(posixpath.dirname(DOCUMENT_PART), normalized))
    if part == ".." or part.startswith("../"):
        raise CompareError(f"target relationship keluar dari paket: {target!r}")
    return part


def _text_value(element: etree._Element) -> str:
    """Gabungkan potongan teks elemen menjadi satu nilai tanpa spasi tepi."""

    return "\n".join(part.strip() for part in element.itertext() if part.strip())


def _core_property_name(element: etree._Element) -> str:
    """Nama properti core dengan prefiks namespace yang stabil."""

    name = etree.QName(element)
    prefix = CORE_NAMESPACE_PREFIXES.get(name.namespace or "")
    if prefix is None:
        return name.localname
    return f"{prefix}:{name.localname}"


def _metadata_part(part_name: str, root: etree._Element) -> _MetadataPart:
    """Nilai properti satu part metadata, kunci per nama."""

    values: dict[str, str] = {}
    order: list[str] = []
    pids: dict[str, str] = {}
    for element in root:
        if not isinstance(element.tag, str):
            continue
        if part_name == CUSTOM_PROPERTIES_PART:
            name = element.get("name") or _local_name(element.tag)
            pid = element.get("pid")
        elif part_name == CORE_PROPERTIES_PART:
            # Timestamp core dibandingkan mentah: stabil di dalam pipeline yang
            # menetapkan SOURCE_DATE_EPOCH, tetapi tidak di luar pipeline itu.
            name = _core_property_name(element)
            pid = None
        else:
            name = _local_name(element.tag)
            pid = None
            if name in APP_IGNORED_PROPERTIES:
                continue
        value = _text_value(element)
        if not value:
            continue
        if name not in values:
            order.append(name)
        values[name] = value
        if pid:
            pids[name] = pid
    return _MetadataPart(values=values, order=tuple(order), pids=pids)


def _metadata_snapshot(archive: zipfile.ZipFile, path: Path) -> dict[str, _MetadataPart]:
    """Baca part metadata yang ada tanpa mewajibkan ketiganya hadir."""

    names = set(archive.namelist())
    return {
        part: _metadata_part(part, _read_xml(archive, path, part))
        for part in METADATA_PARTS
        if part in names
    }


def _metadata_position(part: _MetadataPart | None, name: str) -> int | None:
    """Posisi properti dalam part, atau ``None`` bila tidak hadir."""

    if part is None or name not in part.order:
        return None
    return part.order.index(name)


def _metadata_pid(part: _MetadataPart | None, name: str) -> str | None:
    """``pid`` properti custom, atau ``None`` bila tidak hadir."""

    if part is None:
        return None
    return part.pids.get(name)


def _compare_metadata(
    old: dict[str, _MetadataPart],
    new: dict[str, _MetadataPart],
) -> list[dict[str, Any]]:
    """Bandingkan nilai properti per nama, bukan byte XML mentah."""

    differences: list[dict[str, Any]] = []
    for part_name in METADATA_PARTS:
        old_part = old.get(part_name)
        new_part = new.get(part_name)
        old_values = old_part.values if old_part is not None else {}
        new_values = new_part.values if new_part is not None else {}
        for name in sorted(old_values.keys() | new_values.keys()):
            old_value = old_values.get(name)
            new_value = new_values.get(name)
            if old_value == new_value:
                continue
            difference: dict[str, Any] = {
                "part": part_name,
                "property": name,
                "old": old_value,
                "new": new_value,
            }
            if part_name == CUSTOM_PROPERTIES_PART:
                difference["old_pid"] = _metadata_pid(old_part, name)
                difference["new_pid"] = _metadata_pid(new_part, name)
                difference["old_position"] = _metadata_position(old_part, name)
                difference["new_position"] = _metadata_position(new_part, name)
            differences.append(difference)
    return differences


def _load_docx(path: Path) -> _Docx:
    try:
        with zipfile.ZipFile(path) as archive:
            document = _read_xml(archive, path, DOCUMENT_PART)
            metadata = _metadata_snapshot(archive, path)
            relationships = _read_relationships(archive, path)
            footer_digests: dict[str, str] = {}
            for rel_id in sorted(_footer_reference_ids(document, path)):
                relationship = relationships.get(rel_id)
                if relationship is None:
                    raise CompareError(f"{path}: relationship {rel_id} tidak ditemukan")
                if relationship.mode != "Internal":
                    raise CompareError(f"{path}: footer {rel_id} bukan internal")
                if not relationship.rel_type.endswith("/footer"):
                    raise CompareError(f"{path}: relationship {rel_id} bukan footer")
                part = _resolve_part(relationship.target)
                footer = _read_xml(archive, path, part)
                footer_digests[rel_id] = _footer_digest(footer)
    except CompareError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, zlib.error) as exc:
        raise CompareError(f"{path}: tidak dapat membaca DOCX: {exc}") from exc
    return _Docx(document=document, footer_digests=footer_digests, metadata=metadata)


def _walk(
    element: etree._Element,
    path: str,
    targets: frozenset[str],
) -> Iterator[tuple[etree._Element, str]]:
    counts: dict[str, int] = {}
    for child in element:
        if not isinstance(child.tag, str):
            continue
        name = _local_name(child.tag)
        index = counts.get(name, 0)
        counts[name] = index + 1
        child_path = f"{path}/{name}[{index}]"
        if name in targets:
            yield child, child_path
        yield from _walk(child, child_path, targets)


def _paragraph_snapshot(paragraph: etree._Element) -> dict[str, Any]:
    ppr = paragraph.find(W_PPR)
    style = None
    jc = None
    spacing = None
    ind = None
    if ppr is not None:
        pstyle = ppr.find(W_PSTYLE)
        if pstyle is not None:
            style = pstyle.get(W_VAL)
        jc = _attributes(ppr.find(W_JC))
        spacing = _attributes(ppr.find(W_SPACING))
        ind = _attributes(ppr.find(W_IND))
    text, instructions = _field_content(paragraph)
    return {
        "style": style,
        "text": text,
        "jc": jc,
        "spacing": spacing,
        "ind": ind,
        "fields": instructions,
    }


def _section_snapshot(section: etree._Element, doc: _Docx) -> dict[str, Any]:
    footer_references = []
    for child in section:
        if not isinstance(child.tag, str) or child.tag != W_FOOTER_REFERENCE:
            continue
        rel_id = child.get(R_ID)
        digest = doc.footer_digests.get(rel_id or "")
        if digest is None:
            raise CompareError(f"footer reference {rel_id!r} tidak memiliki digest")
        footer_references.append(
            {
                "type": child.get(W_TYPE) or "default",
                "digest": digest,
            }
        )
    footer_references.sort(key=lambda item: (item["type"], item["digest"]))
    return {
        "pgSz": _attributes(section.find(W_PGSZ)),
        "pgMar": _attributes(section.find(W_PGMAR)),
        "pgNumType": _attributes(section.find(W_PGNUMTYPE)),
        "titlePg": _attributes(section.find(W_TITLEPG)),
        "footerReference": footer_references,
    }


def _table_snapshot(table: etree._Element) -> dict[str, Any]:
    tbl_pr = table.find(W_TBLPR)
    borders = None
    cell_margins = None
    if tbl_pr is not None:
        borders = _child_attributes(tbl_pr.find(W_TBLBORDERS))
        cell_margins = _child_attributes(tbl_pr.find(W_TBLCELLMAR))
    rows: list[list[dict[str, dict[str, str]] | None]] = []
    for row in table.findall(W_TR):
        cells: list[dict[str, dict[str, str]] | None] = []
        for cell in row.findall(W_TC):
            tc_pr = cell.find(W_TCPR)
            margin = tc_pr.find(W_TCMAR) if tc_pr is not None else None
            cells.append(_child_attributes(margin))
        rows.append(cells)
    return {
        "borders": borders,
        "cellMargins": cell_margins,
        "cellMarginsByCell": rows,
    }


def _document_snapshot(doc: _Docx) -> dict[str, Any]:
    body = doc.document.find(W_BODY)
    if body is None:
        raise CompareError("word/document.xml tidak memiliki w:body")
    targets = frozenset({"p", "tbl", "sectPr"})
    paragraphs: list[tuple[str, dict[str, Any]]] = []
    sections: list[tuple[str, dict[str, Any]]] = []
    tables: list[tuple[str, dict[str, Any]]] = []
    for element, path in _walk(body, "body", targets):
        name = _local_name(element.tag)
        if name == "p":
            paragraphs.append((path, _paragraph_snapshot(element)))
        elif name == "tbl":
            tables.append((path, _table_snapshot(element)))
        elif name == "sectPr":
            sections.append((path, _section_snapshot(element, doc)))
    counts = {
        "paragraphs": len(paragraphs),
        "sections": len(sections),
        "tables": len(tables),
        "captions": sum(1 for _, snapshot in paragraphs if _is_caption_style(snapshot["style"])),
    }
    return {
        "paragraphs": paragraphs,
        "sections": sections,
        "tables": tables,
        "counts": counts,
    }


def _compare_sequence(
    old: list[tuple[str, dict[str, Any]]],
    new: list[tuple[str, dict[str, Any]]],
    fields: tuple[str, ...],
) -> list[dict[str, Any]]:
    differences: list[dict[str, Any]] = []
    for index, ((old_path, old_item), (new_path, new_item)) in enumerate(
        zip(old, new, strict=False)
    ):
        for field_name in fields:
            if old_item[field_name] == new_item[field_name]:
                continue
            differences.append(
                {
                    "index": index,
                    "old_path": old_path,
                    "new_path": new_path,
                    "field": field_name,
                    "old": old_item[field_name],
                    "new": new_item[field_name],
                }
            )
    return differences


def compare(old_path: Path, new_path: Path) -> dict[str, Any]:
    """Bandingkan dua DOCX dan kembalikan laporan terstruktur."""

    old_docx = _load_docx(old_path)
    new_docx = _load_docx(new_path)
    old = _document_snapshot(old_docx)
    new = _document_snapshot(new_docx)
    differences = {
        "paragraphs": _compare_sequence(old["paragraphs"], new["paragraphs"], PARAGRAPH_FIELDS),
        "sections": _compare_sequence(old["sections"], new["sections"], SECTION_FIELDS),
        "tables": _compare_sequence(old["tables"], new["tables"], TABLE_FIELDS),
        "counts": [],
        "metadata": _compare_metadata(old_docx.metadata, new_docx.metadata),
    }
    for field_name in COUNT_FIELDS:
        if old["counts"][field_name] == new["counts"][field_name]:
            continue
        differences["counts"].append(
            {
                "category": field_name,
                "old": old["counts"][field_name],
                "new": new["counts"][field_name],
            }
        )
    difference_counts = {category: len(differences[category]) for category in CATEGORIES}
    total = sum(difference_counts.values())
    return {
        "old": str(old_path),
        "new": str(new_path),
        "identical": total == 0,
        "differences": differences,
        "summary": {
            "differences": difference_counts,
            "total": total,
            "counts": {"old": old["counts"], "new": new["counts"]},
        },
    }


def _print_report(report: dict[str, Any]) -> None:
    summary = report["summary"]
    if report["identical"]:
        print("identik")
        return
    counts = summary["differences"]
    detail = ", ".join(f"{category}={counts[category]}" for category in CATEGORIES)
    print(f"beda: {summary['total']} ({detail})")
    for category in CATEGORIES:
        for item in report["differences"][category]:
            if category == "counts":
                print(f"{item['category']}: {item['old']} -> {item['new']}")
            elif category == "metadata":
                print(
                    f"metadata {item['part']} {item['property']}: "
                    f"{item['old']!r} -> {item['new']!r}"
                )
            else:
                print(
                    f"{category}[{item['index']}] {item['field']}: "
                    f"{item['old']!r} -> {item['new']!r}"
                )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Bandingkan dua DOCX dan laporkan beda struktur.",
    )
    parser.add_argument("old", metavar="OLD", help="path DOCX lama")
    parser.add_argument("new", metavar="NEW", help="path DOCX baru")
    parser.add_argument(
        "--json",
        dest="json_path",
        metavar="PATH",
        help="tulis laporan lengkap ke PATH",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Jalankan pembanding dan kembalikan kode keluar 0, 1, atau 2."""

    args = _build_parser().parse_args(argv)
    try:
        report = compare(Path(args.old), Path(args.new))
    except CompareError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json_path:
        try:
            Path(args.json_path).write_text(
                json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        except OSError as exc:
            print(f"error: tidak dapat menulis {args.json_path}: {exc}", file=sys.stderr)
            return 2
    _print_report(report)
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
