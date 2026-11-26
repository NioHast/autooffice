"""Package pass OMML untuk mengganti math pada shape PPTX akhir."""

import copy
import os
import posixpath
import tempfile
import zipfile
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from typing import Never

from lxml import etree

from ..errors import DECK_RENDER, DeckError
from ..model.ir import DeckIR
from .omml import A14_M, PandocOmml
from .plan import MathShape, math_shapes
from .text import Segment, needs_rewrite

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_NS = "http://www.w3.org/XML/1998/namespace"
PRESENTATION_PART = "ppt/presentation.xml"
PRESENTATION_RELS = "ppt/_rels/presentation.xml.rels"
FIXED_ZIP_TIME = (2000, 1, 1, 0, 0, 0)
ZIP_COMPRESSION_LEVEL = 9


def _a(tag: str) -> str:
    """Tag DrawingML dengan namespace utama."""
    return f"{{{A_NS}}}{tag}"


def _p(tag: str) -> str:
    """Tag PresentationML dengan namespace utama."""
    return f"{{{P_NS}}}{tag}"


def _fail(path: str, message: str) -> Never:
    """Lempar error render untuk kegagalan package pass math."""
    raise DeckError(DECK_RENDER, message, path=path)


def _parse_xml(data: bytes, path: str) -> etree._Element:
    """Parse XML slide atau paket secara aman."""
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        return etree.fromstring(data, parser=parser)
    except etree.LxmlError as error:
        _fail(path, f"XML PPTX tidak valid: {error}")


def _serialize(root: etree._Element) -> bytes:
    """Serialisasi slide secara deterministik."""
    return bytes(
        etree.tostring(
            root,
            xml_declaration=True,
            encoding="UTF-8",
            standalone=True,
        )
    )


def _read_package(path: Path) -> dict[str, bytes]:
    """Baca seluruh part PPTX dari berkas."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            if len(names) != len(set(names)):
                _fail(str(path), "paket PPTX memuat entry ZIP duplikat")
            parts = {name: archive.read(name) for name in names}
    except (OSError, zipfile.BadZipFile) as error:
        _fail(str(path), f"paket PPTX tidak dapat dibaca: {error}")
    if "[Content_Types].xml" not in parts or PRESENTATION_PART not in parts:
        _fail(str(path), "paket PPTX kehilangan part wajib")
    return parts


def _write_package(path: Path, parts: dict[str, bytes]) -> None:
    """Tulis ulang paket dengan urutan dan timestamp tetap."""
    temporary: Path | None = None
    try:
        descriptor, name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
        )
        os.close(descriptor)
        temporary = Path(name)
        with zipfile.ZipFile(
            temporary,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=ZIP_COMPRESSION_LEVEL,
        ) as archive:
            for part in sorted(parts):
                info = zipfile.ZipInfo(part, date_time=FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 0
                info.external_attr = 0
                archive.writestr(info, parts[part])
        os.replace(temporary, path)
        temporary = None
    except OSError as error:
        _fail(str(path), f"paket PPTX tidak dapat ditulis: {error}")
    finally:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)


def _resolve_target(target: str) -> str:
    """Ubah target relationship menjadi nama part di paket."""
    normalized = target.replace("\\", "/")
    if normalized.startswith("/"):
        return normalized.lstrip("/")
    return posixpath.normpath(posixpath.join("ppt", normalized))


def _slide_part_names(parts: dict[str, bytes]) -> tuple[str, ...]:
    """Urutkan nama part slide mengikuti urutan slide di presentation.xml."""
    presentation = _parse_xml(parts[PRESENTATION_PART], PRESENTATION_PART)
    rels = _parse_xml(parts[PRESENTATION_RELS], PRESENTATION_RELS)
    targets = {
        relation.get("Id"): relation.get("Target")
        for relation in rels.findall(f"{{{REL_NS}}}Relationship")
        if relation.get("Id") is not None and relation.get("Target") is not None
    }
    names: list[str] = []
    for slide_id in presentation.findall(f".//{_p('sldId')}"):
        relationship = slide_id.get(f"{{{R_NS}}}id")
        target = targets.get(relationship)
        if target is None:
            _fail(PRESENTATION_PART, f"relationship slide {relationship!r} tidak ditemukan")
        names.append(_resolve_target(target))
    return tuple(names)


def _shape_name(shape: etree._Element) -> str | None:
    """Baca nama shape dari nvSpPr."""
    element = shape.find(f"{_p('nvSpPr')}/{_p('cNvPr')}")
    if element is None:
        return None
    value = element.get("name")
    return value if isinstance(value, str) else None


def _find_shape(root: etree._Element, name: str, path: str) -> etree._Element:
    """Cari tepat satu shape berdasarkan nama."""
    matches = [shape for shape in root.iter(_p("sp")) if _shape_name(shape) == name]
    if len(matches) != 1:
        _fail(path, f"shape {name!r} ditemukan {len(matches)} kali, wajib satu")
    return matches[0]


def _paragraph_text(paragraph: etree._Element) -> str:
    """Gabungkan teks a:t pada satu paragraf."""
    return "".join(element.text or "" for element in paragraph.iter(_a("t")))


def _run_properties(paragraph: etree._Element) -> etree._Element | None:
    """Ambil rPr run pertama, atau turunkan dari endParaRPr."""
    first_run = paragraph.find(_a("r"))
    if first_run is not None:
        properties = first_run.find(_a("rPr"))
        if properties is not None:
            return copy.deepcopy(properties)
    end_properties = paragraph.find(_a("endParaRPr"))
    if end_properties is None:
        return None
    cloned = copy.deepcopy(end_properties)
    cloned.tag = _a("rPr")
    return cloned


def _text_run(text: str, properties: etree._Element | None) -> etree._Element:
    """Bangun run teks dengan rPr prototipe."""
    run = etree.Element(_a("r"))
    if properties is not None:
        run.append(copy.deepcopy(properties))
    content = etree.SubElement(run, _a("t"))
    content.text = text
    if text != text.strip():
        content.set(f"{{{XML_NS}}}space", "preserve")
    return run


def _replace_paragraph(
    paragraph: etree._Element,
    segments: Sequence[Segment],
    converter: PandocOmml,
    *,
    path: str,
) -> None:
    """Ganti isi paragraf dengan run teks dan elemen math."""
    properties = _run_properties(paragraph)
    paragraph_properties = paragraph.find(_a("pPr"))
    end_properties = paragraph.find(_a("endParaRPr"))
    for child in list(paragraph):
        paragraph.remove(child)
    if paragraph_properties is not None:
        paragraph.append(paragraph_properties)
    for segment in segments:
        if segment.kind == "text":
            if segment.value:
                paragraph.append(_text_run(segment.value, properties))
        else:
            paragraph.append(converter.convert(segment.value, segment.kind, path=path))
    if end_properties is not None:
        paragraph.append(end_properties)


def _fill_shape(
    root: etree._Element,
    shape: MathShape,
    converter: PandocOmml,
) -> bool:
    """Ganti paragraf shape yang memuat math dan laporkan apakah berubah."""
    element = _find_shape(root, shape.shape_name, f"slides[{shape.slide_index}]")
    text_body = element.find(_p("txBody"))
    if text_body is None:
        _fail(
            f"slides[{shape.slide_index}]",
            f"shape {shape.shape_name!r} tidak memiliki txBody",
        )
    paragraphs = text_body.findall(_a("p"))
    if len(paragraphs) != len(shape.paragraphs):
        _fail(
            f"slides[{shape.slide_index}]",
            f"shape {shape.shape_name!r} memuat {len(paragraphs)} paragraf, "
            f"wajib {len(shape.paragraphs)}",
        )
    changed = False
    for paragraph, planned in zip(paragraphs, shape.paragraphs, strict=True):
        if paragraph.find(f".//{A14_M}") is not None:
            continue
        if _paragraph_text(paragraph) != planned.text:
            _fail(
                f"slides[{shape.slide_index}]",
                f"teks shape {shape.shape_name!r} tidak sama dengan IR",
            )
        if needs_rewrite(planned.segments, planned.text):
            _replace_paragraph(
                paragraph,
                planned.segments,
                converter,
                path=planned.path,
            )
            changed = True
    return changed


def inject_math(package: Path, deck: DeckIR, converter: PandocOmml) -> None:
    """Ganti math pada shape PPTX dengan elemen OMML hasil Pandoc."""
    shapes = math_shapes(deck)
    if not shapes:
        return
    parts = _read_package(package)
    slide_parts = _slide_part_names(parts)
    grouped: dict[int, list[MathShape]] = {}
    for shape in shapes:
        grouped.setdefault(shape.slide_index, []).append(shape)
    changed = False
    for slide_index in sorted(grouped):
        if slide_index >= len(slide_parts):
            _fail(str(package), f"slide index {slide_index} tidak ada di paket")
        part_name = slide_parts[slide_index]
        if part_name not in parts:
            _fail(str(package), f"part slide {part_name!r} tidak ada di paket")
        root = _parse_xml(parts[part_name], part_name)
        slide_changed = False
        for shape in grouped[slide_index]:
            slide_changed = _fill_shape(root, shape, converter) or slide_changed
        if slide_changed:
            parts[part_name] = _serialize(root)
            changed = True
    if changed:
        _write_package(package, parts)


__all__ = ["inject_math"]
