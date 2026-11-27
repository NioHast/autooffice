"""Kontrak reference final: style, numbering, footer, rebuild, dan drift."""

import importlib.util
import sys
import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType

from lxml import etree

from autooffice.docx.contracts import Case, Contract, Invariant

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

REPO_ROOT = Path(__file__).resolve().parents[4]
REFERENCE_DIR = REPO_ROOT / "tools" / "reference"
BUILD_PATH = REFERENCE_DIR / "build.py"
CHECK_PATH = REFERENCE_DIR / "check_ref.py"
BASE_PATH = REFERENCE_DIR / "base.docx"
REFERENCE_PATH = REFERENCE_DIR / "reference.docx"

REQUIRED_STYLE_IDS = frozenset(
    {
        "Normal",
        "BodyText",
        "Heading1",
        "Heading2",
        "Heading3",
        "TableCaption",
        "ImageCaption",
        "SourceCode",
        "VerbatimChar",
        "TOC1",
        "TOC2",
        "TOC3",
        "TOCHeading",
        "ListHeading",
        "TableofFigures",
        "Table",
        "TableHeader",
        "TableCell",
        "TableCellRight",
        "TableCellCenter",
        "TableLayout",
        "Figure",
        "ListParagraph",
        "Hyperlink",
        "Bibliography",
        "ForeignTerm",
        "AbstractBody",
        "AbstractKeywords",
        "CoverTitle",
        "CoverSubtitle",
        "CoverName",
        "CoverInstitution",
        "CoverCourse",
        "CoverLecturer",
        "CoverImage",
        "CoverLine",
    }
)

FOOTER_ROLES = frozenset({"default", "first", "even"})


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""

    return f"{{{W}}}{local_name}"


def _load_module(name: str, path: Path) -> ModuleType:
    """Muat modul alat dari path tanpa bergantung pada ``sys.path`` repo."""

    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"modul tidak dapat dimuat: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(name, None)
        raise
    return module


def _build_module() -> ModuleType:
    """Muat ``tools/reference/build.py``."""

    return _load_module("_autooffice_reference_build", BUILD_PATH)


def _check_module() -> ModuleType:
    """Muat ``tools/reference/check_ref.py``."""

    return _load_module("_autooffice_reference_check", CHECK_PATH)


@contextmanager
def _built_reference() -> Iterator[Path]:
    """Bangun reference sementara dan kembalikan path-nya."""

    build = _build_module()
    with tempfile.TemporaryDirectory(prefix="reference-contract-") as temporary:
        yield build.build_reference(BASE_PATH, Path(temporary) / "reference.docx")


def _xml_part(path: Path, name: str) -> etree._Element:
    """Baca satu part XML dari DOCX."""

    with zipfile.ZipFile(path) as archive:
        return etree.fromstring(archive.read(name))


def _styles(path: Path) -> dict[str, etree._Element]:
    """Peta ``styleId`` ke elemen ``w:style``."""

    root = _xml_part(path, "word/styles.xml")
    return {
        style.get(_tag("styleId")): style
        for style in root.findall(_tag("style"))
        if style.get(_tag("styleId")) is not None
    }


def _style(styles: dict[str, etree._Element], style_id: str) -> etree._Element:
    """Ambil style atau gagalkan kontrak."""

    element = styles.get(style_id)
    if element is None:
        raise AssertionError(f"style {style_id} tidak ditemukan")
    return element


def _property(element: etree._Element, local_name: str) -> etree._Element | None:
    """Ambil child properti pertama."""

    return element.find(_tag(local_name))


def _value(element: etree._Element | None, local_name: str) -> str | None:
    """Ambil atribut ``w:*`` dari elemen properti."""

    if element is None:
        return None
    value = element.get(_tag(local_name))
    return value if isinstance(value, str) else None


def _numbering(styles: dict[str, etree._Element], style_id: str) -> tuple[str, str]:
    """Kembalikan ``(numId, ilvl)`` dari ``w:numPr`` sebuah style."""

    ppr = _property(_style(styles, style_id), "pPr")
    num_pr = _property(ppr, "numPr") if ppr is not None else None
    num_id = _value(_property(num_pr, "numId") if num_pr is not None else None, "val")
    ilvl = _value(_property(num_pr, "ilvl") if num_pr is not None else None, "val")
    if num_id is None or ilvl is None:
        raise AssertionError(f"style {style_id} tidak memiliki numPr lengkap")
    return num_id, ilvl


def _assert_text_styles(styles: dict[str, etree._Element]) -> None:
    """Periksa style teks badan, kode, dan istilah asing."""

    normal = _style(styles, "Normal")
    normal_size = _value(_property(_property(normal, "rPr"), "sz"), "val")
    if normal_size != "24":
        raise AssertionError(f"Normal sz {normal_size}, diharapkan 24")

    source_code = _style(styles, "SourceCode")
    source_font = _property(_property(source_code, "rPr"), "rFonts")
    if _value(source_font, "ascii") != "Courier New":
        raise AssertionError("SourceCode tidak memakai Courier New")

    foreign = _style(styles, "ForeignTerm")
    if _property(_property(foreign, "rPr"), "i") is None:
        raise AssertionError("ForeignTerm tidak italic")


def _assert_heading_bindings(styles: dict[str, etree._Element]) -> None:
    """Periksa heading memakai satu numbering native bertingkat."""

    heading_num, heading_level = _numbering(styles, "Heading1")
    if (heading_num, heading_level) != ("1", "0"):
        raise AssertionError("Heading1 tidak memakai numbering level 1")
    for level in (2, 3):
        num_id, ilvl = _numbering(styles, f"Heading{level}")
        if (num_id, ilvl) != (heading_num, str(level - 1)):
            raise AssertionError(f"Heading{level} tidak memakai numbering induk")


def _assert_caption_styles(styles: dict[str, etree._Element]) -> None:
    """Periksa caption tabel dan gambar."""

    caption_ppr = _property(_style(styles, "TableCaption"), "pPr")
    if _value(_property(caption_ppr, "jc"), "val") != "left":
        raise AssertionError("TableCaption tidak rata kiri")
    if _property(caption_ppr, "keepNext") is None:
        raise AssertionError("TableCaption tidak memiliki keepNext")

    image_ppr = _property(_style(styles, "ImageCaption"), "pPr")
    if _value(_property(image_ppr, "jc"), "val") != "center":
        raise AssertionError("ImageCaption tidak rata tengah")


def _assert_toc_styles(styles: dict[str, etree._Element]) -> None:
    """Periksa style daftar isi dan judulnya."""

    toc_tabs = _property(_property(_style(styles, "TOC1"), "pPr"), "tabs")
    right_tab = toc_tabs.find(_tag("tab")) if toc_tabs is not None else None
    if _value(right_tab, "leader") != "dot":
        raise AssertionError("TOC1 tidak memakai tab pemandu titik")

    toc_ppr = _property(_style(styles, "TOCHeading"), "pPr")
    toc_num_pr = _property(toc_ppr, "numPr") if toc_ppr is not None else None
    toc_num_id = _value(
        _property(toc_num_pr, "numId") if toc_num_pr is not None else None,
        "val",
    )
    if toc_num_id != "0":
        raise AssertionError("TOCHeading tidak memakai numId 0")


def _assert_style_values(styles: dict[str, etree._Element]) -> None:
    """Periksa nilai inti style yang dipakai pipeline."""

    _assert_text_styles(styles)
    _assert_heading_bindings(styles)
    _assert_caption_styles(styles)
    _assert_toc_styles(styles)


def _abstract_for_num(numbering: etree._Element, num_id: str) -> etree._Element:
    """Cari ``w:abstractNum`` yang dirujuk sebuah ``w:num``."""

    abstract_id = None
    for num in numbering.findall(_tag("num")):
        if num.get(_tag("numId")) == num_id:
            abstract_id = _value(num.find(_tag("abstractNumId")), "val")
            break
    if abstract_id is None:
        raise AssertionError(f"numId {num_id} tidak ditemukan")
    for element in numbering.findall(_tag("abstractNum")):
        if element.get(_tag("abstractNumId")) == abstract_id:
            return element
    raise AssertionError(f"abstractNum {abstract_id} tidak ditemukan")


def _assert_numbering_levels(abstract: etree._Element) -> None:
    """Periksa teks, format, dan properti tiga level heading."""

    levels = {level.get(_tag("ilvl")): level for level in abstract.findall(_tag("lvl"))}
    expected = {
        "0": ("upperRoman", "BAB %1", "nothing"),
        "1": ("decimal", "%1.%2.", "tab"),
        "2": ("decimal", "%1.%2.%3.", "tab"),
    }
    for ilvl, (num_format, text, suffix) in expected.items():
        level = levels.get(ilvl)
        if level is None:
            raise AssertionError(f"level numbering {ilvl} tidak ditemukan")
        actual = (
            _value(level.find(_tag("numFmt")), "val"),
            _value(level.find(_tag("lvlText")), "val"),
            _value(level.find(_tag("suff")), "val"),
        )
        if actual != (num_format, text, suffix):
            raise AssertionError(f"level {ilvl} bernilai {actual}")
        if ilvl != "0" and level.find(_tag("isLgl")) is None:
            raise AssertionError(f"level {ilvl} tidak memakai isLgl")


def _numbering_contract() -> bool:
    """Periksa definisi level numbering heading dan binding style."""

    with _built_reference() as reference:
        styles = _styles(reference)
        num_id, _ = _numbering(styles, "Heading1")
        numbering = _xml_part(reference, "word/numbering.xml")
        abstract = _abstract_for_num(numbering, num_id)
        _assert_numbering_levels(abstract)
    return True


def _sect_pr(reference: Path) -> etree._Element:
    """Ambil ``w:sectPr`` dari part dokumen."""

    document = _xml_part(reference, "word/document.xml")
    sect_pr = document.find(f"{_tag('body')}/{_tag('sectPr')}")
    if sect_pr is None:
        raise AssertionError("sectPr tidak ditemukan")
    return sect_pr


def _assert_geometry(sect_pr: etree._Element) -> None:
    """Periksa ukuran A4, margin 4/3/4/3, dan ``titlePg``."""

    page_size = sect_pr.find(_tag("pgSz"))
    if page_size is None or _value(page_size, "w") != "11906":
        raise AssertionError("pgSz bukan A4")
    if _value(page_size, "h") != "16838":
        raise AssertionError("pgSz bukan A4")
    page_margin = sect_pr.find(_tag("pgMar"))
    if page_margin is None:
        raise AssertionError("pgMar tidak ditemukan")
    margins = tuple(_value(page_margin, side) for side in ("top", "right", "bottom", "left"))
    if margins != ("2268", "1701", "1701", "2268"):
        raise AssertionError(f"pgMar tidak sesuai: {margins}")
    if sect_pr.find(_tag("titlePg")) is None:
        raise AssertionError("titlePg tidak ditemukan")


def _footer_references(sect_pr: etree._Element) -> dict[str | None, str | None]:
    """Kembalikan peta peran footer ke relationship id."""

    references = {
        item.get(_tag("type")): item.get(f"{{{R}}}id")
        for item in sect_pr.findall(_tag("footerReference"))
    }
    if set(references) != FOOTER_ROLES:
        raise AssertionError(f"footerReference tidak lengkap: {references}")
    return references


def _assert_footer_parts(reference: Path, references: dict[str | None, str | None]) -> None:
    """Periksa relationship, content type, dan isi tiga footer."""

    relationships = _xml_part(reference, "word/_rels/document.xml.rels")
    targets = {
        item.get("Id"): item.get("Target")
        for item in relationships
        if item.get("Type", "").endswith("/footer")
    }
    with zipfile.ZipFile(reference) as archive:
        content_types = etree.fromstring(archive.read("[Content_Types].xml"))
        overrides = {item.get("PartName") for item in content_types.findall(f"{{{CT_NS}}}Override")}
        for role, relationship_id in references.items():
            target = targets.get(relationship_id)
            if target is None or f"word/{target}" not in archive.namelist():
                raise AssertionError(f"footer {role} tidak menunjuk part yang ada")
            if f"/word/{target}" not in overrides:
                raise AssertionError(f"footer {role} tidak terdaftar di content types")
        for role in ("default", "first"):
            data = archive.read(f"word/{targets[references[role]]}").decode("utf-8")
            if " PAGE " not in data:
                raise AssertionError(f"footer {role} tidak memuat field PAGE")
        empty = archive.read(f"word/{targets[references['even']]}").decode("utf-8")
        if " PAGE " in empty:
            raise AssertionError("footer even tidak kosong")


def _footer_contract() -> bool:
    """Periksa tiga footer, field ``PAGE``, geometri, dan ``titlePg``."""

    with _built_reference() as reference:
        sect_pr = _sect_pr(reference)
        _assert_geometry(sect_pr)
        references = _footer_references(sect_pr)
        _assert_footer_parts(reference, references)
    return True


def _drift_reference(source: Path, target: Path) -> None:
    """Salin reference sambil mengubah margin kiri pada ``document.xml``."""

    with (
        zipfile.ZipFile(source) as source_archive,
        zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as target_archive,
    ):
        for info in source_archive.infolist():
            data = source_archive.read(info.filename)
            if info.filename == "word/document.xml":
                root = etree.fromstring(data)
                page_margin = root.find(f".//{_tag('pgMar')}")
                if page_margin is None:
                    raise AssertionError("pgMar tidak ditemukan pada reference")
                page_margin.set(_tag("left"), "2270")
                data = etree.tostring(root, encoding="UTF-8", xml_declaration=True)
            target_archive.writestr(info, data)


def _rebuild_is_identical() -> bool:
    """Bangun dua kali dan bandingkan byte keluaran."""

    build = _build_module()
    with tempfile.TemporaryDirectory(prefix="reference-rebuild-") as temporary:
        directory = Path(temporary)
        first = Path(build.build_reference(BASE_PATH, directory / "first.docx"))
        second = Path(build.build_reference(BASE_PATH, directory / "second.docx"))
        return first.read_bytes() == second.read_bytes()


def _style_contract_matches() -> bool:
    """Bangun reference lalu periksa style inti."""

    with _built_reference() as reference:
        styles = _styles(reference)
        missing = sorted(REQUIRED_STYLE_IDS - set(styles))
        if missing:
            raise AssertionError(f"style wajib tidak ditemukan: {', '.join(missing)}")
        _assert_style_values(styles)
    return True


def _numbering_contract_matches() -> bool:
    """Bangun reference lalu periksa numbering heading."""

    return _numbering_contract()


def _footer_reference_matches() -> bool:
    """Bangun reference lalu periksa footer dan geometri halaman."""

    return _footer_contract()


def _drift_is_detected() -> None:
    """Pastikan perubahan manual pada reference terdeteksi sebagai drift."""

    check = _check_module()
    with tempfile.TemporaryDirectory(prefix="reference-drift-") as temporary:
        drifted = Path(temporary) / "drifted.docx"
        _drift_reference(REFERENCE_PATH, drifted)
        differences, _ = check.check_reference(drifted)
        if not differences:
            raise AssertionError("drift tidak terdeteksi")
        raise ValueError("REF-DRIFT")


def _missing_input_is_rejected() -> None:
    """Pastikan base reference yang hilang ditolak dengan ``REF-INPUT``."""

    build = _build_module()
    with tempfile.TemporaryDirectory(prefix="reference-input-") as temporary:
        missing = REFERENCE_DIR / "missing-base.docx"
        try:
            build.build_reference(missing, Path(temporary) / "output.docx")
        except FileNotFoundError as error:
            if getattr(error, "code", None) != "REF-INPUT":
                raise AssertionError("error input tidak memakai REF-INPUT") from error
            raise
        raise AssertionError("base reference yang hilang tidak ditolak")


def _check_reference_reports_clean() -> bool:
    """Pastikan ``check_ref`` menerima reference tersimpan tanpa drift."""

    check = _check_module()
    differences, part_count = check.check_reference(REFERENCE_PATH)
    if differences:
        return False
    return bool(part_count)


def _drift_invariant() -> bool:
    """Invarian drift: mengubah reference harus memunculkan ValueError."""

    try:
        _drift_is_detected()
    except ValueError:
        return True
    return False


CONTRACT = Contract(
    lane="1.4-reference-final",
    scope=("tools/reference/**",),
    implemented=True,
    invariants=(
        Invariant("rebuild_identical", _rebuild_is_identical),
        Invariant("drift_detected", _drift_invariant),
    ),
    error_codes=("REF-INPUT", "REF-BUILD", "REF-DRIFT", "REF-VERIFY"),
    budget_ms=500,
    config=(),
    literals=(),
    cases=(
        Case("rebuild_is_identical", _rebuild_is_identical, True),
        Case("style_contract_matches", _style_contract_matches, True),
        Case("numbering_contract_matches", _numbering_contract_matches, True),
        Case("footer_reference_matches", _footer_reference_matches, True),
        Case("drift_is_detected", _drift_is_detected, ValueError, "REF-DRIFT"),
        Case(
            "missing_input_is_rejected",
            _missing_input_is_rejected,
            FileNotFoundError,
            "REF-INPUT",
        ),
        Case("check_reference_reports_clean", _check_reference_reports_clean, True),
    ),
)
