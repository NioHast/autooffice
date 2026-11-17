r"""Stage ``lists``: daftar tabel/gambar Word native dan field ``SEQ`` caption.

Stage ini tidak menulis caption dari nol. Caption dan nomor bab sudah dibuat
oleh stage ``captions``; stage ini mengganti angka urutan terakhir menjadi
field ``SEQ`` agar Word dapat memperbarui daftar. Prefix bab literal
dipertahankan. Setiap field memakai reset eksplisit ``\r <indeks>``, dengan
``<indeks>`` adalah angka counter yang sudah tercetak pada caption. Word tidak
perlu menurunkan nomor dari heading atau dari field sebelumnya, sehingga hasil
``Fields.Update()`` selalu sama dengan teks yang dicetak Python — termasuk di
back matter seperti ``Lampiran`` dan pada dua lampiran berurutan. Style entri
``TableofFigures`` sudah dibekukan di ``reference.docx`` sumber dan hanya
diverifikasi: flush left dengan tab leader dot selebar konten. Semua field
daftar ditulis lewat :mod:`autooffice.docx.package.fields`.
"""

import re
import time
from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import TYPE_CHECKING, Literal

from lxml import etree

from ..errors import StageError
from ..package.captions import (
    CaptionKind,
    CaptionSpecs,
    caption_prefix_re,
    caption_specs_from_format,
    is_caption_paragraph,
)
from ..package.fields import (
    FieldError,
    FieldKind,
    FieldPosition,
    ensure_no_blank_page_after_toc,
    field_instruction,
    insert_field,
    insert_tc_field,
    insert_toc,
    iter_fields_in_paragraph,
    remove_list_toc_entries,
)
from ..package.names import (
    W_BR,
    W_CR,
    W_CUSTOM_XML,
    W_DEL,
    W_DELTEXT,
    W_FLDCHAR,
    W_FLDSIMPLE,
    W_HYPERLINK,
    W_INS,
    W_INSTR,
    W_INSTRTEXT,
    W_MOVE_TO,
    W_MOVEFROM,
    W_NO_BREAK_HYPHEN,
    W_P,
    W_PPR,
    W_PTAB,
    W_R,
    W_RPR,
    W_SDT,
    W_SDT_CONTENT,
    W_T,
    W_TAB,
    W_TXBXCONTENT,
    W_VAL,
    W,
    normalize_style_id,
)
from ..package.package import DOCUMENT_PART
from ..package.page import PageError, content_width
from ..package.paragraphs import (
    ParagraphError,
    document_body,
    paragraph_style_id,
    paragraph_text,
)
from ..package.runs import append_text_run, make_run
from ..package.styles import StyleError, get_style_element
from ..package.xml import (
    iter_paragraphs,
    iter_runs,
    qn,
    tree_digest,
)
from ..pipeline import BaseStage, StageName, StageResult, canonical_prefix
from .toc import (
    _build_marker_anchor_index,
    _indexed_marker_anchor,
    format_tab_fallback,
    iter_document_markers,
    marker_source,
)

if TYPE_CHECKING:  # pragma: no cover - hanya anotasi
    from ..package.package import DocumentPackage

LIST_ENTRY_STYLE_ID = "TableofFigures"
LIST_TITLES = {
    "list_of_tables": ("tables", "DAFTAR TABEL"),
    "list_of_figures": ("figures", "DAFTAR GAMBAR"),
    "list_of_equations": ("equations", "DAFTAR PERSAMAAN"),
    "list_of_appendices": ("appendices", "DAFTAR LAMPIRAN"),
}
TOC_LIST_KEYS = frozenset({"tables", "figures", "equations", "appendices"})
_LIST_MARKERS = {
    "tables": "daftar-tabel",
    "figures": "daftar-gambar",
    "equations": "daftar-persamaan",
    "appendices": "daftar-lampiran",
}
_CANONICAL_LIST_KEYS = ("tables", "figures", "equations", "appendices")
_CANONICAL_LIST_RANK = {key: index for index, key in enumerate(_CANONICAL_LIST_KEYS)}
_APPENDIX_TEXT_RE = re.compile(r"^\s*Lampiran\s+(?P<number>\d+)\b", re.IGNORECASE)
_SDT_ID_BASE = 1180696142
_XML_SPACE = qn("xml:space")
_W_SDT_PR = qn("w:sdtPr")
_W_SMART_TAG = qn("w:smartTag")
_RUN_WRAPPER_TAGS = frozenset({W_INS, W_MOVE_TO, W_CUSTOM_XML, _W_SMART_TAG, W_SDT})
_CAPTION_TEXT_SKIP_TAGS = frozenset(
    {
        W_PPR,
        W_RPR,
        W_FLDCHAR,
        W_TXBXCONTENT,
        W_P,
        W_DEL,
        W_MOVEFROM,
        W_DELTEXT,
    }
)


def _body(package: DocumentPackage) -> etree._Element:
    try:
        return document_body(package)
    except ParagraphError as exc:
        raise FieldError(str(exc)) from exc


def _sdt_ancestor(element: etree._Element) -> etree._Element:
    node: etree._Element | None = element
    while node is not None:
        if node.tag == W_SDT:
            return node
        node = node.getparent()
    raise FieldError("Field TOC tidak berada di dalam w:sdt")


def _next_sdt_id(body: etree._Element) -> int:
    highest = 0
    for sdt in body.iter(W_SDT):
        properties = sdt.find(qn("w:sdtPr"))
        if properties is None:
            continue
        identifier = properties.find(qn("w:id"))
        if identifier is None:
            continue
        try:
            highest = max(highest, int(identifier.get(W_VAL) or "0"))
        except ValueError:
            continue
    return max(_SDT_ID_BASE, highest + 1)


def _set_sdt_id(sdt: etree._Element, value: int) -> None:
    properties = sdt.find(qn("w:sdtPr"))
    if properties is None:
        return
    identifier = properties.find(qn("w:id"))
    if identifier is not None:
        identifier.set(W_VAL, str(value))


def _list_requests(structure: object | None) -> tuple[tuple[str, str], ...]:
    """Daftar ``(kunci lists, judul)`` dari flag ``structure.lists``.

    Urutan mengikuti baseline: daftar tabel, gambar, persamaan, lalu lampiran.
    Flag ``abbreviations`` tetap diterima struktur, tetapi DAFTAR SINGKATAN
    ditulis sebagai tabel ``tabel-tanpa-caption`` di dokumen.
    """

    if structure is None:
        return ()
    settings = getattr(structure, "lists", None)
    enabled = {
        "tables": bool(getattr(settings, "tables", False)),
        "figures": bool(getattr(settings, "figures", False)),
        "equations": bool(getattr(settings, "equations", False)),
        "appendices": bool(getattr(settings, "appendices", False)),
    }
    requests = (
        ("tables", LIST_TITLES["list_of_tables"][1]),
        ("figures", LIST_TITLES["list_of_figures"][1]),
        ("equations", LIST_TITLES["list_of_equations"][1]),
        ("appendices", LIST_TITLES["list_of_appendices"][1]),
    )
    return tuple(request for request in requests if enabled[request[0]])


def _caption_prefix(
    text: str,
    specs: CaptionSpecs,
) -> tuple[str, str, str, str, int, int] | None:
    """Pisahkan caption menjadi ``(label, before, counter, after, start, end)``.

    ``label`` adalah label yang benar-benar tertulis di ``text`` (bisa berbeda
    dari label ``kind`` paragraf). ``before`` mempertahankan label dan prefix
    bab literal; ``counter`` adalah angka yang akan diganti field ``SEQ``.
    ``start`` dan ``end`` adalah offset ``counter`` di dalam ``text``.
    """

    match = caption_prefix_re(specs).match(text)
    if match is None:
        return None
    label = match.group("label")
    number = match.group("number")
    start = match.start("number")
    if "." in number:
        head, _, _tail = number.rpartition(".")
        counter_start = start + len(head) + 1
        prefix = text[:counter_start]
        counter = text[counter_start : start + len(number)]
        after = text[start + len(number) :]
        return label, prefix, counter, after, counter_start, start + len(number)
    counter_start = start
    return (
        label,
        text[:counter_start],
        number,
        text[start + len(number) :],
        counter_start,
        start + len(number),
    )


_RunPart = tuple[etree._Element | None, etree._Element | None, str]


def _run_segments(run: etree._Element) -> list[tuple[etree._Element | None, str]]:
    """Pecah run menjadi segmen ``(elemen, teks)`` urut dokumen.

    ``elemen`` adalah node sumber yang disalin beserta atributnya, atau
    ``None`` untuk teks ``w:t``. ``w:tab``/``w:br``/``w:noBreakHyphen``
    menyumbang satu karakter seperti pada :func:`paragraph_text`; elemen
    non-teks lain (mis. ``w:drawing``, ``w:footnoteReference``, ``w:sym``)
    menjadi segmen nol-panjang agar tetap ikut dibangun ulang. Dengan begitu
    offset caption tidak meleset dan isi run tidak hilang.
    """

    segments: list[tuple[etree._Element | None, str]] = []

    def walk(node: etree._Element) -> None:
        for child in node:
            tag = child.tag
            if not isinstance(tag, str):
                continue
            if tag == W_T:
                segments.append((None, child.text or ""))
            elif tag in (W_TAB, W_PTAB):
                segments.append((child, "\t"))
            elif tag in (W_BR, W_CR):
                segments.append((child, "\n"))
            elif tag == W_NO_BREAK_HYPHEN:
                segments.append((child, "\u2011"))
            elif tag == W_INSTRTEXT or tag in _CAPTION_TEXT_SKIP_TAGS:
                continue
            else:
                segments.append((child, ""))

    walk(run)
    return segments


def _run_in_removed_content(run: etree._Element) -> bool:
    """True bila run berada di dalam ``w:del``/``w:moveFrom``."""

    node = run.getparent()
    while node is not None:
        if node.tag in (W_DEL, W_MOVEFROM):
            return True
        node = node.getparent()
    return False


def _caption_run_segments(
    runs: Sequence[etree._Element],
    *,
    counter_start: int,
    counter_end: int,
) -> tuple[list[_RunPart], list[_RunPart], list[etree._Element]]:
    """Potong teks run caption menjadi bagian sebelum/sesudah nomor.

    Offset dihitung dari segmen run yang sesungguhnya (termasuk ``w:tab`` dan
    ``w:br``), bukan dari asumsi satu karakter per elemen. ``w:rPr`` setiap
    segmen dipertahankan agar style karakter (mis. ``IstilahAsing``) pada teks
    caption tidak hilang saat nomor diganti field ``SEQ``. Run di dalam
    ``w:del``/``w:moveFrom`` tidak dihitung karena ``paragraph_text`` juga
    melewatinya. Run yang dipakai dikembalikan agar dapat dihapus dari wrapper
    mana pun (``w:ins``, ``w:sdt``, ``w:smartTag``) sebelum dibangun ulang.
    """

    before: list[_RunPart] = []
    after: list[_RunPart] = []
    consumed: list[etree._Element] = []
    offset = 0
    for run in runs:
        if _run_in_removed_content(run):
            continue
        segments = _run_segments(run)
        if not segments:
            continue
        consumed.append(run)
        rpr = run.find(W_RPR)
        for element, value in segments:
            if element is None and not value:
                continue
            if not value:
                if offset <= counter_start:
                    before.append((rpr, element, value))
                else:
                    after.append((rpr, element, value))
                continue
            run_start = offset
            run_end = offset + len(value)
            offset = run_end
            if run_end <= counter_start:
                before.append((rpr, element, value))
                continue
            if run_start >= counter_end:
                after.append((rpr, element, value))
                continue
            local_start = max(counter_start - run_start, 0)
            local_end = min(counter_end - run_start, len(value))
            if local_start > 0:
                before.append((rpr, element, value[:local_start]))
            if local_end < len(value):
                after.append((rpr, element, value[local_end:]))
    return before, after, consumed


def _sdt_properties_meaningful(sdt: etree._Element) -> bool:
    """True bila ``w:sdtPr`` memuat properti selain ``w:rPr``."""

    properties = sdt.find(_W_SDT_PR)
    if properties is None:
        return False
    return any(isinstance(child.tag, str) and child.tag != W_RPR for child in properties)


def _prune_empty_run_wrappers(element: etree._Element | None) -> None:
    """Hapus wrapper run-level yang kosong setelah run dibangun ulang.

    ``w:sdt`` hanya dihapus bila ``w:sdtPr`` tidak bermakna (mis. hanya
    ``w:rPr``); content control dengan ``w:tag``/properti lain dipertahankan.
    """

    node = element
    while node is not None:
        parent = node.getparent()
        if parent is None:
            return
        if node.tag == W_SDT_CONTENT:
            if len(node) or (node.text or "").strip():
                return
            parent.remove(node)
            node = parent
            continue
        if node.tag not in _RUN_WRAPPER_TAGS:
            return
        if node.tag == W_SDT:
            if _sdt_properties_meaningful(node):
                return
            content = node.find(W_SDT_CONTENT)
            if content is not None:
                if len(content) or (content.text or "").strip():
                    return
                node.remove(content)
        elif node.find(f".//{W_R}") is not None:
            return
        parent.remove(node)
        node = parent


def _append_caption_part(
    paragraph: etree._Element,
    part: _RunPart,
) -> None:
    """Bangun ulang satu segmen run caption tanpa kehilangan atribut."""

    rpr, element, value = part
    if element is None:
        append_text_run(paragraph, value, rpr=rpr)
        return
    run = make_run(paragraph, rpr=rpr)
    run.append(deepcopy(element))


def _field_instruction_nodes(
    paragraph: etree._Element,
    field: object,
) -> list[etree._Element]:
    """Node ``w:instrText`` milik satu field kompleks, urut dokumen."""

    begin = getattr(field, "begin", None)
    end = getattr(field, "end", None)
    separate = getattr(field, "separate", None)
    if begin is None or end is None:
        return []
    nodes: list[etree._Element] = []
    started = False
    for element in paragraph.iter():
        if element is begin:
            started = True
            continue
        if element is end:
            break
        if not started:
            continue
        if separate is not None and element is separate:
            break
        if element.tag == W_INSTRTEXT:
            nodes.append(element)
    return nodes


def _rewrite_seq_field(
    paragraph: etree._Element,
    *,
    label: str,
    counter: str,
) -> bool:
    r"""Ganti instruksi field ``SEQ`` lama menjadi reset eksplisit ``\r``.

    Caption hasil build lama dapat memuat ``SEQ <label>`` polos atau
    ``SEQ <label> ... \s 1``. Field seperti itu tidak ditulis ulang oleh Word
    menjadi nomor yang sama dengan teks, jadi instruksinya dinormalkan.
    """

    fields = iter_fields_in_paragraph(paragraph)
    if len(fields) != 1 or fields[0].kind is not FieldKind.SEQ:
        return False
    field = fields[0]
    tokens = field_instruction(field).split()
    if len(tokens) < 2:
        return False
    if tokens[0].casefold() != "seq" or tokens[1].casefold() != label.casefold():
        return False
    expected = ["SEQ", label, "\\*", "ARABIC", "\\r", counter]
    if len(tokens) == len(expected) and all(
        left.casefold() == right.casefold() for left, right in zip(tokens, expected, strict=True)
    ):
        return False
    instruction = f" {' '.join(expected)} "
    if field.begin.tag == W_FLDSIMPLE:
        field.begin.set(W_INSTR, instruction)
        return True
    nodes = _field_instruction_nodes(paragraph, field)
    if not nodes:
        return False
    nodes[0].text = instruction
    nodes[0].set(_XML_SPACE, "preserve")
    for node in nodes[1:]:
        node.text = ""
    return True


def _ensure_caption_seq(
    paragraph: etree._Element,
    *,
    kind: CaptionKind,
    specs: CaptionSpecs,
) -> bool:
    r"""Ganti angka urutan caption dengan field ``SEQ ... \r <indeks>``."""

    if paragraph.find(f".//{W_HYPERLINK}") is not None:
        return False

    text = paragraph_text(paragraph)
    parts = _caption_prefix(text, specs)
    if parts is None:
        return False
    matched_label, _before, counter, _after, counter_start, counter_end = parts
    label = specs.for_kind(kind).label
    if matched_label.casefold() != label.casefold():
        return False

    if iter_fields_in_paragraph(paragraph):
        return _rewrite_seq_field(paragraph, label=label, counter=counter)

    before_runs, after_runs, consumed = _caption_run_segments(
        list(iter_runs(paragraph)),
        counter_start=counter_start,
        counter_end=counter_end,
    )
    template_rpr = next(
        (rpr for rpr, element, _value in reversed(before_runs) if element is None),
        None,
    )
    for run in consumed:
        parent = run.getparent()
        if parent is not None:
            parent.remove(run)
            _prune_empty_run_wrappers(parent)

    switches = ["SEQ", label, "\\*", "ARABIC", "\\r", counter]

    for part in before_runs:
        _append_caption_part(paragraph, part)
    insert_field(
        switches,
        FieldPosition(paragraph=paragraph, rpr=template_rpr),
        counter,
    )
    for part in after_runs:
        _append_caption_part(paragraph, part)
    return True


def _ensure_caption_seq_fields(
    package: DocumentPackage,
    specs: CaptionSpecs,
) -> int:
    count = 0
    for paragraph in iter_paragraphs(_body(package)):
        if is_caption_paragraph(paragraph, CaptionKind.TABLE, specs=specs):
            if _ensure_caption_seq(paragraph, kind=CaptionKind.TABLE, specs=specs):
                count += 1
            continue
        if is_caption_paragraph(paragraph, CaptionKind.FIGURE, specs=specs) and (
            _ensure_caption_seq(paragraph, kind=CaptionKind.FIGURE, specs=specs)
        ):
            count += 1
    return count


def _list_tab_position(package: DocumentPackage, ctx: object) -> int | None:
    """Posisi tab entri daftar dari geometri package atau format.

    Sumber pertama ``content_width(document_body(package))``. Bila section
    belum memiliki ``w:pgSz``/``w:pgMar`` lengkap, fallback memakai
    ``format_tab_fallback(ctx)`` dan menghitung ``width - left - right``.
    ``None`` hanya dikembalikan saat format halaman tidak tersedia/valid
    (mis. fixture sintetis tanpa ``format.page``).
    """

    try:
        return content_width(_body(package))
    except PageError:
        fallback = format_tab_fallback(ctx)
        if fallback is None:
            return None
        width, left, right, _unused = fallback
        return width - left - right


def _is_heading_paragraph(paragraph: etree._Element) -> bool:
    style = normalize_style_id(paragraph_style_id(paragraph))
    return style.startswith("heading") or style == "chaptertitle"


def _ensure_appendix_tc_fields(package: DocumentPackage) -> int:
    """Sisipkan field ``TC`` tersembunyi pada setiap heading ``Lampiran N``."""

    count = 0
    for paragraph in iter_paragraphs(_body(package)):
        if not _is_heading_paragraph(paragraph):
            continue
        text = " ".join(paragraph_text(paragraph).split())
        if _APPENDIX_TEXT_RE.match(text) is None:
            continue
        existing = any(
            field.kind is FieldKind.TC and '"Lampiran"' in field.instruction
            for field in iter_fields_in_paragraph(paragraph)
        )
        if existing:
            continue
        insert_tc_field(paragraph, text, identifier="Lampiran", level=1)
        count += 1
    return count


def _toc_list_anchors(
    package: DocumentPackage,
    ctx: object,
    requests: Sequence[tuple[str, str]],
) -> dict[str, etree._Element | None]:
    """Anchor child body untuk setiap daftar yang markernya ada.

    Semua marker diselesaikan dari satu indeks agar biaya tidak menjadi
    O(B x N) ketika jumlah blok Markdown dan paragraf bertambah.
    """

    body_source = marker_source(ctx)
    if body_source is None:
        return {}
    markers = {marker.name: marker for marker in iter_document_markers(body_source)}
    selected = [
        (key, markers[_LIST_MARKERS[key]])
        for key, _title in requests
        if key in TOC_LIST_KEYS and _LIST_MARKERS[key] in markers
    ]
    if not selected:
        return {}
    index = _build_marker_anchor_index(package, body_source)
    return {key: _indexed_marker_anchor(index, marker) for key, marker in selected}


def _verify_style_attrs(
    element: etree._Element | None,
    *,
    style_id: str,
    label: str,
    expected: Mapping[str, str],
) -> None:
    """Pastikan atribut ``w:val``/lainnya pada ``element`` sesuai harapan."""

    if element is None:
        raise FieldError(
            f"style '{style_id}' tidak memiliki {label}",
            code="LIST-STYLE",
            key=style_id,
        )
    for name, value in expected.items():
        actual = element.get(W_VAL if name == "val" else W + name)
        if actual != value:
            raise FieldError(
                f"style '{style_id}': {label}@{name} bernilai {actual!r}, seharusnya {value!r}",
                code="LIST-STYLE",
                key=style_id,
            )


def verify_list_entry_style(package: DocumentPackage, *, tab_pos: int | None) -> None:
    """Pastikan ``TableofFigures`` sesuai nilai yang dibekukan di reference.

    Style wajib ada, bertipe paragraf, memakai indentasi nol, spacing
    ``before``/``after`` 0 dengan line 360, dan (bila ``tab_pos`` diketahui)
    satu tab kanan berleader dot pada posisi tersebut. Pelanggaran melempar
    :class:`FieldError` berkode ``LIST-STYLE``.
    """

    try:
        style = get_style_element(package, LIST_ENTRY_STYLE_ID)
    except StyleError as exc:
        raise FieldError(
            f"style '{LIST_ENTRY_STYLE_ID}' wajib ada di word/styles.xml",
            code="LIST-STYLE",
            key=LIST_ENTRY_STYLE_ID,
        ) from exc

    if style.get(W + "type") not in {None, "paragraph"}:
        raise FieldError(
            f"style '{LIST_ENTRY_STYLE_ID}' bertipe {style.get(W + 'type')!r}, "
            "seharusnya 'paragraph'",
            code="LIST-STYLE",
            key=LIST_ENTRY_STYLE_ID,
        )

    name = style.find(W + "name")
    _verify_style_attrs(
        name, style_id=LIST_ENTRY_STYLE_ID, label="w:name", expected={"val": "table of figures"}
    )
    based_on = style.find(W + "basedOn")
    _verify_style_attrs(
        based_on,
        style_id=LIST_ENTRY_STYLE_ID,
        label="w:basedOn",
        expected={"val": "Normal"},
    )
    next_style = style.find(W + "next")
    _verify_style_attrs(
        next_style,
        style_id=LIST_ENTRY_STYLE_ID,
        label="w:next",
        expected={"val": "Normal"},
    )

    ppr = style.find(W + "pPr")
    if ppr is None:
        raise FieldError(
            f"style '{LIST_ENTRY_STYLE_ID}' tidak memiliki w:pPr",
            code="LIST-STYLE",
            key=LIST_ENTRY_STYLE_ID,
        )
    _verify_style_attrs(
        ppr.find(W + "spacing"),
        style_id=LIST_ENTRY_STYLE_ID,
        label="w:spacing",
        expected={"before": "0", "after": "0", "line": "360", "lineRule": "auto"},
    )
    _verify_style_attrs(
        ppr.find(W + "ind"),
        style_id=LIST_ENTRY_STYLE_ID,
        label="w:ind",
        expected={"left": "0", "right": "0", "firstLine": "0"},
    )
    _verify_style_attrs(
        ppr.find(W + "jc"),
        style_id=LIST_ENTRY_STYLE_ID,
        label="w:jc",
        expected={"val": "left"},
    )

    if tab_pos is None:
        return
    tabs = ppr.find(W + "tabs")
    matching = (
        ()
        if tabs is None
        else tuple(
            tab
            for tab in tabs.findall(W + "tab")
            if tab.get(W_VAL) == "right" and tab.get(W + "pos") == str(tab_pos)
        )
    )
    if not matching:
        raise FieldError(
            f"style '{LIST_ENTRY_STYLE_ID}' tidak memiliki tab kanan pada {tab_pos} twip",
            code="LIST-STYLE",
            key=LIST_ENTRY_STYLE_ID,
        )
    if matching[0].get(W + "leader") != "dot":
        raise FieldError(
            f"style '{LIST_ENTRY_STYLE_ID}' tab kanan pada {tab_pos} twip memakai "
            f"leader {matching[0].get(W + 'leader')!r}, seharusnya 'dot'",
            code="LIST-STYLE",
            key=LIST_ENTRY_STYLE_ID,
        )


def _canonical_list_requests(
    requests: Sequence[tuple[str, str]],
) -> tuple[tuple[str, str], ...]:
    """Urutkan request daftar menurut urutan kanonik kontrak ``formats.md``."""

    return tuple(
        sorted(
            ((key, title) for key, title in requests if key in TOC_LIST_KEYS),
            key=lambda request: _CANONICAL_LIST_RANK[request[0]],
        )
    )


def _list_anchor_sequence(
    requests: Sequence[tuple[str, str]],
    anchors: Mapping[str, etree._Element | None] | None,
    positions: Mapping[int, int],
) -> list[etree._Element | None]:
    """Anchor per request yang menjaga urutan kanonik daftar.

    Daftar tanpa marker mengikuti anchor daftar sebelumnya; bila belum ada,
    mengikuti anchor daftar berikutnya. Anchor yang urutannya terbalik
    dirapatkan ke anchor terakhir yang sudah dipakai agar urutan akhir tetap
    tabel, gambar, persamaan, lampiran. Anchor yang sudah tidak berada di body
    dianggap tidak ada.
    """

    raw = [None if anchors is None else anchors.get(key) for key, _title in requests]
    resolved: list[etree._Element | None] = []
    previous: etree._Element | None = None
    for anchor in raw:
        if anchor is not None:
            previous = anchor
        resolved.append(previous)
    following: etree._Element | None = None
    for index in range(len(resolved) - 1, -1, -1):
        if resolved[index] is None:
            resolved[index] = following
        else:
            following = resolved[index]

    last_anchor: etree._Element | None = None
    last_position = -1
    for index, anchor in enumerate(resolved):
        position = None if anchor is None else positions.get(id(anchor))
        if position is None:
            resolved[index] = last_anchor
            continue
        if last_anchor is not None and position < last_position:
            resolved[index] = last_anchor
            continue
        last_anchor = anchor
        last_position = position

    next_anchor: etree._Element | None = None
    for index in range(len(resolved) - 1, -1, -1):
        if resolved[index] is None:
            resolved[index] = next_anchor
        else:
            next_anchor = resolved[index]
    return resolved


def _insert_list_fields(
    package: DocumentPackage,
    requests: Sequence[tuple[str, str]],
    specs: CaptionSpecs,
    *,
    tab_pos: int | None,
    heading_style: str,
    anchors: Mapping[str, etree._Element | None] | None = None,
) -> tuple[int, int]:
    """Tulis semua field daftar dalam urutan kanonik.

    Marker hanya menentukan posisi; urutan antar daftar selalu tabel, gambar,
    persamaan, lampiran. Daftar disisipkan dari depan ke belakang sehingga
    daftar berikutnya pada anchor yang sama berada setelah daftar sebelumnya
    dan otomatis membutuhkan ``pageBreakBefore`` sendiri. Mengembalikan
    ``(jumlah field daftar ditulis, jumlah field malformed)``.
    """

    toc_requests = _canonical_list_requests(requests)
    if not toc_requests:
        return 0, 0
    body = _body(package)
    _, malformed = remove_list_toc_entries(
        body,
        titles=tuple(title for _key, title in LIST_TITLES.values()),
        heading_style=heading_style,
    )

    verify_list_entry_style(package, tab_pos=tab_pos)

    positions = {id(child): index for index, child in enumerate(body)}
    resolved_anchors = _list_anchor_sequence(toc_requests, anchors, positions)
    next_id = _next_sdt_id(body)
    for index, ((key, title), anchor) in enumerate(
        zip(toc_requests, resolved_anchors, strict=True)
    ):
        caption_switch: Literal["c", "f"]
        if key == "tables":
            caption = specs.for_kind(CaptionKind.TABLE).label
            caption_switch = "c"
        elif key == "figures":
            caption = specs.for_kind(CaptionKind.FIGURE).label
            caption_switch = "c"
        elif key == "equations":
            caption = "Persamaan"
            caption_switch = "f"
        else:
            caption = "Lampiran"
            caption_switch = "f"
        field = insert_toc(
            package,
            title=title,
            caption=caption,
            caption_switch=caption_switch,
            before=anchor,
            keep_existing=True,
            page_break_before=True,
            cleanup_blank_breaks=False,
            heading_style=heading_style,
        )
        sdt = _sdt_ancestor(field.begin)
        _set_sdt_id(sdt, next_id + index)

    ensure_no_blank_page_after_toc(package)
    return len(toc_requests), malformed


class ListsStage(BaseStage):
    """Tulis daftar tabel/gambar dan field ``SEQ`` pada caption."""

    name = StageName.LISTS
    # stage-api v0.12: page_numbers (140) -> lists (150).
    order = 150
    requires = canonical_prefix(StageName.LISTS)
    mutates = frozenset({DOCUMENT_PART})
    idempotent = True

    def enabled(self, ctx: object) -> bool:
        if getattr(ctx, "dry_run", False):
            return False
        return bool(_list_requests(getattr(ctx, "structure", None)))

    def run(self, ctx: object) -> StageResult:
        """Tulis field daftar tabel/gambar dan field ``SEQ`` pada caption.

        Mengembalikan ``StageResult`` dengan jumlah field yang dibuat. Melempar
        ``StageError`` bila package belum tersedia atau ``FieldError`` terjadi.
        """

        started = time.monotonic()
        if not self.enabled(ctx):
            return StageResult(
                stage=self.name.value,
                status="skipped",
                changed=False,
                duration_ms=int((time.monotonic() - started) * 1000),
                warnings=(
                    "Tidak ada daftar tabel/gambar di structure.front_matter atau build dry-run.",
                ),
            )
        requests = _list_requests(getattr(ctx, "structure", None))
        package = getattr(ctx, "package", None)
        if package is None:
            raise StageError(
                self.name.value,
                "package DOCX belum tersedia; stage lists membutuhkan hasil Pandoc.",
                code="STAGE-PACKAGE",
            )

        before_document = tree_digest(package.xml(DOCUMENT_PART))
        specs = caption_specs_from_format(getattr(ctx, "format", None))
        toc_heading = getattr(getattr(ctx, "format", None), "toc_heading", None)
        heading_style = str(getattr(toc_heading, "heading_style", "") or "TOCHeading")
        try:
            tab_pos = _list_tab_position(package, ctx)
            seq_fields = _ensure_caption_seq_fields(package, specs)
            appendix_tc_fields = (
                _ensure_appendix_tc_fields(package)
                if any(key == "appendices" for key, _title in requests)
                else 0
            )
            anchors = _toc_list_anchors(package, ctx, requests)
            list_fields, list_malformed = _insert_list_fields(
                package,
                requests,
                specs,
                tab_pos=tab_pos,
                heading_style=heading_style,
                anchors=anchors,
            )
            ensure_no_blank_page_after_toc(package)
        except FieldError as exc:
            raise StageError(
                self.name.value,
                str(exc),
                cause=exc,
                code=exc.code,
            ) from exc
        warnings: tuple[str, ...] = ()
        if list_malformed:
            warnings = (f"{list_malformed} field malformed dilewati saat pemindaian daftar.",)
        return StageResult(
            stage=self.name.value,
            status="ok",
            changed=tree_digest(package.xml(DOCUMENT_PART)) != before_document,
            duration_ms=int((time.monotonic() - started) * 1000),
            warnings=warnings,
            metrics={
                "list_fields": list_fields,
                "list_fields_malformed": list_malformed,
                "appendix_tc_fields": appendix_tc_fields,
                "seq_fields": seq_fields,
                "list_styles": 1,
            },
        )


__all__ = [
    "LIST_ENTRY_STYLE_ID",
    "LIST_TITLES",
    "ListsStage",
    "_list_requests",
    "verify_list_entry_style",
]
