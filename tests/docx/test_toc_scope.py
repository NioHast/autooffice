"""Tes cakupan stage ``toc``: TOC utama saja dan style judul dari format."""

import html
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree

from autooffice.docx.errors import StageError
from autooffice.docx.package.fields import (
    FieldError,
    FieldKind,
    FieldScan,
    field_instruction,
    insert_toc,
    iter_fields,
    scan_fields_in_root,
)
from autooffice.docx.package.package import (
    CONTENT_TYPES_PART,
    DOCUMENT_PART,
    PACKAGE_RELS_PART,
    REL_TYPE_OFFICE_DOCUMENT,
    REL_TYPE_STYLES,
    DocumentPackage,
)
from autooffice.docx.package.paragraphs import paragraph_text
from autooffice.docx.package.xml import qn
from autooffice.docx.stages.toc import TocStage

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

RELS_CONTENT_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
DOCUMENT_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
STYLES_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"


def _styles_xml(tab_pos: int = 9026) -> bytes:
    styles = [
        '<w:style w:type="paragraph" w:styleId="Normal"><w:name w:val="Normal"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCHeading">'
        '<w:name w:val="TOC Heading"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="JudulDaftar">'
        '<w:name w:val="Judul Daftar"/>'
        '<w:pPr><w:jc w:val="left"/></w:pPr>'
        '<w:rPr><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
        "</w:style>",
        '<w:style w:type="character" w:styleId="TOCCharacter">'
        '<w:name w:val="TOC Character"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCWithOutline">'
        '<w:name w:val="TOC With Outline"/>'
        '<w:pPr><w:outlineLvl w:val="5"/></w:pPr></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCBasedOnHeading">'
        '<w:name w:val="TOC Based On Heading"/>'
        '<w:basedOn w:val="Heading1"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCInheritedOutline">'
        '<w:name w:val="TOC Inherited Outline"/>'
        '<w:basedOn w:val="TOCWithOutline"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCRecursiveA">'
        '<w:name w:val="TOC Recursive A"/>'
        '<w:basedOn w:val="TOCRecursiveB"/></w:style>',
        '<w:style w:type="paragraph" w:styleId="TOCRecursiveB">'
        '<w:name w:val="TOC Recursive B"/>'
        '<w:basedOn w:val="TOCRecursiveA"/></w:style>',
    ]
    for level in range(1, 4):
        based_on = "Normal" if level == 1 else f"TOC{level - 1}"
        styles.append(
            f'<w:style w:type="paragraph" w:styleId="TOC{level}">'
            f'<w:name w:val="toc {level}"/><w:basedOn w:val="{based_on}"/>'
            f"<w:pPr><w:tabs>"
            f'<w:tab w:val="right" w:leader="dot" w:pos="{tab_pos}"/>'
            "</w:tabs></w:pPr></w:style>"
        )
    return f'<w:styles xmlns:w="{W_NS}">{"".join(styles)}</w:styles>'.encode()


def _content_types() -> bytes:
    return (
        f'<Types xmlns="{CT_NS}">'
        f'<Default Extension="rels" ContentType="{RELS_CONTENT_TYPE}"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/{DOCUMENT_PART}" ContentType="{DOCUMENT_CONTENT_TYPE}"/>'
        f'<Override PartName="/word/styles.xml" ContentType="{STYLES_CONTENT_TYPE}"/>'
        "</Types>"
    ).encode()


def _package_rels() -> bytes:
    return (
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId1" Type="{REL_TYPE_OFFICE_DOCUMENT}" '
        f'Target="{DOCUMENT_PART}"/>'
        "</Relationships>"
    ).encode()


def _document_rels() -> bytes:
    return (
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId2" Type="{REL_TYPE_STYLES}" Target="styles.xml"/>'
        "</Relationships>"
    ).encode()


def _page_geometry() -> str:
    return (
        "<w:sectPr>"
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
        'w:left="1440" w:header="720" w:footer="720"/>'
        "</w:sectPr>"
    )


def _paragraph(text: str = "", *, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{html.escape(style)}"/></w:pPr>' if style else ""
    runs = f"<w:r><w:t>{html.escape(text)}</w:t></w:r>" if text else ""
    return f"<w:p>{ppr}{runs}</w:p>"


def _complex_field_paragraph(instruction: str, result: str = "") -> str:
    result_run = f"<w:r><w:t>{html.escape(result)}</w:t></w:r>" if result else ""
    return (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve"> {html.escape(instruction)} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"{result_run}"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        "</w:p>"
    )


def _gallery_sdt(content: str = "") -> str:
    return (
        '<w:sdt><w:sdtPr><w:docPartGallery w:val="Table of Contents"/></w:sdtPr>'
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt>"
    )


def _sdt_ids(root) -> list[str]:
    identifiers: list[str] = []
    for sdt in root.iter(qn("w:sdt")):
        pr = sdt.find(qn("w:sdtPr"))
        identifier = pr.find(qn("w:id")) if pr is not None else None
        if identifier is not None:
            identifiers.append(identifier.get(qn("w:val")) or "")
    return identifiers


def _write_package(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "toc-scope.docx"
    document = (
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
        f"<w:body>{body}{_page_geometry()}</w:body></w:document>"
    ).encode()
    entries = {
        CONTENT_TYPES_PART: _content_types(),
        PACKAGE_RELS_PART: _package_rels(),
        DOCUMENT_PART: document,
        "word/_rels/document.xml.rels": _document_rels(),
        "word/styles.xml": _styles_xml(),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)
    return path


def _ctx(package: DocumentPackage, *, heading_style: str = "TOCHeading") -> SimpleNamespace:
    return SimpleNamespace(
        package=package,
        structure=SimpleNamespace(toc=True),
        format=SimpleNamespace(
            page=SimpleNamespace(
                size="A4",
                orientation="portrait",
                margins=SimpleNamespace(left=1440, right=1440),
            ),
            toc_heading=SimpleNamespace(heading_style=heading_style),
        ),
        dry_run=False,
    )


def _toc_sdts(root) -> list:
    found = []
    for sdt in root.iter(qn("w:sdt")):
        pr = sdt.find(qn("w:sdtPr"))
        if pr is None:
            continue
        gallery = pr.find(".//" + qn("w:docPartGallery"))
        if gallery is not None and gallery.get(qn("w:val")) == "Table of Contents":
            found.append(sdt)
    return found


def _title_paragraph(sdt):
    content = sdt.find(qn("w:sdtContent"))
    assert content is not None
    for paragraph in content:
        if paragraph.tag == qn("w:p") and paragraph_text(paragraph).strip():
            return paragraph
    raise AssertionError("paragraf judul tidak ditemukan")


def _pstyle_id(paragraph) -> str | None:
    style = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
    return None if style is None else style.get(qn("w:val"))


def _toc_titles(root) -> list[str]:
    return [paragraph_text(_title_paragraph(sdt)).strip() for sdt in _toc_sdts(root)]


def _add_title_direct_formatting(sdt) -> None:
    """Tambahkan direct formatting kanonis ``TOCHeading`` untuk fixture replay."""

    title = _title_paragraph(sdt)
    ppr = title.find(qn("w:pPr"))
    assert ppr is not None
    if ppr.find(qn("w:jc")) is None:
        jc = etree.SubElement(ppr, qn("w:jc"))
        jc.set(qn("w:val"), "center")
    if ppr.find(qn("w:outlineLvl")) is None:
        outline = etree.SubElement(ppr, qn("w:outlineLvl"))
        outline.set(qn("w:val"), "9")
    run = title.find(qn("w:r"))
    assert run is not None
    if run.find(qn("w:rPr")) is not None:
        return
    rpr = etree.Element(qn("w:rPr"))
    etree.SubElement(rpr, qn("w:b"))
    sz = etree.SubElement(rpr, qn("w:sz"))
    sz.set(qn("w:val"), "24")
    sz_cs = etree.SubElement(rpr, qn("w:szCs"))
    sz_cs.set(qn("w:val"), "24")
    run.insert(0, rpr)


def _build_document_with_lists(package: DocumentPackage) -> None:
    insert_toc(package, title="DAFTAR ISI")
    insert_toc(
        package,
        title="DAFTAR TABEL",
        caption="Tabel",
        keep_existing=True,
        page_break_before=True,
    )
    insert_toc(
        package,
        title="DAFTAR GAMBAR",
        caption="Gambar",
        keep_existing=True,
        page_break_before=True,
    )


def test_toc_stage_replaces_main_toc_and_keeps_both_lists(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    _build_document_with_lists(package)
    root = package.xml(DOCUMENT_PART)
    _add_title_direct_formatting(_toc_sdts(root)[0])
    assert len(_toc_sdts(root)) == 3
    assert _toc_titles(root) == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]

    ctx = _ctx(package)
    first = TocStage().run(ctx)

    assert first.changed is True
    assert len(_toc_sdts(root)) == 3
    assert _toc_titles(root) == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 3
    main = [value for value in instructions if "\\c" not in value]
    assert len(main) == 1
    assert "\\o" in main[0]
    assert any('\\c "Tabel"' in value for value in instructions)
    assert any('\\c "Gambar"' in value for value in instructions)

    second = TocStage().run(ctx)
    assert second.changed is False
    assert len(_toc_sdts(root)) == 3
    assert _toc_titles(root) == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]


def test_toc_stage_uses_configured_heading_style(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    TocStage().run(_ctx(package, heading_style="JudulDaftar"))

    sdt = _toc_sdts(package.xml(DOCUMENT_PART))[0]
    title = _title_paragraph(sdt)
    assert _pstyle_id(title) == "JudulDaftar"
    ppr = title.find(qn("w:pPr"))
    assert ppr is not None
    assert ppr.find(qn("w:jc")) is None
    assert ppr.find(qn("w:outlineLvl")) is None
    for run in title.findall(qn("w:r")):
        rpr = run.find(qn("w:rPr"))
        if rpr is None:
            continue
        for tag in ("w:b", "w:bCs", "w:sz", "w:szCs"):
            assert rpr.find(qn(tag)) is None


def test_toc_stage_rejects_missing_heading_style(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    with pytest.raises(StageError) as caught:
        TocStage().run(_ctx(package, heading_style="GayaTidakAda"))

    assert caught.value.code == "TOC-STYLE"


def test_toc_stage_tolerates_malformed_field(tmp_path: Path) -> None:
    valid = _complex_field_paragraph('TOC \\o "1-3"', "Lama")
    malformed = (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        "<w:r><w:instrText> PAGE </w:instrText></w:r>"
        "</w:p>"
    )
    path = _write_package(tmp_path, valid + malformed + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    result = TocStage().run(_ctx(package))

    assert result.status == "ok"
    assert result.metrics["toc_fields"] == 1
    assert result.metrics["toc_fields_malformed"] == 1
    assert result.warnings
    root = package.xml(DOCUMENT_PART)
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert "Lama" not in texts
    assert len(_toc_sdts(root)) == 1


def test_insert_toc_caption_replaces_existing_list_sdt(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")
    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 1
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "Tabel"' in instructions[0]


def test_insert_toc_replaces_main_toc_inside_wrapper_in_place(tmp_path: Path) -> None:
    wrapper = (
        "<w:sdt><w:sdtContent>"
        + _paragraph("DAFTAR ISI", style="TOCHeading")
        + _complex_field_paragraph('TOC \\o "1-3"', "Entri lama")
        + _paragraph("Pengantar")
        + "</w:sdtContent></w:sdt>"
    )
    path = _write_package(tmp_path, wrapper + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    assert body is not None
    host = body.find(qn("w:sdt"))
    assert host is not None
    original_index = body.index(host)

    insert_toc(package, title="DAFTAR ISI")

    replacements = [sdt for sdt in _toc_sdts(root) if sdt.getparent() is body]
    assert len(replacements) == 1
    assert body.index(replacements[0]) == original_index
    assert host.getparent() is body
    host_paragraphs = [paragraph_text(p).strip() for p in host.iter(qn("w:p"))]
    assert "Pengantar" in host_paragraphs
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert texts.count("DAFTAR ISI") == 1


def test_insert_toc_preserves_gallery_wrapper_with_extra_content(tmp_path: Path) -> None:
    gallery = _gallery_sdt(
        _paragraph("DAFTAR ISI", style="TOCHeading")
        + _complex_field_paragraph('TOC \\o "1-3"', "Entri lama")
        + _paragraph("Pengantar")
    )
    path = _write_package(tmp_path, gallery + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    assert body is not None
    host = body.find(qn("w:sdt"))
    assert host is not None
    original_index = body.index(host)

    insert_toc(package, title="DAFTAR ISI")

    assert host.getparent() is body
    host_paragraphs = [paragraph_text(p).strip() for p in host.iter(qn("w:p"))]
    assert "Pengantar" in host_paragraphs
    assert "Entri lama" not in host_paragraphs
    replacements = [sdt for sdt in _toc_sdts(root) if sdt.getparent() is body]
    assert len(replacements) == 2
    assert body.index(replacements[0]) == original_index
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert texts.count("DAFTAR ISI") == 1


def test_insert_toc_removes_malformed_main_toc_sdt(tmp_path: Path) -> None:
    malformed = (
        '<w:sdt><w:sdtPr><w:docPartGallery w:val="Table of Contents"/></w:sdtPr>'
        "<w:sdtContent><w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> TOC \\o "1-3" </w:instrText></w:r>'
        "</w:p></w:sdtContent></w:sdt>"
    )
    path = _write_package(
        tmp_path,
        malformed + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    old = _toc_sdts(root)[0]

    insert_toc(package, title="DAFTAR ISI", gap_after_title=False)

    replacements = _toc_sdts(root)
    assert len(replacements) == 1
    assert replacements[0] is not old


def test_insert_toc_caption_preserves_non_gallery_wrapper_content(tmp_path: Path) -> None:
    wrapper = (
        "<w:sdt><w:sdtContent>"
        + _paragraph("Pengantar")
        + _complex_field_paragraph('TOC \\c "Tabel"', "Tabel 1")
        + "</w:sdtContent></w:sdt>"
    )
    path = _write_package(tmp_path, wrapper + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")

    root = package.xml(DOCUMENT_PART)
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert "Pengantar" in texts
    assert "Tabel 1" not in texts
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "Tabel"' in instructions[0]


@pytest.mark.parametrize(
    "content",
    ["", _paragraph("DAFTAR ISI", style="TOCHeading")],
)
def test_insert_toc_removes_empty_gallery_toc_sdt(tmp_path: Path, content: str) -> None:
    path = _write_package(
        tmp_path,
        _gallery_sdt(content) + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    old = _toc_sdts(root)[0]

    insert_toc(package, title="DAFTAR ISI")

    replacements = _toc_sdts(root)
    assert len(replacements) == 1
    assert replacements[0] is not old


def test_insert_toc_preserves_gallery_list_sdt(tmp_path: Path) -> None:
    list_sdt = _gallery_sdt(_complex_field_paragraph('TOC \\c "Tabel"', "Tabel 1"))
    path = _write_package(
        tmp_path,
        list_sdt + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI")

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 2
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 2
    assert any('\\c "Tabel"' in value for value in instructions)


def test_insert_toc_caption_normalizes_case_and_spacing(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR TABEL", caption="  Tabel   Lampiran ")
    first_instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(first_instructions) == 1
    assert '\\c "Tabel Lampiran"' in first_instructions[0]

    insert_toc(package, title="DAFTAR TABEL", caption="tabel lampiran")

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 1
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "tabel lampiran"' in instructions[0]


def test_insert_toc_caption_rejects_non_string(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    with pytest.raises(FieldError):
        insert_toc(package, title="DAFTAR TABEL", caption=123)  # type: ignore[arg-type]


def test_insert_toc_caption_escapes_backslash_and_quote(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    caption = 'Tabel \\ Bagian "A"'

    insert_toc(package, title="DAFTAR TABEL", caption=caption)
    insert_toc(package, title="DAFTAR TABEL", caption=f"  {caption}  ")

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 1
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "Tabel \\\\ Bagian \\"A\\""' in instructions[0]


def test_insert_toc_caption_removes_matching_fields_outside_sdt(tmp_path: Path) -> None:
    complex_field = _complex_field_paragraph('TOC \\c "Tabel"', "Lama 1")
    simple_field = (
        '<w:p><w:fldSimple w:instr="TOC \\c &quot;Tabel&quot;">'
        "<w:r><w:t>Lama 2</w:t></w:r></w:fldSimple></w:p>"
    )
    path = _write_package(
        tmp_path,
        complex_field + simple_field + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")

    root = package.xml(DOCUMENT_PART)
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert "Lama 1" not in texts
    assert "Lama 2" not in texts
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "Tabel"' in instructions[0]


@pytest.mark.parametrize(
    "style_id",
    [
        "Heading1",
        "TOCCharacter",
        "TOCWithOutline",
        "TOCBasedOnHeading",
        "TOCInheritedOutline",
        "TOCRecursiveA",
    ],
)
def test_toc_stage_rejects_invalid_heading_style(tmp_path: Path, style_id: str) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    with pytest.raises(StageError) as caught:
        TocStage().run(_ctx(package, heading_style=style_id))

    assert caught.value.code == "TOC-STYLE"
    assert style_id in caught.value.message


def test_insert_toc_ignores_malformed_main_field_outside_sdt(tmp_path: Path) -> None:
    malformed = (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> TOC \\o "1-3" </w:instrText></w:r>'
        "</w:p>"
    )
    path = _write_package(tmp_path, malformed + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI", gap_after_title=False)

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 1
    instructions = [node.text or "" for node in root.iter(qn("w:instrText"))]
    assert any('TOC \\o "1-3"' in value for value in instructions)
    body = root.find(qn("w:body"))
    assert body is not None
    scan = scan_fields_in_root(body)
    assert isinstance(scan, FieldScan)
    assert scan.malformed == 1
    assert len(scan.fields) == 1


def test_insert_toc_preserves_malformed_gallery_list_sdt(tmp_path: Path) -> None:
    malformed = (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText> TOC \\c "Tabel" </w:instrText></w:r>'
        "</w:p>"
    )
    path = _write_package(
        tmp_path,
        _gallery_sdt(malformed) + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI", gap_after_title=False)

    assert len(_toc_sdts(package.xml(DOCUMENT_PART))) == 2


def test_insert_toc_generates_unique_sdt_ids(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI")
    insert_toc(package, title="DAFTAR TABEL", caption="Tabel", keep_existing=True)
    insert_toc(package, title="DAFTAR GAMBAR", caption="Gambar", keep_existing=True)

    identifiers = _sdt_ids(package.xml(DOCUMENT_PART))
    assert len(identifiers) == 3
    assert len(set(identifiers)) == 3


def test_package_exports_list_toc_instruction_helper() -> None:
    from autooffice.docx.package import is_list_toc_instruction as exported
    from autooffice.docx.package.fields import is_list_toc_instruction as direct

    assert exported is direct


def test_tolerant_cleanup_removes_valid_toc_beside_malformed_field(tmp_path: Path) -> None:
    valid = _complex_field_paragraph('TOC \\o "1-3"', "Lama")
    malformed = (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        "<w:r><w:instrText> PAGE </w:instrText></w:r>"
        "</w:p>"
    )
    path = _write_package(tmp_path, valid + malformed + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI", gap_after_title=False)

    root = package.xml(DOCUMENT_PART)
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert "Lama" not in texts
    assert len(_toc_sdts(root)) == 1
    body = root.find(qn("w:body"))
    assert body is not None
    scan = scan_fields_in_root(body)
    assert scan.malformed == 1
    assert len(scan.fields) == 1


def test_insert_toc_caption_with_before_replaces_existing_list(tmp_path: Path) -> None:
    anchor = _paragraph("PENANDA")
    path = _write_package(tmp_path, anchor + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    assert body is not None
    before = body[0]
    original_index = body.index(before)

    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")
    insert_toc(package, title="DAFTAR TABEL", caption="Tabel", before=before)

    replacements = _toc_sdts(root)
    assert len(replacements) == 1
    assert body.index(replacements[0]) == original_index
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 1
    assert '\\c "Tabel"' in instructions[0]


def test_insert_toc_removes_title_immediately_before_host(tmp_path: Path) -> None:
    title = _paragraph("DAFTAR ISI", style="TOCHeading")
    host = (
        "<w:sdt><w:sdtContent>"
        + _complex_field_paragraph('TOC \\o "1-3"', "Entri lama")
        + "</w:sdtContent></w:sdt>"
    )
    path = _write_package(tmp_path, title + host + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    assert body is not None
    old_title = body[0]

    insert_toc(package, title="DAFTAR ISI")

    assert old_title.getparent() is None
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert texts.count("DAFTAR ISI") == 1


def test_insert_toc_keeps_title_separated_from_host_by_blank(tmp_path: Path) -> None:
    title = _paragraph("DAFTAR ISI", style="TOCHeading")
    host = (
        "<w:sdt><w:sdtContent>"
        + _complex_field_paragraph('TOC \\o "1-3"', "Entri lama")
        + "</w:sdtContent></w:sdt>"
    )
    path = _write_package(
        tmp_path,
        title + _paragraph() + host + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)
    root = package.xml(DOCUMENT_PART)
    body = root.find(qn("w:body"))
    assert body is not None
    old_title = body[0]

    insert_toc(package, title="DAFTAR ISI")

    assert old_title.getparent() is body
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert texts.count("DAFTAR ISI") == 2


def test_insert_toc_preserves_unrelated_body_title(tmp_path: Path) -> None:
    main = _complex_field_paragraph('TOC \\o "1-3"', "Lama")
    unrelated = _paragraph("DAFTAR ISI", style="TOCHeading")
    path = _write_package(
        tmp_path,
        main + _paragraph("BAB I", style="Heading1") + unrelated,
    )
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI")

    root = package.xml(DOCUMENT_PART)
    texts = [paragraph_text(p).strip() for p in root.iter(qn("w:p"))]
    assert texts.count("DAFTAR ISI") == 2


def test_insert_toc_caption_removes_empty_gallery_toc_sdt(tmp_path: Path) -> None:
    empty = _gallery_sdt()
    title_only = _gallery_sdt(_paragraph("DAFTAR ISI", style="TOCHeading"))
    path = _write_package(
        tmp_path,
        empty + title_only + _paragraph("BAB I", style="Heading1"),
    )
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR TABEL", caption="Tabel")

    assert len(_toc_sdts(package.xml(DOCUMENT_PART))) == 1


def test_insert_toc_public_api_validates_heading_style(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    with pytest.raises(FieldError) as caught:
        insert_toc(package, title="DAFTAR ISI", heading_style="GayaTidakAda")

    assert caught.value.code == "TOC-STYLE"
    assert "GayaTidakAda" in caught.value.message


def test_insert_toc_identical_tocs_get_distinct_ids(tmp_path: Path) -> None:
    path = _write_package(tmp_path, _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(
        package,
        title="DAFTAR TABEL",
        caption="Tabel",
        keep_existing=True,
    )
    insert_toc(
        package,
        title="DAFTAR TABEL",
        caption="Tabel",
        keep_existing=True,
    )

    identifiers = _sdt_ids(package.xml(DOCUMENT_PART))
    assert len(identifiers) == 2
    assert len(set(identifiers)) == 2


def test_insert_toc_main_preserves_mixed_gallery_list(tmp_path: Path) -> None:
    mixed = _gallery_sdt(
        _paragraph("DAFTAR ISI", style="TOCHeading")
        + _complex_field_paragraph('TOC \\o "1-3"', "Entri lama")
        + _complex_field_paragraph('TOC \\c "Tabel"', "Tabel 1")
    )
    path = _write_package(tmp_path, mixed + _paragraph("BAB I", style="Heading1"))
    package = DocumentPackage.load(path)

    insert_toc(package, title="DAFTAR ISI")

    root = package.xml(DOCUMENT_PART)
    assert len(_toc_sdts(root)) == 2
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert len(instructions) == 2
    assert any('\\c "Tabel"' in value for value in instructions)
    assert any("\\o" in value for value in instructions)
