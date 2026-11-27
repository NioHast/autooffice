"""Penulis dan pembaca field WordprocessingML.

Field kompleks ditulis sebagai rangkaian ``w:fldChar`` (``begin``,
``separate``, ``end``) dengan ``w:instrText`` dan run hasil cache. Field
sederhana ditulis sebagai ``w:fldSimple``. Pembaca menggabungkan seluruh
``w:instrText`` di antara ``begin`` dan ``end`` dan mengumpulkan ``w:t`` pada
bagian hasil, sehingga instruksi yang dipecah menjadi beberapa run kembali
utuh.

Modul ini tidak menulis ``rFonts``, ``w:sz``, ``w:jc``, atau ``w:ind``; format
field sepenuhnya berasal dari style part pemanggil. Field yang ditulis tidak
menghitung nomor halaman atau isi TOC; nilai cache hasil build ditulis
pemanggil, dan Word mengisi hasil final saat field diperbarui.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from lxml import etree

from .docx import XML_SPACE, W
from .errors import FieldError

PAGE = "PAGE"
NUMPAGES = "NUMPAGES"
TOC = "TOC"
SEQ = "SEQ"


@dataclass(frozen=True)
class Field:
    """Satu field yang terbaca dari pohon XML."""

    instruction: str
    result: str
    simple: bool


@dataclass
class _Frame:
    """Status satu field kompleks yang sedang dibaca."""

    instruction: list[str] = field(default_factory=list)
    result: list[str] = field(default_factory=list)
    collecting: bool = False


def _require_instruction(instruction: str) -> str:
    """Validasi instruksi field tidak kosong."""

    if not instruction.strip():
        raise FieldError("instruksi field tidak boleh kosong")
    return instruction


def write_field_chunks(
    paragraph: etree._Element,
    chunks: Sequence[str],
    *,
    cached: str = "",
    dirty: bool = False,
) -> None:
    """Tulis field kompleks dengan instruksi terpecah menjadi beberapa run.

    ``chunks`` dipertahankan apa adanya; pembaca menggabungkannya kembali.
    ``cached`` menjadi nilai ``w:t`` di antara ``separate`` dan ``end``.
    ``dirty`` menandai Word agar memperbarui field saat dokumen dibuka.
    """

    parts = [chunk for chunk in chunks if chunk]
    if not parts or not "".join(parts).strip():
        raise FieldError("instruksi field tidak boleh kosong")
    begin_run = etree.SubElement(paragraph, W + "r")
    begin = etree.SubElement(begin_run, W + "fldChar")
    begin.set(W + "fldCharType", "begin")
    if dirty:
        begin.set(W + "dirty", "true")
    for chunk in parts:
        instruction_run = etree.SubElement(paragraph, W + "r")
        instruction = etree.SubElement(instruction_run, W + "instrText")
        instruction.set(XML_SPACE, "preserve")
        instruction.text = chunk
    separate_run = etree.SubElement(paragraph, W + "r")
    separate = etree.SubElement(separate_run, W + "fldChar")
    separate.set(W + "fldCharType", "separate")
    result_run = etree.SubElement(paragraph, W + "r")
    result_text = etree.SubElement(result_run, W + "t")
    result_text.set(XML_SPACE, "preserve")
    result_text.text = cached
    end_run = etree.SubElement(paragraph, W + "r")
    end = etree.SubElement(end_run, W + "fldChar")
    end.set(W + "fldCharType", "end")


def write_field(
    paragraph: etree._Element,
    instruction: str,
    *,
    cached: str = "",
    dirty: bool = False,
) -> None:
    """Tulis satu field kompleks dengan instruksi utuh.

    Instruksi kosong ditolak dengan :class:`FieldError`; instruksi lain
    dipertahankan tanpa normalisasi spasi internal.
    """

    write_field_chunks(
        paragraph,
        (_require_instruction(instruction),),
        cached=cached,
        dirty=dirty,
    )


def write_simple_field(
    paragraph: etree._Element,
    instruction: str,
    *,
    cached: str = "",
) -> None:
    """Tulis field sederhana ``w:fldSimple`` beserta hasil cache opsional."""

    simple = etree.SubElement(paragraph, W + "fldSimple")
    simple.set(W + "instr", _require_instruction(instruction))
    run = etree.SubElement(simple, W + "r")
    text = etree.SubElement(run, W + "t")
    text.set(XML_SPACE, "preserve")
    text.text = cached


def _text_of(element: etree._Element) -> str:
    """Teks elemen tanpa ``None``."""

    return element.text if element.text is not None else ""


def _close_frame(frames: list[_Frame], found: list[Field]) -> None:
    """Tutup frame teratas dan simpan field yang sudah lengkap."""

    if not frames:
        return
    frame = frames.pop()
    found.append(
        Field(
            instruction="".join(frame.instruction).strip(),
            result="".join(frame.result),
            simple=False,
        )
    )


def _handle_fld_char(
    element: etree._Element,
    frames: list[_Frame],
    found: list[Field],
) -> None:
    """Proses satu ``w:fldChar`` begin, separate, atau end."""

    kind = element.get(W + "fldCharType")
    if kind == "begin":
        frames.append(_Frame())
        return
    if not frames:
        return
    if kind == "separate":
        frames[-1].collecting = True
        return
    if kind == "end":
        _close_frame(frames, found)


def _read_complex_field(element: etree._Element, frames: list[_Frame], found: list[Field]) -> None:
    """Proses satu elemen untuk pembacaan field kompleks bersarang."""

    if element.tag == W + "fldChar":
        _handle_fld_char(element, frames, found)
        return
    if not frames:
        return
    if element.tag == W + "instrText":
        if not frames[-1].collecting:
            frames[-1].instruction.append(_text_of(element))
    elif element.tag == W + "t" and frames[-1].collecting:
        frames[-1].result.append(_text_of(element))


def read_fields(root: etree._Element) -> tuple[Field, ...]:
    """Baca seluruh field kompleks dan sederhana dari satu pohon XML.

    Urutan hasil mengikuti urutan field kompleks lalu field sederhana; nilai
    hasil field kompleks adalah gabungan ``w:t`` setelah ``separate``.
    """

    frames: list[_Frame] = []
    found: list[Field] = []
    for element in root.iter():
        _read_complex_field(element, frames, found)
    for simple in root.iter(W + "fldSimple"):
        found.append(
            Field(
                instruction=(simple.get(W + "instr") or "").strip(),
                result="".join(text.text or "" for text in simple.iter(W + "t")),
                simple=True,
            )
        )
    return tuple(found)


def read_instructions(root: etree._Element) -> tuple[str, ...]:
    """Instruksi seluruh field pada pohon XML, kompleks maupun sederhana."""

    return tuple(field.instruction for field in read_fields(root))


@dataclass
class _Balance:
    """Status pemeriksaan keseimbangan field kompleks."""

    depth: int = 0
    pending: list[bool] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _begin_field(state: _Balance) -> None:
    """Catat satu ``begin`` baru."""

    state.depth += 1
    state.pending.append(False)


def _separate_field(state: _Balance) -> None:
    """Catat ``separate`` dan periksa instruksi sudah ada."""

    if state.pending and not state.pending[-1]:
        state.problems.append(f"field tanpa instruksi sebelum separate (kedalaman {state.depth})")


def _end_field(state: _Balance) -> None:
    """Catat ``end`` dan kurangi kedalaman."""

    if state.depth == 0:
        state.problems.append("fldChar end tanpa begin")
        return
    state.depth -= 1
    state.pending.pop()


def _balance_element(element: etree._Element, state: _Balance) -> None:
    """Perbarui status keseimbangan untuk satu elemen XML."""

    if element.tag == W + "instrText":
        if state.pending:
            state.pending[-1] = True
        return
    if element.tag != W + "fldChar":
        return
    kind = element.get(W + "fldCharType")
    if kind == "begin":
        _begin_field(state)
    elif kind == "separate":
        _separate_field(state)
    elif kind == "end":
        _end_field(state)


def field_balance_problems(root: etree._Element) -> tuple[str, ...]:
    """Laporkan field kompleks yang tidak seimbang atau tanpa instruksi."""

    state = _Balance()
    for element in root.iter():
        _balance_element(element, state)
    if state.depth:
        state.problems.append(f"{state.depth} field kompleks tanpa fldChar end")
    return tuple(state.problems)
