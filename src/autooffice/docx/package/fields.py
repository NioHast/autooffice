"""Parser, scanner, dan builder field WordprocessingML.

Field dipakai untuk TOC native, ``PAGEREF``, ``SEQ``, dan nomor halaman.
Modul ini adalah satu-satunya parser ``w:fldChar``/``w:fldSimple`` dan satu-
satunya scanner marker field untuk modul DOCX serta stage. Stage TOC memakai
:func:`insert_toc`; stage halaman memakai :func:`insert_field` untuk field
``PAGE`` di part header/footer.

Field kompleks selalu ditulis lengkap: ``begin`` -> ``instrText`` ->
``separate`` -> hasil -> ``end``. Word/LibreOffice yang mengisi hasil;
pipeline tidak menulis cache nomor halaman palsu. ``w:dirty="true"`` hanya
ditulis bila pemanggil memintanya secara eksplisit; field TOC dan nomor
halaman tidak memakainya.

Referensi: https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.wordprocessing?view=openxml-3.0.1
"""

import hashlib
import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from enum import Enum

from lxml import etree

from ..errors import DocgenError
from .names import (
    W_DEL,
    W_DELTEXT,
    W_DRAWING,
    W_FLDCHAR,
    W_FLDCHARTYPE,
    W_FLDSIMPLE,
    W_INSTR,
    W_INSTRTEXT,
    W_MOVEFROM,
    W_OBJECT,
    W_P,
    W_PICT,
    W_PPR,
    W_PSTYLE,
    W_R,
    W_RPR,
    W_SDT,
    W_SDT_CONTENT,
    W_SECTPR,
    W_T,
    W_TAB,
    W_TBL,
    W_TXBXCONTENT,
    W,
)
from .package import DOCUMENT_PART, DocumentPackage
from .paragraphs import (
    ParagraphError,
    document_body,
    make_empty_paragraph,
    paragraph_style_id,
    paragraph_text,
)
from .runs import append_text_run, build_run, make_run
from .xml import iter_runs, qn

SETTINGS_PART = "word/settings.xml"

_TOC_GALLERY = "Table of Contents"
_FIELD_KIND_RE = re.compile(r"^\s*([A-Za-z]+)")
FIELD_NAME_RE = re.compile(r"\s*([A-Za-z]+)")
EXEMPT_FIELDS = frozenset({"TOC", "PAGEREF", "SEQ"})

_RANGE_SKIP_TAGS = frozenset(
    {
        W_PPR,
        W_P,
        W_TXBXCONTENT,
        W_DRAWING,
        W_PICT,
        W_OBJECT,
        W_INSTRTEXT,
        W_FLDCHAR,
        W_DEL,
        W_MOVEFROM,
        W_DELTEXT,
    }
)


class FieldError(DocgenError):
    """Field tidak lengkap, instruksi tidak valid, atau konflik field."""

    default_code = "FIELD"


class FieldKind(Enum):
    """Jenis field yang dikenal pipeline."""

    TOC = "TOC"
    PAGEREF = "PAGEREF"
    SEQ = "SEQ"
    TC = "TC"
    PAGE = "PAGE"
    NUMPAGES = "NUMPAGES"
    OTHER = "OTHER"


class FieldMarkerKind(Enum):
    """Jenis elemen yang membentuk field kompleks atau sederhana."""

    BEGIN = "begin"
    SEPARATE = "separate"
    END = "end"
    INSTRUCTION = "instrText"
    SIMPLE = "simple"


@dataclass(frozen=True)
class Field:
    """Satu field kompleks atau ``w:fldSimple``."""

    kind: FieldKind
    instruction: str
    paragraph: etree._Element
    begin: etree._Element
    separate: etree._Element | None
    end: etree._Element
    nested: tuple[Field, ...] = ()


@dataclass(frozen=True, slots=True)
class FieldScan:
    """Hasil pemindaian field toleran beserta jumlah field malformed."""

    fields: tuple[Field, ...]
    malformed: int = 0


@dataclass(frozen=True, slots=True)
class FieldPosition:
    """Posisi penulisan field kompleks.

    ``paragraph`` menerima run ``begin``, ``instrText``, ``separate``, dan
    hasil. ``before`` membatasi penyisipan run awal pada child langsung
    paragraf tersebut; ``None`` berarti run ditambahkan di akhir paragraf.
    ``end_paragraph`` memisahkan run ``end`` ke paragraf lain sehingga field
    dapat membentang dua paragraf seperti TOC. ``rpr`` disalin ke setiap run
    field.
    """

    paragraph: etree._Element
    before: etree._Element | None = None
    end_paragraph: etree._Element | None = None
    rpr: etree._Element | None = None


@dataclass
class _Builder:
    begin: etree._Element
    paragraph: etree._Element
    instruction: list[str] = dataclass_field(default_factory=list)
    separate: etree._Element | None = None
    nested: list[Field] = dataclass_field(default_factory=list)
    invalid: bool = False


def _nearest_paragraph(element: etree._Element) -> etree._Element:
    node: etree._Element | None = element
    while node is not None:
        if node.tag == W_P:
            return node
        node = node.getparent()
    raise FieldError("Field tidak berada di dalam w:p")


def _nearest_sdt(element: etree._Element) -> etree._Element | None:
    node: etree._Element | None = element
    while node is not None:
        if node.tag == W_SDT:
            return node
        node = node.getparent()
    return None


def field_kind(instruction: str) -> FieldKind:
    """Klasifikasi instruksi field berdasarkan token pertama."""

    match = _FIELD_KIND_RE.match(instruction or "")
    if match is None:
        return FieldKind.OTHER
    token = match.group(1).upper()
    for kind in FieldKind:
        if kind is not FieldKind.OTHER and kind.value == token:
            return kind
    return FieldKind.OTHER


def field_instruction(field: Field) -> str:
    """Instruksi field tanpa spasi pinggir berlebih."""

    return " ".join((field.instruction or "").split())


def field_marker_kind(element: etree._Element) -> FieldMarkerKind | None:
    """Klasifikasi satu elemen marker field, atau ``None`` bila bukan marker."""

    tag = element.tag
    if tag == W_FLDCHAR:
        field_type = (element.get(W_FLDCHARTYPE) or "").casefold()
        if field_type == "begin":
            return FieldMarkerKind.BEGIN
        if field_type == "separate":
            return FieldMarkerKind.SEPARATE
        if field_type == "end":
            return FieldMarkerKind.END
        return None
    if tag == W_INSTRTEXT:
        return FieldMarkerKind.INSTRUCTION
    if tag == W_FLDSIMPLE:
        return FieldMarkerKind.SIMPLE
    return None


def iter_field_markers(paragraph: etree._Element) -> Iterator[etree._Element]:
    """Iterasi ``w:fldChar``/``w:instrText``/``w:fldSimple`` berurutan.

    Paragraf bersarang dan text box tidak dianggap bagian field paragraf ini.
    """

    def walk(element: etree._Element) -> Iterator[etree._Element]:
        for child in element:
            tag = child.tag
            if not isinstance(tag, str):
                continue
            if tag in (W_P, W_TXBXCONTENT):
                continue
            if tag in (W_FLDCHAR, W_INSTRTEXT, W_FLDSIMPLE):
                yield child
            yield from walk(child)

    yield from walk(paragraph)


def iter_field_instructions(paragraph: etree._Element) -> Iterator[str]:
    """Hasilkan instruksi field lengkap, termasuk yang terpecah antar-run."""

    stack: list[list[str]] = []
    for marker in iter_field_markers(paragraph):
        kind = field_marker_kind(marker)
        if kind is FieldMarkerKind.BEGIN:
            stack.append([])
        elif kind is FieldMarkerKind.END and stack:
            yield "".join(stack.pop())
        elif kind is FieldMarkerKind.INSTRUCTION:
            if stack:
                stack[-1].append(marker.text or "")
        elif kind is FieldMarkerKind.SIMPLE:
            yield marker.get(W_INSTR) or ""

    # Field yang tidak ditutup tetap dianggap milik paragraf ini.
    for parts in stack:
        yield "".join(parts)


def field_name(instruction: str) -> str | None:
    """Nama field dari kata pertama instruksi (huruf besar)."""

    match = FIELD_NAME_RE.match(instruction)
    return match.group(1).upper() if match else None


def is_list_toc_instruction(instruction: str) -> bool:
    r"""True bila instruksi ``TOC`` memakai switch ``\c`` (daftar tabel/gambar).

    Switch di dalam tanda kutip, misalnya caption ``"Tabel \c"``, bukan
    switch. Bentuk tanpa spasi seperti ``\c"Tabel"`` tetap dikenali.
    """

    return any(name == "c" for name, _value in _iter_field_switches(instruction))


def _read_quoted(text: str, start: int) -> tuple[int, str]:
    """Baca token kutip Word mulai ``start``; kembalikan indeks akhir dan isi."""

    parts: list[str] = []
    index = start + 1
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] in ('"', "\\"):
            parts.append(text[index + 1])
            index += 2
            continue
        if char == '"':
            return index + 1, "".join(parts)
        parts.append(char)
        index += 1
    return index, "".join(parts)


def _iter_field_switches(instruction: str) -> Iterator[tuple[str, str | None]]:
    """Hasilkan ``(nama, nilai)`` untuk setiap switch field di luar kutipan."""

    text = instruction or ""
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            index, _quoted = _read_quoted(text, index)
            continue
        if char != "\\":
            index += 1
            continue
        name_start = index + 1
        name_end = name_start
        while name_end < len(text) and text[name_end].isalpha():
            name_end += 1
        name = text[name_start:name_end]
        if not name:
            index += 1
            continue
        value_start = name_end
        while value_start < len(text) and text[value_start].isspace():
            value_start += 1
        value: str | None = None
        if value_start < len(text) and text[value_start] == '"':
            next_index, value = _read_quoted(text, value_start)
        else:
            next_index = value_start
            while (
                next_index < len(text)
                and not text[next_index].isspace()
                and text[next_index] != "\\"
            ):
                next_index += 1
            if next_index > value_start:
                value = text[value_start:next_index]
        yield name.casefold(), value
        index = next_index if next_index > index else index + 1


def _toc_caption_label(instruction: str) -> str | None:
    r"""Nilai switch ``\c`` pada instruksi TOC, atau ``None``."""

    for name, value in _iter_field_switches(instruction):
        if name == "c":
            return value
    return None


def _normalize_caption(caption: object) -> str:
    """Validasi caption TOC dan rapatkan spasi pinggir maupun internal."""

    if not isinstance(caption, str):
        raise FieldError("Caption TOC harus berupa teks")
    normalized = " ".join(caption.split())
    if not normalized:
        raise FieldError("Caption TOC tidak boleh kosong")
    return normalized


def _caption_key(caption: str) -> str:
    """Kunci perbandingan caption: spasi dirapatkan dan casefold."""

    return " ".join(caption.split()).casefold()


def has_field(paragraph: etree._Element) -> bool:
    """True bila paragraf memuat field kompleks atau sederhana."""

    return any(field_marker_kind(element) is not None for element in paragraph.iter())


def has_exempt_field(
    paragraph: etree._Element,
    exempt: Iterable[str] = EXEMPT_FIELDS,
) -> bool:
    """True bila paragraf memuat field yang membuat layout dikecualikan."""

    names = {name.upper() for name in exempt}
    return any(
        field_name(instruction) in names for instruction in iter_field_instructions(paragraph)
    )


def _ancestor(element: etree._Element, tag: str) -> bool:
    parent = element.getparent()
    while parent is not None:
        if parent.tag == tag:
            return True
        if parent.tag == W_P:
            return False
        parent = parent.getparent()
    return False


def _paragraph_of(element: etree._Element) -> etree._Element | None:
    parent = element.getparent()
    while parent is not None:
        if parent.tag == W_P:
            return parent
        parent = parent.getparent()
    return None


def iter_field_runs(paragraph: etree._Element) -> Iterator[etree._Element]:
    """Iterasi run yang menjadi bagian field (begin sampai end).

    Run hasil field ikut dianggap run field. Ini penting agar
    ``w:fldSimple`` dan field kompleks tidak kehilangan bold langsung.
    """

    depth = 0
    simple_runs: set[int] = set()
    for run in iter_runs(paragraph):
        if _ancestor(run, W_FLDSIMPLE):
            simple_runs.add(id(run))

    for run in iter_runs(paragraph):
        markers = list(run.iter(W_FLDCHAR))
        instr = run.find(f".//{W_INSTRTEXT}")
        if depth > 0 or id(run) in simple_runs or markers or instr is not None:
            yield run
        for marker in markers:
            kind = field_marker_kind(marker)
            if kind is FieldMarkerKind.BEGIN:
                depth += 1
            elif kind is FieldMarkerKind.END and depth > 0:
                depth -= 1


def is_field_run(
    run: etree._Element,
    paragraph: etree._Element | None = None,
) -> bool:
    """True bila ``run`` adalah bagian field pada paragrafnya."""

    if paragraph is None:
        paragraph = _paragraph_of(run)
    if paragraph is None:
        return bool(
            run.find(f".//{W_FLDCHAR}") is not None
            or run.find(f".//{W_INSTRTEXT}") is not None
            or _ancestor(run, W_FLDSIMPLE)
        )
    return any(candidate is run for candidate in iter_field_runs(paragraph))


def field_text_ranges(paragraph: etree._Element) -> tuple[tuple[int, int], ...]:
    """Rentang offset teks yang ditempati field (``fldSimple``/``fldChar``)."""

    ranges: list[tuple[int, int]] = []
    stack: list[int] = []
    offset = 0
    marker_elements = tuple(iter_field_markers(paragraph))
    markers = {id(marker): field_marker_kind(marker) for marker in marker_elements}

    def walk(element: etree._Element) -> None:
        nonlocal offset
        for child in element:
            kind = markers.get(id(child))
            if kind is FieldMarkerKind.SIMPLE:
                start = offset
                stack.append(start)
                walk(child)
                start = stack.pop()
                if offset > start:
                    ranges.append((start, offset))
            elif kind is FieldMarkerKind.BEGIN:
                stack.append(offset)
            elif kind is FieldMarkerKind.END and stack:
                start = stack.pop()
                if offset > start:
                    ranges.append((start, offset))
            elif child.tag == W_T:
                offset += len(child.text or "")
            elif child.tag in _RANGE_SKIP_TAGS:
                continue
            else:
                walk(child)

    walk(paragraph)
    return tuple(ranges)


def _element_order(root: etree._Element) -> dict[int, int]:
    return {id(element): index for index, element in enumerate(root.iter())}


def _parse_complex_fields(root: etree._Element) -> list[Field]:
    """Parse field kompleks ``fldChar`` menjadi daftar ``Field`` berurutan.

    Field bersarang dilampirkan ke ``nested`` milik parent. ``FieldError``
    dilempar bila ada begin/separate/end yang tidak seimbang atau field tanpa
    separate.
    """

    stack: list[_Builder] = []
    completed: list[Field] = []
    for element in root.iter():
        marker_kind = field_marker_kind(element)
        if marker_kind is FieldMarkerKind.INSTRUCTION:
            if stack:
                stack[-1].instruction.append(element.text or "")
            continue
        if marker_kind is FieldMarkerKind.BEGIN:
            stack.append(
                _Builder(
                    begin=element,
                    paragraph=_nearest_paragraph(element),
                )
            )
        elif marker_kind is FieldMarkerKind.SEPARATE:
            if not stack:
                raise FieldError("w:fldChar separate tanpa field begin")
            if stack[-1].separate is not None:
                raise FieldError("Field memiliki lebih dari satu separate")
            stack[-1].separate = element
        elif marker_kind is FieldMarkerKind.END:
            if not stack:
                raise FieldError("w:fldChar end tanpa field begin")
            builder = stack.pop()
            if builder.separate is None:
                raise FieldError("Field kompleks tidak memiliki separate")
            instruction = "".join(builder.instruction)
            parsed = Field(
                kind=field_kind(instruction),
                instruction=instruction,
                paragraph=builder.paragraph,
                begin=builder.begin,
                separate=builder.separate,
                end=element,
                nested=tuple(builder.nested),
            )
            if stack:
                stack[-1].nested.append(parsed)
            else:
                completed.append(parsed)
    if stack:
        raise FieldError("Field kompleks tidak memiliki w:fldChar end")
    return completed


def _parse_simple_fields(root: etree._Element) -> list[Field]:
    parsed: list[Field] = []
    for simple in root.iter(W_FLDSIMPLE):
        instruction = simple.get(W_INSTR) or ""
        parsed.append(
            Field(
                kind=field_kind(instruction),
                instruction=instruction,
                paragraph=_nearest_paragraph(simple),
                begin=simple,
                separate=simple,
                end=simple,
                nested=(),
            )
        )
    return parsed


def _parse_complex_fields_tolerant(root: etree._Element) -> tuple[list[Field], int]:
    """Parse field kompleks secara toleran; lewati field malformed per field."""

    stack: list[_Builder] = []
    completed: list[Field] = []
    malformed = 0

    def promote(builder: _Builder) -> None:
        for nested in builder.nested:
            if stack:
                stack[-1].nested.append(nested)
            else:
                completed.append(nested)

    for element in root.iter():
        marker_kind = field_marker_kind(element)
        if marker_kind is FieldMarkerKind.INSTRUCTION:
            if stack:
                stack[-1].instruction.append(element.text or "")
            continue
        if marker_kind is FieldMarkerKind.BEGIN:
            stack.append(
                _Builder(
                    begin=element,
                    paragraph=_nearest_paragraph(element),
                )
            )
        elif marker_kind is FieldMarkerKind.SEPARATE:
            if not stack:
                malformed += 1
                continue
            if stack[-1].separate is not None:
                stack[-1].invalid = True
                continue
            stack[-1].separate = element
        elif marker_kind is FieldMarkerKind.END:
            if not stack:
                malformed += 1
                continue
            builder = stack.pop()
            if builder.invalid or builder.separate is None:
                malformed += 1
                promote(builder)
                continue
            instruction = "".join(builder.instruction)
            parsed = Field(
                kind=field_kind(instruction),
                instruction=instruction,
                paragraph=builder.paragraph,
                begin=builder.begin,
                separate=builder.separate,
                end=element,
                nested=tuple(builder.nested),
            )
            if stack:
                stack[-1].nested.append(parsed)
            else:
                completed.append(parsed)
    while stack:
        builder = stack.pop()
        malformed += 1
        promote(builder)
    return completed, malformed


def scan_fields_in_root(root: etree._Element) -> FieldScan:
    """Pindai field secara toleran; field malformed dilewati dan dihitung."""

    complex_fields, malformed = _parse_complex_fields_tolerant(root)
    fields = complex_fields + _parse_simple_fields(root)
    order = {element: index for index, element in enumerate(root.iter())}
    fields.sort(key=lambda item: order.get(item.begin, 0))
    return FieldScan(tuple(fields), malformed)


def iter_fields_in_root(root: etree._Element) -> tuple[Field, ...]:
    """Iterasi field di satu root XML dalam urutan dokumen."""

    fields = _parse_complex_fields(root) + _parse_simple_fields(root)
    order = _element_order(root)
    fields.sort(key=lambda item: order.get(id(item.begin), 0))
    return tuple(fields)


def iter_fields_in_part(package: object, part_name: str) -> tuple[Field, ...]:
    """Iterasi field di part XML tertentu (mis. header/footer)."""

    return iter_fields_in_root(package.xml(part_name))  # type: ignore[attr-defined]


def iter_fields(package: object) -> tuple[Field, ...]:
    """Iterasi field di ``word/document.xml``."""

    return iter_fields_in_root(package.xml(DOCUMENT_PART))  # type: ignore[attr-defined]


def iter_fields_in_paragraph(paragraph: etree._Element) -> tuple[Field, ...]:
    """Field yang berada di satu paragraf, termasuk field bersarang."""

    return tuple(field for field in iter_fields_in_root(paragraph) if field.paragraph is paragraph)


def field_result_text(field: Field) -> str:
    """Teks cache hasil field (antara ``separate`` dan ``end``)."""

    if field.begin.tag == W_FLDSIMPLE:
        return "".join(node.text or "" for node in field.begin.iter(W_T) if node.text)
    if field.separate is None:
        return ""
    root = field.begin.getroottree().getroot()
    if root is None:
        return ""
    parts: list[str] = []
    active = False
    for element in root.iter():
        if element is field.separate:
            active = True
            continue
        if not active:
            continue
        if element is field.end:
            break
        if element.tag == W_T:
            parts.append(element.text or "")
        elif element.tag == W_TAB:
            parts.append("\t")
    return "".join(parts)


def field_has_result(field: Field) -> bool:
    """True bila field punya teks cache hasil."""

    return bool(field_result_text(field))


def _field_run(
    *,
    rpr: etree._Element | None = None,
    text: str | None = None,
    instr: str | None = None,
    fld_char: str | None = None,
) -> etree._Element:
    run = build_run(rpr=rpr)
    if fld_char is not None:
        element = etree.SubElement(run, W_FLDCHAR)
        element.set(W_FLDCHARTYPE, fld_char)
    if instr is not None:
        element = etree.SubElement(run, W_INSTRTEXT)
        element.set(qn("xml:space"), "preserve")
        element.text = instr
    if text is not None:
        element = etree.SubElement(run, W_T)
        element.text = text
    return run


def _instruction_text(switches: Sequence[str]) -> str:
    if isinstance(switches, str):
        raise FieldError("Switches field harus sequence token, bukan string tunggal")
    parts: list[str] = []
    for switch in switches:
        if not isinstance(switch, str):
            raise FieldError("Switch field harus berupa string")
        value = switch.strip()
        if value:
            parts.append(value)
    if not parts:
        raise FieldError("Instruksi field tidak boleh kosong")
    return f" {' '.join(parts)} "


def _insert_runs(
    paragraph: etree._Element,
    runs: Sequence[etree._Element],
    before: etree._Element | None,
) -> None:
    if before is None:
        paragraph.extend(runs)
        return
    index = paragraph.index(before)
    for offset, run in enumerate(runs):
        paragraph.insert(index + offset, run)


def insert_field(
    switches: Sequence[str],
    position: FieldPosition,
    result: str = "",
    *,
    dirty: bool = False,
) -> Field:
    """Sisipkan field kompleks lengkap pada posisi paragraf yang eksplisit.

    ``switches`` adalah token instruksi tanpa spasi pinggir; fungsi menulis
    tepat satu spasi di awal dan akhir instruksi. ``position`` menentukan
    paragraf run awal, anchor ``before`` opsional, paragraf run ``end``
    opsional, dan template ``rPr``. Urutan XML selalu ``begin``,
    ``instrText``, ``separate``, hasil, lalu ``end``. ``dirty=True`` menulis
    ``w:dirty="true"`` pada ``fldChar begin`` agar Word memperbarui hasil
    field saat dokumen dibuka; nilai default tidak menulis atribut itu.
    ``FieldError`` dilempar untuk posisi atau switch yang tidak valid.
    """

    instruction = _instruction_text(switches)
    paragraph = position.paragraph
    if paragraph.tag != W_P:
        raise FieldError("Field hanya boleh disisipkan ke paragraf")
    end_paragraph = position.end_paragraph if position.end_paragraph is not None else paragraph
    if end_paragraph.tag != W_P:
        raise FieldError("Paragraf akhir field harus w:p")
    if position.before is not None and position.before.getparent() is not paragraph:
        raise FieldError("Anchor penyisipan field bukan child langsung paragraf")
    if not isinstance(result, str):
        raise FieldError("Hasil field harus berupa string")

    begin_run = _field_run(rpr=position.rpr, fld_char="begin")
    if dirty:
        marker = begin_run.find(W_FLDCHAR)
        if marker is not None:
            marker.set(W + "dirty", "true")
    instruction_run = _field_run(rpr=position.rpr, instr=instruction)
    separate_run = _field_run(rpr=position.rpr, fld_char="separate")
    head: list[etree._Element] = [begin_run, instruction_run, separate_run]
    if result:
        head.append(_field_run(rpr=position.rpr, text=result))
    end_run = _field_run(rpr=position.rpr, fld_char="end")

    if end_paragraph is paragraph:
        _insert_runs(paragraph, [*head, end_run], position.before)
    else:
        _insert_runs(paragraph, head, position.before)
        end_paragraph.append(end_run)

    return Field(
        kind=field_kind(instruction),
        instruction=instruction,
        paragraph=paragraph,
        begin=begin_run,
        separate=separate_run,
        end=end_run,
        nested=(),
    )


def _new_paragraph(style: str | None = None) -> etree._Element:
    paragraph = etree.Element(W_P)
    if style:
        ppr = etree.SubElement(paragraph, qn("w:pPr"))
        pstyle = etree.SubElement(ppr, qn("w:pStyle"))
        pstyle.set(W + "val", style)
    return paragraph


def _body(package: DocumentPackage) -> etree._Element:
    try:
        return document_body(package)
    except ParagraphError as exc:
        raise FieldError(str(exc)) from exc


def _normalized_text(paragraph: etree._Element) -> str:
    return " ".join(paragraph_text(paragraph).split())


def _is_body_chapter(paragraph: etree._Element) -> bool:
    if paragraph.tag != W_P:
        return False
    from .heading_numbering import is_numbered_heading
    from .layout import is_chapter_heading

    if not is_chapter_heading(paragraph_style_id(paragraph)):
        return False
    return is_numbered_heading(paragraph)


def _remove_element(element: etree._Element) -> None:
    parent = element.getparent()
    if parent is not None:
        parent.remove(element)


def _is_toc_gallery_sdt(sdt: etree._Element) -> bool:
    pr = sdt.find(W + "sdtPr")
    gallery = pr.find(".//" + qn("w:docPartGallery")) if pr is not None else None
    return gallery is not None and gallery.get(W + "val") == _TOC_GALLERY


def _sdt_instructions(sdt: etree._Element) -> Iterator[str]:
    for paragraph in sdt.iter(W_P):
        yield from iter_field_instructions(paragraph)


def _sdt_has_list_toc(sdt: etree._Element) -> bool:
    return any(is_list_toc_instruction(instruction) for instruction in _sdt_instructions(sdt))


def _sdt_has_main_toc_instruction(sdt: etree._Element) -> bool:
    return any(
        field_kind(instruction) is FieldKind.TOC and not is_list_toc_instruction(instruction)
        for instruction in _sdt_instructions(sdt)
    )


def _sdt_has_any_field(sdt: etree._Element) -> bool:
    return any(has_field(paragraph) for paragraph in sdt.iter(W_P))


def _sdt_has_extra_content(
    sdt: etree._Element,
    title: str | Sequence[str],
    heading_style: str,
) -> bool:
    """True bila SDT gallery memuat konten selain judul dan field TOC."""

    content = sdt.find(W_SDT_CONTENT)
    if content is None:
        return False
    for child in content:
        if child.tag != W_P:
            return True
    titles = (title,) if isinstance(title, str) else tuple(title)
    title_styles = ("TOCHeading", "Heading1", heading_style)
    for paragraph in content.iter(W_P):
        if has_field(paragraph):
            continue
        text = _normalized_text(paragraph)
        if not text:
            continue
        if text in titles and paragraph_style_id(paragraph) in title_styles:
            continue
        return True
    return False


def _body_child(element: etree._Element, body: etree._Element) -> etree._Element | None:
    """Nenek moyang ``element`` yang merupakan child langsung ``body``."""

    node: etree._Element | None = element
    while node is not None and node.getparent() is not body:
        node = node.getparent()
    if node is None or node.getparent() is not body:
        return None
    return node


def _sdt_list_caption(sdt: etree._Element) -> str | None:
    """Caption daftar dari SDT gallery TOC, atau ``None``.

    Hanya ``w:sdt`` dengan ``docPartGallery`` = ``Table of Contents`` yang
    dianggap SDT daftar. Wrapper generik tidak pernah dihapus sebagai SDT
    daftar; field di dalamnya dibersihkan tanpa membuang isi wrapper.
    """

    if not _is_toc_gallery_sdt(sdt):
        return None
    for instruction in _sdt_instructions(sdt):
        if not is_list_toc_instruction(instruction):
            continue
        label = _toc_caption_label(instruction)
        if label is not None:
            return label
    return None


def _list_toc_sdts(root: etree._Element, caption_key: str) -> tuple[etree._Element, ...]:
    matches: list[etree._Element] = []
    for sdt in root.iter(W_SDT):
        label = _sdt_list_caption(sdt)
        if label is not None and _caption_key(label) == caption_key:
            matches.append(sdt)
    return tuple(matches)


def _main_toc_fields(root: etree._Element) -> tuple[Field, ...]:
    return tuple(
        field
        for field in scan_fields_in_root(root).fields
        if field.kind is FieldKind.TOC and not is_list_toc_instruction(field.instruction)
    )


def _list_toc_fields(root: etree._Element, caption_key: str) -> tuple[Field, ...]:
    """Field daftar dengan caption sama di luar SDT gallery."""

    matches: list[Field] = []
    for field in scan_fields_in_root(root).fields:
        if field.kind is not FieldKind.TOC:
            continue
        if not is_list_toc_instruction(field.instruction):
            continue
        sdt = _nearest_sdt(field.begin)
        if sdt is not None and _is_toc_gallery_sdt(sdt):
            continue
        label = _toc_caption_label(field.instruction)
        if label is not None and _caption_key(label) == caption_key:
            matches.append(field)
    return tuple(matches)


def _remove_toc_sdts(
    root: etree._Element,
    *,
    title: str,
    heading_style: str,
) -> int:
    r"""Hapus SDT gallery TOC yang bukan SDT daftar.

    SDT gallery kosong atau hanya berisi judul ikut dihapus. SDT gallery yang
    memuat field daftar ``\c`` dipertahankan. SDT gallery dengan TOC utama dan
    konten lain di dalamnya dipertahankan sebagai wrapper; hanya judul dan
    field TOC yang dibersihkan agar konten lain tidak hilang.
    """

    removed = 0
    for sdt in list(root.iter(W_SDT)):
        if not _is_toc_gallery_sdt(sdt):
            continue
        if _sdt_has_list_toc(sdt):
            continue
        if _sdt_has_main_toc_instruction(sdt) and _sdt_has_extra_content(sdt, title, heading_style):
            continue
        _remove_element(sdt)
        removed += 1
    return removed


def _remove_empty_gallery_toc_sdts(root: etree._Element) -> int:
    """Hapus SDT gallery TOC tanpa field apa pun (kosong atau judul saja)."""

    removed = 0
    for sdt in list(root.iter(W_SDT)):
        if not _is_toc_gallery_sdt(sdt):
            continue
        if _sdt_has_any_field(sdt):
            continue
        _remove_element(sdt)
        removed += 1
    return removed


def _remove_field(field: Field) -> None:
    """Hapus elemen field beserta run hasil dan cache-nya dari tree.

    Paragraf yang menjadi kosong setelah pembersihan tidak dihapus; pemanggil
    mengatur struktur blok.
    """

    if field.begin.tag == W_FLDSIMPLE:
        _remove_element(field.begin)
        return
    root = field.begin.getroottree().getroot()
    if root is None:
        return
    result_runs: list[etree._Element] = []
    if field.separate is not None:
        active = False
        for element in root.iter():
            if element is field.separate:
                active = True
                continue
            if element is field.end:
                break
            if not active:
                continue
            run = element
            while run is not None and run.tag != W_R:
                run = run.getparent()
            if run is not None and run not in result_runs:
                result_runs.append(run)
    for run in result_runs:
        _remove_element(run)
    # Hapus run pemilik elemen field; begin/separate/end biasanya berada di
    # run terpisah. Bila satu run memuat beberapa elemen, run tetap dihapus.
    for element in (field.begin, field.separate, field.end):
        if element is None:
            continue
        run = element
        while run is not None and run.tag != W_R:
            run = run.getparent()
        if run is not None:
            _remove_element(run)
    # Hasil field (teks/cache) di antara separate dan end.
    if field.separate is not None:
        active = False
        for element in list(root.iter()):
            if element is field.separate:
                active = True
                continue
            if element is field.end:
                break
            if not active:
                continue
            run = element
            while run is not None and run.tag != W_R:
                run = run.getparent()
            if run is not None:
                _remove_element(run)


def _sdt_has_only_list_toc_fields(sdt: etree._Element) -> bool:
    r"""True bila seluruh field di SDT adalah field daftar ``TOC \c``.

    SDT dengan field malformed, field non-TOC, atau TOC utama tidak dianggap
    blok daftar murni agar isi lain tidak ikut terhapus.
    """

    scan = scan_fields_in_root(sdt)
    if scan.malformed or not scan.fields:
        return False
    return all(
        field.kind is FieldKind.TOC and is_list_toc_instruction(field.instruction)
        for field in scan.fields
    )


def _list_toc_title_targets(
    sdt: etree._Element,
    field: Field,
    titles: Sequence[str],
    heading_style: str,
) -> tuple[etree._Element, ...]:
    """Paragraf judul daftar sebelum field di dalam satu SDT gallery."""

    content = sdt.find(W_SDT_CONTENT)
    if content is None:
        return ()
    title_styles = ("TOCHeading", "Heading1", heading_style)
    targets: list[etree._Element] = []
    for paragraph in content.iter(W_P):
        if paragraph is field.paragraph:
            break
        if has_field(paragraph):
            continue
        if _normalized_text(paragraph) not in titles:
            continue
        if paragraph_style_id(paragraph) not in title_styles:
            continue
        targets.append(paragraph)
    return tuple(targets)


def remove_list_toc_entries(
    root: etree._Element,
    *,
    titles: Sequence[str],
    heading_style: str = "TOCHeading",
) -> tuple[int, int]:
    r"""Hapus entri daftar ``TOC \c`` dari ``root`` secara toleran.

    SDT gallery yang hanya berisi judul daftar dan field daftar dihapus sebagai
    satu blok. SDT gallery yang memuat konten lain dipertahankan sebagai
    wrapper; judul daftar dan field daftar dibersihkan agar isi lain tidak
    hilang. SDT non-gallery, wrapper, dan paragraf lain juga dipertahankan;
    hanya rentang field daftar yang dihapus. Pemindaian memakai
    :func:`scan_fields_in_root`, sehingga field malformed dilewati tanpa
    menggagalkan pemanggil. Mengembalikan ``(jumlah entri dihapus, jumlah field
    malformed)``.
    """

    scan = scan_fields_in_root(root)
    list_fields = tuple(
        field
        for field in scan.fields
        if field.kind is FieldKind.TOC and is_list_toc_instruction(field.instruction)
    )
    blocks: list[etree._Element] = []
    title_targets: list[etree._Element] = []
    for field in list_fields:
        sdt = _nearest_sdt(field.begin)
        if sdt is not None and _is_toc_gallery_sdt(sdt):
            if any(sdt is block for block in blocks):
                continue
            has_extra = _sdt_has_extra_content(sdt, titles, heading_style)
            if _sdt_has_only_list_toc_fields(sdt) and not has_extra:
                blocks.append(sdt)
                continue
            _remove_field(field)
            if has_extra:
                for paragraph in _list_toc_title_targets(sdt, field, titles, heading_style):
                    if all(paragraph is not target for target in title_targets):
                        title_targets.append(paragraph)
            continue
        _remove_field(field)
    for sdt in blocks:
        _remove_element(sdt)
    for paragraph in title_targets:
        _remove_element(paragraph)
    return len(list_fields), scan.malformed


def _remove_toc_fields(root: etree._Element) -> int:
    r"""Hapus field TOC utama; field daftar ``TOC \c`` selalu dipertahankan.

    Pemindaian toleran: field malformed dilewati satu per satu, field valid
    lain tetap dibersihkan. Paragraf yang menjadi kosong setelah field
    dihapus dibiarkan; pemanggil mengatur struktur blok.
    """

    removed = 0
    for field in scan_fields_in_root(root).fields:
        if field.kind is not FieldKind.TOC:
            continue
        if is_list_toc_instruction(field.instruction):
            continue
        _remove_field(field)
        removed += 1
    return removed


def _main_toc_title_targets(
    root: etree._Element,
    title: str,
    heading_style: str,
) -> tuple[etree._Element, ...]:
    """Paragraf judul di host TOC lama atau tepat sebelum host.

    Judul yang dipisahkan paragraf kosong dari host dianggap bukan bagian TOC
    dan tidak dihapus.
    """

    title_styles = ("TOCHeading", "Heading1", heading_style)
    targets: list[etree._Element] = []
    for field in _main_toc_fields(root):
        host = _body_child(field.begin, root)
        if host is None:
            continue
        elements = list(host.iter())
        field_order = next(
            (index for index, element in enumerate(elements) if element is field.paragraph),
            None,
        )
        if field_order is None:
            continue
        for paragraph in host.iter(W_P):
            paragraph_order = next(
                (index for index, element in enumerate(elements) if element is paragraph),
                None,
            )
            if paragraph_order is None or paragraph_order >= field_order:
                continue
            if _normalized_text(paragraph) != title:
                continue
            if paragraph_style_id(paragraph) not in title_styles:
                continue
            if paragraph not in targets:
                targets.append(paragraph)
        previous = host.getprevious()
        if (
            previous is not None
            and previous.tag == W_P
            and _normalized_text(previous) == title
            and paragraph_style_id(previous) in title_styles
            and previous not in targets
        ):
            targets.append(previous)
    return tuple(targets)


def _remove_existing_toc(
    root: etree._Element,
    title: str,
    heading_style: str = "TOCHeading",
) -> None:
    title_targets = _main_toc_title_targets(root, title, heading_style)
    _remove_toc_sdts(root, title=title, heading_style=heading_style)
    _remove_toc_fields(root)
    for paragraph in title_targets:
        if paragraph.getparent() is not None:
            _remove_element(paragraph)


def _toc_sdt_id(title: str, switches: Sequence[str]) -> int:
    """ID SDT deterministik dari judul dan switch TOC."""

    seed = "\x1f".join((title, *switches)).encode("utf-8")
    digest = hashlib.sha256(seed).digest()
    return 0x70000000 | (int.from_bytes(digest[:4], "big") & 0x00FFFFFF)


def _unique_sdt_id(root: etree._Element, candidate: int) -> int:
    """Naikkan ``candidate`` sampai tidak bentrok dengan ID SDT lain."""

    used: set[int] = set()
    for sdt in root.iter(W_SDT):
        pr = sdt.find(W + "sdtPr")
        identifier = pr.find(qn("w:id")) if pr is not None else None
        if identifier is None:
            continue
        try:
            used.add(int(identifier.get(W + "val") or ""))
        except ValueError:
            continue
    value = candidate
    while value in used:
        value += 1
        if value > 0x7FFFFFFF:
            value = 0x70000000
    return value


def _sdt_toc(
    title: str,
    switches: Sequence[str],
    *,
    gap_after_title: bool,
    page_break_before: bool,
    heading_style: str = "TOCHeading",
    sdt_id: int,
) -> tuple[etree._Element, Field]:
    """Bangun ``w:sdt`` TOC berisi paragraf judul dan field TOC.

    ``gap_after_title`` menyisipkan satu paragraf kosong kanonis di dalam
    ``w:sdtContent`` tepat setelah paragraf judul. ``page_break_before``
    menambahkan ``w:pageBreakBefore`` pada paragraf judul agar daftar dimulai
    di halaman baru; ini satu-satunya direct formatting judul dan merupakan
    pengecualian layout yang eksplisit. ``heading_style`` menentukan
    ``w:pStyle`` paragraf judul; tampilan lain sepenuhnya berasal dari style
    itu. ``sdt_id`` menjadi ``w:id`` unik SDT.
    Mengembalikan elemen ``sdt`` dan ``Field`` yang disisipkan agar pemanggil
    dapat memberi ID atau memverifikasinya.
    """

    sdt = etree.Element(W_SDT)
    sdt_pr = etree.SubElement(sdt, qn("w:sdtPr"))
    rpr = etree.SubElement(sdt_pr, qn("w:rPr"))
    bold = etree.SubElement(rpr, qn("w:b"))
    bold.set(W + "val", "0")
    bold_cs = etree.SubElement(rpr, qn("w:bCs"))
    bold_cs.set(W + "val", "0")
    identifier = etree.SubElement(sdt_pr, qn("w:id"))
    identifier.set(W + "val", str(sdt_id))
    doc_part = etree.SubElement(sdt_pr, qn("w:docPartObj"))
    gallery = etree.SubElement(doc_part, qn("w:docPartGallery"))
    gallery.set(W + "val", _TOC_GALLERY)
    etree.SubElement(doc_part, qn("w:docPartUnique"))

    end_pr = etree.SubElement(sdt, qn("w:sdtEndPr"))
    end_rpr = etree.SubElement(end_pr, qn("w:rPr"))
    etree.SubElement(end_rpr, qn("w:noProof"))

    content = etree.SubElement(sdt, W_SDT_CONTENT)

    title_paragraph = _new_paragraph(heading_style)
    title_ppr = title_paragraph.find(W + "pPr")
    assert title_ppr is not None
    if page_break_before:
        index = 1 if title_ppr.find(W_PSTYLE) is not None else 0
        title_ppr.insert(index, etree.Element(qn("w:pageBreakBefore")))
    make_run(title_paragraph, text=title)
    content.append(title_paragraph)
    if gap_after_title:
        # Satu paragraf kosong fisik agar jarak judul ke entri sama dengan
        # jarak setelah Heading1 bab.
        content.append(make_empty_paragraph())

    begin_paragraph = _new_paragraph("TOC1")
    end_paragraph = _new_paragraph("TOC1")
    field = insert_field(
        switches,
        FieldPosition(paragraph=begin_paragraph, end_paragraph=end_paragraph),
    )
    content.append(begin_paragraph)
    content.append(end_paragraph)
    return sdt, field


def _insert_before(body: etree._Element, before: etree._Element, sdt: etree._Element) -> None:
    if before.getparent() is not body:
        raise FieldError("Target penyisipan TOC bukan child langsung w:body")
    body.insert(body.index(before), sdt)


def _first_body_chapter(body: etree._Element) -> etree._Element | None:
    for child in body:
        if child.tag == W_P and _is_body_chapter(child):
            return child
    return None


def _section_break_before(
    paragraph: etree._Element,
) -> etree._Element:
    """Paragraf ber-``sectPr`` tepat sebelum bab pertama, bila ada.

    TOC dan daftar tabel/gambar adalah front matter. Bila sections sudah
    menaruh section break sebelum Heading1 bab pertama, field harus
    disisipkan sebelum break itu agar nomor halaman Romawi TOC tetap
    terpisah dari nomor Arab body.
    """

    previous = paragraph.getprevious()
    while previous is not None and previous.tag not in (W_P, W_SDT, W_TBL):
        previous = previous.getprevious()
    if previous is not None and previous.tag == W_P:
        ppr = previous.find(W_PPR)
        if ppr is not None and ppr.find(W_SECTPR) is not None:
            return previous
    return paragraph


def _paragraph_has_page_break(paragraph: etree._Element) -> bool:
    for br in paragraph.iter(W + "br"):
        if (br.get(W + "type") or "").casefold() == "page":
            return True
    ppr = paragraph.find(W + "pPr")
    return ppr is not None and ppr.find(W + "pageBreakBefore") is not None


def _remove_blank_breaks_after(body: etree._Element, sdt: etree._Element) -> int:
    """Hapus paragraf page-break kosong setelah TOC agar tidak ada blank page."""

    removed = 0
    index = body.index(sdt) + 1
    while index < len(body):
        child = body[index]
        if child.tag != W_P:
            break
        ppr = child.find(W + "pPr")
        has_sect_pr = ppr is not None and ppr.find(W + "sectPr") is not None
        text = "".join(node.text or "" for node in child.iter(W_T)).strip()
        if has_sect_pr or text:
            break
        if _paragraph_has_page_break(child):
            body.remove(child)
            removed += 1
            continue
        index += 1
    return removed


def _ensure_toc_heading_style(package: object, style_id: str) -> None:
    from .styles import StyleError
    from .styles import verify_toc_heading_style as validate

    try:
        validate(package, style_id=style_id)
    except StyleError as exc:
        raise FieldError(str(exc), code="TOC-STYLE", key=style_id) from exc


def insert_toc(
    package: DocumentPackage,
    *,
    title: str,
    levels: tuple[int, int] = (1, 3),
    caption: str | None = None,
    before: etree._Element | None = None,
    keep_existing: bool = False,
    gap_after_title: bool = True,
    page_break_before: bool = False,
    heading_style: str = "TOCHeading",
) -> Field:
    r"""Tulis field TOC native di dalam ``w:sdt``.

    Secara default field TOC utama lama diganti, bukan ditambah; daftar
    tabel/gambar ber-switch ``\c`` tidak ikut dihapus. Bila ``keep_existing``
    benar, TOC lama juga dipertahankan dan field baru tetap disisipkan;
    pemanggil bertanggung jawab memilih posisi ``before`` agar tidak ada
    duplikat yang tidak disengaja. Bila ``before`` adalah bagian TOC lama yang
    ikut dihapus, field baru diletakkan pada posisi anchor itu (sebelum sibling
    berikutnya) alih-alih membuang anchor lebih dulu.
    ``caption`` mengubah instruksi menjadi ``TOC \c "..."`` untuk daftar
    gambar/tabel. Caption dinormalisasi (spasi pinggir/internal dirapatkan),
    dibandingkan tanpa memandang huruf besar-kecil, dan backslash di-escape.
    Field daftar lama dengan caption yang sama diganti pada posisinya; SDT
    gallery daftar dihapus sebagai satu blok, sedangkan field daftar di wrapper
    non-gallery atau paragraf biasa hanya rentang field-nya yang dihapus agar
    isi lain tetap utuh. ``heading_style`` menentukan style paragraf judul dan
    default-nya ``TOCHeading``. Bila ``before`` tidak diberikan, TOC diletakkan
    sebelum Heading1 bernomor pertama, atau di akhir body sebelum ``w:sectPr``.

    ``gap_after_title`` (default benar) menambahkan satu paragraf kosong
    kanonis TNR 12 pt line 360 di dalam ``w:sdtContent`` tepat setelah
    paragraf judul, sehingga jarak judul ke entri sama dengan jarak setelah
    Heading1 bab. ``page_break_before`` menambahkan ``w:pageBreakBefore`` pada
    paragraf judul agar daftar dimulai di halaman baru; ini satu-satunya direct
    formatting judul dan merupakan pengecualian layout yang eksplisit. Tidak
    ada paragraf page-break tambahan setelah ``w:sdt``.
    """

    if not isinstance(title, str) or not title.strip():
        raise FieldError("Judul TOC tidak boleh kosong")
    if not isinstance(heading_style, str) or not heading_style.strip():
        raise FieldError("Style judul TOC tidak boleh kosong")
    low, high = levels
    if not (1 <= low <= high <= 9):
        raise FieldError("levels TOC harus 1 <= low <= high <= 9")
    normalized_caption: str | None = None
    caption_key: str | None = None
    if caption is not None:
        normalized_caption = _normalize_caption(caption)
        caption_key = _caption_key(normalized_caption)

    body = _body(package)
    _ensure_toc_heading_style(package, heading_style.strip())
    anchor_index: int | None = None
    anchor_previous: etree._Element | None = None
    anchor_next: etree._Element | None = None
    main_host: etree._Element | None = None
    main_host_next: etree._Element | None = None
    list_host: etree._Element | None = None
    list_host_next: etree._Element | None = None
    list_toc_matches: tuple[etree._Element, ...] = ()
    list_field_matches: tuple[Field, ...] = ()
    if not keep_existing and normalized_caption is not None:
        assert caption_key is not None
        list_toc_matches = _list_toc_sdts(body, caption_key)
        list_field_matches = _list_toc_fields(body, caption_key)
        if list_toc_matches:
            list_host = _body_child(list_toc_matches[0], body)
        elif list_field_matches:
            list_host = _body_child(list_field_matches[0].begin, body)
        if list_host is not None:
            list_host_next = list_host.getnext()

    if before is not None:
        if before.getparent() is not body:
            raise FieldError("Target penyisipan TOC bukan child langsung w:body")
        anchor_index = body.index(before)
        anchor_previous = before.getprevious()
        anchor_next = before.getnext()
    elif not keep_existing and normalized_caption is None:
        main_fields = _main_toc_fields(body)
        if main_fields:
            main_host = _body_child(main_fields[0].begin, body)
            if main_host is not None:
                main_host_next = main_host.getnext()

    if not keep_existing:
        if normalized_caption is None:
            _remove_existing_toc(body, title.strip(), heading_style.strip())
        else:
            for existing in list_toc_matches:
                _remove_element(existing)
            for field in list_field_matches:
                _remove_field(field)
            _remove_empty_gallery_toc_sdts(body)

    if normalized_caption is None:
        switches: tuple[str, ...] = ("TOC", f'\\o "{low}-{high}"', "\\h", "\\z", "\\u")
    else:
        escaped = normalized_caption.replace("\\", "\\\\").replace('"', '\\"')
        switches = ("TOC", f'\\c "{escaped}"', "\\h", "\\z")

    sdt_id = _unique_sdt_id(body, _toc_sdt_id(title.strip(), switches))
    sdt, field = _sdt_toc(
        title.strip(),
        switches,
        gap_after_title=gap_after_title,
        page_break_before=page_break_before,
        heading_style=heading_style.strip(),
        sdt_id=sdt_id,
    )

    inserted = False
    if before is not None:
        if before.getparent() is body:
            _insert_before(body, before, sdt)
        elif anchor_next is not None and anchor_next.getparent() is body:
            # Anchor ikut dihapus sebagai bagian TOC lama; pakai sibling
            # berikutnya agar field baru menempati posisi lama.
            body.insert(body.index(anchor_next), sdt)
        elif anchor_previous is not None and anchor_previous.getparent() is body:
            body.insert(body.index(anchor_previous) + 1, sdt)
        else:
            body.insert(min(anchor_index or 0, len(body)), sdt)
        inserted = True
    elif main_host is not None:
        if main_host.getparent() is body:
            body.insert(body.index(main_host), sdt)
            inserted = True
        elif main_host_next is not None and main_host_next.getparent() is body:
            body.insert(body.index(main_host_next), sdt)
            inserted = True
    elif list_host is not None:
        if list_host_next is not None and list_host_next.getparent() is body:
            body.insert(body.index(list_host_next), sdt)
            inserted = True
        elif list_host.getparent() is body:
            body.insert(body.index(list_host) + 1, sdt)
            inserted = True
    if not inserted:
        target = _first_body_chapter(body)
        if target is not None:
            anchor = _section_break_before(target)
            _insert_before(body, anchor, sdt)
        else:
            final_sect = body.find(W + "sectPr")
            if final_sect is not None:
                body.insert(body.index(final_sect), sdt)
            else:
                body.append(sdt)

    _remove_blank_breaks_after(body, sdt)
    return field


def insert_seq(
    package: object,
    *,
    paragraph: etree._Element,
    label: str,
) -> Field:
    """Tambahkan field ``SEQ <label>`` pada akhir paragraf."""

    if not isinstance(label, str) or not label.strip():
        raise FieldError("Label SEQ tidak boleh kosong")
    return insert_field(["SEQ", label.strip()], FieldPosition(paragraph=paragraph), "1")


def insert_pageref(
    package: object,
    *,
    paragraph: etree._Element,
    bookmark: str,
) -> Field:
    r"""Tambahkan field ``PAGEREF <bookmark> \h`` pada akhir paragraf."""

    if not isinstance(bookmark, str) or not bookmark.strip():
        raise FieldError("Nama bookmark PAGEREF tidak boleh kosong")
    return insert_field(
        ["PAGEREF", bookmark.strip(), "\\h"],
        FieldPosition(paragraph=paragraph),
        "0",
    )


def _quoted_field_value(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FieldError(f"{label} tidak boleh kosong")
    escaped = value.strip().replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def insert_tc_field(
    paragraph: etree._Element,
    entry: str,
    *,
    identifier: str = "Persamaan",
    level: int = 1,
    before: etree._Element | None = None,
) -> Field:
    r"""Sisipkan field ``TC`` tersembunyi untuk entri daftar persamaan.

    ``entry`` menjadi teks entri TOC, ``identifier`` menjadi nilai switch
    ``\f`` yang dicocokkan oleh ``TOC \c``, dan ``level`` menjadi switch
    ``\l``. Seluruh run field memakai ``w:vanish`` agar tidak tampil di badan
    dokumen.
    """

    if not 1 <= level <= 9:
        raise FieldError("Level field TC harus 1 sampai 9")
    rpr = etree.Element(W_RPR)
    etree.SubElement(rpr, qn("w:vanish"))
    return insert_field(
        [
            "TC",
            _quoted_field_value(entry, "Teks field TC"),
            "\\f",
            _quoted_field_value(identifier, "Identifier field TC"),
            "\\l",
            str(level),
        ],
        FieldPosition(paragraph=paragraph, before=before, rpr=rpr),
    )


NATIVE_LIST_TAG_PREFIX = "autooffice-native-list:"
NATIVE_TABLE_TAG = "autooffice-native-table"


def _native_entry_paragraph(
    left: str,
    right: str,
    *,
    bookmark: str | None,
    entry_style: str,
    left_tab_twips: int,
    right_tab_twips: int | None,
) -> etree._Element:
    paragraph = etree.Element(W_P)
    ppr = etree.SubElement(paragraph, W_PPR)
    style = etree.SubElement(ppr, W_PSTYLE)
    style.set(W + "val", entry_style)
    tabs = etree.SubElement(ppr, qn("w:tabs"))
    left_tab = etree.SubElement(tabs, W_TAB)
    left_tab.set(W + "val", "left")
    left_tab.set(W + "pos", str(left_tab_twips))
    if bookmark is not None and right_tab_twips is not None:
        right_tab = etree.SubElement(tabs, W_TAB)
        right_tab.set(W + "val", "right")
        right_tab.set(W + "leader", "dot")
        right_tab.set(W + "pos", str(right_tab_twips))
    if left:
        append_text_run(paragraph, left)
    append_text_run(paragraph, "\t")
    if right:
        append_text_run(paragraph, right)
    if bookmark is not None:
        append_text_run(paragraph, "\t")
        insert_field(
            ["PAGEREF", bookmark, "\\h"],
            FieldPosition(paragraph=paragraph),
            "0",
        )
    return paragraph


def insert_native_list(
    package: DocumentPackage,
    *,
    title: str | None,
    entries: Sequence[tuple[str, str]],
    before: etree._Element | None = None,
    page_break_before: bool = False,
    heading_style: str = "TOCHeading",
    entry_style: str = "TOC1",
    tag: str,
    left_tab_twips: int = 2268,
    right_tab_twips: int | None = None,
    bookmarks: Sequence[str | None] | None = None,
    gap_after_title: bool = True,
) -> etree._Element:
    """Tulis blok daftar native tanpa tabel, border, atau field TOC.

    ``title`` ``None`` menulis entri saja di posisi tabel sumber. Setiap entri
    menjadi paragraf ``entry_style`` dengan kolom kiri, tab pada
    ``left_tab_twips``, lalu kolom kanan. ``bookmarks`` yang berisi nama
    bookmark menambahkan tab leader titik dan field ``PAGEREF``.
    """

    if not isinstance(tag, str) or not tag.strip():
        raise FieldError("Tag daftar native tidak boleh kosong")
    normalized_title = " ".join(title.split()) if isinstance(title, str) else None
    if title is not None and not normalized_title:
        raise FieldError("Judul daftar native tidak boleh kosong")
    if bookmarks is not None and len(bookmarks) != len(entries):
        raise FieldError("Jumlah bookmark daftar native harus sama dengan entri")
    body = _body(package)
    sdt = etree.Element(W_SDT)
    sdt_pr = etree.SubElement(sdt, qn("w:sdtPr"))
    tag_element = etree.SubElement(sdt_pr, qn("w:tag"))
    tag_element.set(W + "val", tag.strip())
    identifier = etree.SubElement(sdt_pr, qn("w:id"))
    identifier.set(W + "val", str(_unique_sdt_id(body, _toc_sdt_id(tag.strip(), ()))))
    content = etree.SubElement(sdt, W_SDT_CONTENT)
    if normalized_title is not None:
        title_paragraph = _new_paragraph(heading_style)
        title_ppr = title_paragraph.find(W + "pPr")
        assert title_ppr is not None
        if page_break_before:
            index = 1 if title_ppr.find(W_PSTYLE) is not None else 0
            title_ppr.insert(index, etree.Element(qn("w:pageBreakBefore")))
        make_run(title_paragraph, text=normalized_title)
        content.append(title_paragraph)
        if gap_after_title:
            content.append(make_empty_paragraph())
    selected_bookmarks = bookmarks or (None,) * len(entries)
    for (left, right), bookmark in zip(entries, selected_bookmarks, strict=True):
        content.append(
            _native_entry_paragraph(
                left,
                right,
                bookmark=bookmark,
                entry_style=entry_style,
                left_tab_twips=left_tab_twips,
                right_tab_twips=right_tab_twips,
            )
        )
    if before is not None:
        if before.getparent() is not body:
            raise FieldError("Target daftar native bukan child langsung w:body")
        body.insert(body.index(before), sdt)
    else:
        target = _first_body_chapter(body)
        if target is not None:
            _insert_before(body, _section_break_before(target), sdt)
        else:
            final_sect = body.find(W + "sectPr")
            if final_sect is not None:
                body.insert(body.index(final_sect), sdt)
            else:
                body.append(sdt)
    _remove_blank_breaks_after(body, sdt)
    return sdt


def remove_native_list_entries(root: etree._Element, tags: Iterable[str]) -> int:
    """Hapus ``w:sdt`` daftar native dengan ``w:tag`` yang diminta."""

    wanted = {tag for tag in tags}
    removed = 0
    for sdt in list(root.iter(W_SDT)):
        properties = sdt.find(W + "sdtPr")
        tag_element = properties.find(qn("w:tag")) if properties is not None else None
        if tag_element is None or tag_element.get(W + "val") not in wanted:
            continue
        _remove_element(sdt)
        removed += 1
    return removed


def is_bold_exempt(field: Field) -> bool:
    """Field yang run-nya tidak boleh kehilangan bold saat normalisasi."""

    return field.kind in {
        FieldKind.TOC,
        FieldKind.PAGEREF,
        FieldKind.SEQ,
        FieldKind.PAGE,
        FieldKind.NUMPAGES,
    }


def ensure_no_blank_page_after_toc(package: DocumentPackage) -> int:
    """Bersihkan page-break kosong setelah setiap TOC ``w:sdt``."""

    body = _body(package)
    removed = 0
    for child in list(body):
        if child.tag != W_SDT:
            continue
        pr = child.find(W + "sdtPr")
        gallery = pr.find(".//" + qn("w:docPartGallery")) if pr is not None else None
        if gallery is None or gallery.get(W + "val") != _TOC_GALLERY:
            continue
        removed += _remove_blank_breaks_after(body, child)
    return removed


__all__ = [
    "EXEMPT_FIELDS",
    "NATIVE_LIST_TAG_PREFIX",
    "NATIVE_TABLE_TAG",
    "SETTINGS_PART",
    "Field",
    "FieldError",
    "FieldKind",
    "FieldMarkerKind",
    "FieldPosition",
    "FieldScan",
    "ensure_no_blank_page_after_toc",
    "field_has_result",
    "field_instruction",
    "field_kind",
    "field_marker_kind",
    "field_name",
    "field_result_text",
    "field_text_ranges",
    "has_exempt_field",
    "has_field",
    "insert_field",
    "insert_native_list",
    "insert_pageref",
    "insert_seq",
    "insert_tc_field",
    "insert_toc",
    "is_bold_exempt",
    "is_field_run",
    "is_list_toc_instruction",
    "iter_field_instructions",
    "iter_field_markers",
    "iter_field_runs",
    "iter_fields",
    "iter_fields_in_paragraph",
    "iter_fields_in_part",
    "iter_fields_in_root",
    "remove_list_toc_entries",
    "remove_native_list_entries",
    "scan_fields_in_root",
]
