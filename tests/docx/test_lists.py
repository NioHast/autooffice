"""Tes unit stage ``lists``: field daftar, field ``SEQ`` caption, idempotensi."""

import html
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from ruamel.yaml import YAML

from autooffice.docx import paths
from autooffice.docx.config import load_format
from autooffice.docx.errors import StageError
from autooffice.docx.package.fields import (
    FieldKind,
    field_instruction,
    insert_seq,
    insert_tc_field,
    insert_toc,
    is_list_toc_instruction,
    iter_fields,
    iter_fields_in_paragraph,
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
from autooffice.docx.package.paragraphs import paragraph_style_id, paragraph_text
from autooffice.docx.package.xml import qn, sha256_c14n
from autooffice.docx.pipeline import StageName, canonical_prefix
from autooffice.docx.stages import lists as lists_module
from autooffice.docx.stages.lists import LIST_ENTRY_STYLE_ID, ListsStage

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

RELS_CONTENT_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
DOCUMENT_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
STYLES_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"

STYLES_XML = (
    f'<w:styles xmlns:w="{W_NS}">'
    '<w:style w:type="paragraph" w:styleId="Normal">'
    '<w:name w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Heading1">'
    '<w:name w:val="heading 1"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="TableCaption">'
    '<w:name w:val="Table Caption"/><w:basedOn w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="ImageCaption">'
    '<w:name w:val="Image Caption"/><w:basedOn w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="TOCHeading">'
    '<w:name w:val="TOC Heading"/><w:basedOn w:val="Normal"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="TOC1">'
    '<w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>'
    "<w:pPr>"
    '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9026"/></w:tabs>'
    '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/>'
    '<w:ind w:left="0" w:right="0" w:firstLine="0"/>'
    '<w:jc w:val="left"/>'
    "</w:pPr>"
    "<w:rPr>"
    '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
    '<w:b w:val="0"/><w:bCs w:val="0"/><w:color w:val="000000"/>'
    '<w:sz w:val="24"/><w:szCs w:val="24"/>'
    "</w:rPr>"
    "</w:style>"
    '<w:style w:type="paragraph" w:styleId="TableofFigures">'
    '<w:name w:val="table of figures"/><w:basedOn w:val="Normal"/>'
    '<w:next w:val="Normal"/>'
    "<w:pPr>"
    '<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9026"/></w:tabs>'
    '<w:spacing w:before="0" w:after="0" w:line="360" w:lineRule="auto"/>'
    '<w:ind w:left="0" w:right="0" w:firstLine="0"/>'
    '<w:jc w:val="left"/>'
    "</w:pPr>"
    "<w:rPr>"
    '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
    '<w:b w:val="0"/><w:bCs w:val="0"/><w:color w:val="000000"/>'
    '<w:sz w:val="24"/><w:szCs w:val="24"/>'
    "</w:rPr>"
    "</w:style>"
    "</w:styles>"
).encode()

SECT_PR = (
    "<w:sectPr>"
    '<w:pgSz w:w="11906" w:h="16838"/>'
    '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
    'w:left="1440" w:header="720" w:footer="720"/>'
    "</w:sectPr>"
)
CONTENT_WIDTH = 11906 - 1440 - 1440


def _content_types() -> bytes:
    return (
        f'<Types xmlns="{CT_NS}">'
        f'<Default Extension="rels" ContentType="{RELS_CONTENT_TYPE}"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/{DOCUMENT_PART}" '
        f'ContentType="{DOCUMENT_CONTENT_TYPE}"/>'
        '<Override PartName="/word/styles.xml" '
        f'ContentType="{STYLES_CONTENT_TYPE}"/>'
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
        f'<Relationship Id="rId2" Type="{REL_TYPE_STYLES}" '
        'Target="styles.xml"/>'
        "</Relationships>"
    ).encode()


def _paragraph(text: str = "", *, style: str | None = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{html.escape(style)}"/></w:pPr>' if style else ""
    runs = f"<w:r><w:t>{html.escape(text)}</w:t></w:r>" if text else ""
    return f"<w:p>{ppr}{runs}</w:p>"


def _table_2col(rows: list[tuple[str, str]]) -> str:
    grid = '<w:gridCol w:w="4000"/><w:gridCol w:w="4000"/>'
    body = "".join(
        "<w:tr>" + "".join(f"<w:tc><w:tcPr/>{_paragraph(cell)}</w:tc>" for cell in row) + "</w:tr>"
        for row in rows
    )
    return f"<w:tbl><w:tblPr/><w:tblGrid>{grid}</w:tblGrid>{body}</w:tbl>"


def _document(body: str, *, sect_pr: str = SECT_PR) -> bytes:
    return (
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
        f"<w:body>{body}{sect_pr}</w:body></w:document>"
    ).encode()


def _write_package(
    tmp_path: Path,
    body: str,
    *,
    name: str = "lists.docx",
    sect_pr: str = SECT_PR,
    styles: bytes = STYLES_XML,
) -> Path:
    path = tmp_path / name
    entries = {
        CONTENT_TYPES_PART: _content_types(),
        PACKAGE_RELS_PART: _package_rels(),
        DOCUMENT_PART: _document(body, sect_pr=sect_pr),
        "word/_rels/document.xml.rels": _document_rels(),
        "word/styles.xml": styles,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for entry_name, data in entries.items():
            archive.writestr(entry_name, data)
    return path


def _a4_page() -> SimpleNamespace:
    return SimpleNamespace(
        size="A4",
        orientation="portrait",
        margins=SimpleNamespace(top=1440, right=1440, bottom=1440, left=1440),
    )


def _ctx(
    package: DocumentPackage,
    *,
    tables: bool = True,
    figures: bool = True,
    equations: bool = False,
    abbreviations: bool = False,
    appendices: bool = False,
    page: SimpleNamespace | None = None,
    document_body: str | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        package=package,
        document=SimpleNamespace(body=document_body),
        structure=SimpleNamespace(
            toc=True,
            lists=SimpleNamespace(
                tables=tables,
                figures=figures,
                equations=equations,
                abbreviations=abbreviations,
                appendices=appendices,
            ),
        ),
        format=SimpleNamespace(
            captions=SimpleNamespace(
                table=SimpleNamespace(label="Tabel", separator=" "),
                figure=SimpleNamespace(label="Gambar", separator=" "),
            ),
            page=page,
        ),
        options=SimpleNamespace(),
        dry_run=False,
    )


def _body(package: DocumentPackage):
    body = package.xml(DOCUMENT_PART).find(qn("w:body"))
    assert body is not None
    return body


def _toc_sdts(package: DocumentPackage):
    return [
        child for child in _body(package) if isinstance(child.tag, str) and child.tag == qn("w:sdt")
    ]


def _sdt_title(sdt) -> str:
    return " ".join("".join(paragraph_text(item) for item in sdt.iter(qn("w:p"))).split())


def _sdt_heading(sdt):
    content = sdt.find(qn("w:sdtContent"))
    assert content is not None
    return content.find(qn("w:p"))


def _has_page_break_before(paragraph) -> bool:
    ppr = paragraph.find(qn("w:pPr"))
    return ppr is not None and ppr.find(qn("w:pageBreakBefore")) is not None


def _style(package: DocumentPackage, style_id: str):
    styles = package.xml("word/styles.xml")
    return next(style for style in styles if style.get(qn("w:styleId")) == style_id)


def _caption(package: DocumentPackage, text: str):
    for paragraph in package.xml(DOCUMENT_PART).iter(qn("w:p")):
        if paragraph_text(paragraph) == text:
            return paragraph
    raise AssertionError(f"caption tidak ditemukan: {text}")


def _instructions(package: DocumentPackage) -> list[str]:
    return [field_instruction(field) for field in iter_fields(package)]


def _build_package(tmp_path: Path, *, with_main_toc: bool = True) -> DocumentPackage:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("Isi bab kedua."),
            _paragraph("Tabel 2.1 Judul Tabel Satu", style="TableCaption"),
            _paragraph("Gambar 2.1 Diagram Alur", style="ImageCaption"),
        ]
    )
    path = _write_package(tmp_path, body)
    package = DocumentPackage.load(path)
    if with_main_toc:
        insert_toc(package, title="DAFTAR ISI")
    return package


# ---------------------------------------------------------------------------
# Metadata dan field
# ---------------------------------------------------------------------------


def test_stage_metadata() -> None:
    stage = ListsStage()
    assert stage.name is StageName.LISTS
    assert stage.order == 150
    assert stage.requires == canonical_prefix(StageName.LISTS)
    assert stage.mutates == frozenset({"word/document.xml"})
    assert stage.idempotent is True


def test_inserts_two_list_fields_and_preserves_main_toc(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    result = ListsStage().run(_ctx(package))
    assert result.status == "ok"
    assert result.changed is True

    instructions = _instructions(package)
    assert sum("\\o" in item for item in instructions) == 1
    assert sum('TOC \\c "Tabel"' in item for item in instructions) == 1
    assert sum('TOC \\c "Gambar"' in item for item in instructions) == 1

    titles = [_sdt_title(sdt) for sdt in _toc_sdts(package)]
    assert titles == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]


def test_list_headings_start_on_new_page(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    ListsStage().run(_ctx(package))

    sdts = _toc_sdts(package)
    assert [_sdt_title(sdt) for sdt in sdts] == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]
    assert _has_page_break_before(_sdt_heading(sdts[0])) is False
    assert _has_page_break_before(_sdt_heading(sdts[1])) is True
    assert _has_page_break_before(_sdt_heading(sdts[2])) is True


def test_list_entry_style_is_preserved_with_content_width_tab(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    before = sha256_c14n(_style(package, LIST_ENTRY_STYLE_ID))

    result = ListsStage().run(_ctx(package))

    assert result.status == "ok"
    assert result.metrics["list_styles"] == 1
    style = _style(package, LIST_ENTRY_STYLE_ID)
    assert sha256_c14n(style) == before
    assert style.find(qn("w:basedOn")).get(qn("w:val")) == "Normal"
    assert style.find(qn("w:next")).get(qn("w:val")) == "Normal"
    assert style.find(qn("w:name")).get(qn("w:val")) == "table of figures"

    ppr = style.find(qn("w:pPr"))
    assert ppr is not None
    ind = ppr.find(qn("w:ind"))
    assert (
        ind.get(qn("w:left")),
        ind.get(qn("w:right")),
        ind.get(qn("w:firstLine")),
    ) == ("0", "0", "0")
    tab = ppr.find(f"{qn('w:tabs')}/{qn('w:tab')}")
    assert tab.get(qn("w:val")) == "right"
    assert tab.get(qn("w:leader")) == "dot"
    assert tab.get(qn("w:pos")) == str(CONTENT_WIDTH)


def test_list_entry_style_tab_check_skipped_without_page_geometry(tmp_path: Path) -> None:
    body = _paragraph("BAB II", style="Heading1")
    path = _write_package(tmp_path, body, sect_pr="<w:sectPr/>")
    package = DocumentPackage.load(path)
    style = _style(package, LIST_ENTRY_STYLE_ID)
    ppr = style.find(qn("w:pPr"))
    assert ppr is not None
    ppr.remove(ppr.find(qn("w:tabs")))
    before = sha256_c14n(style)

    result = ListsStage().run(_ctx(package, tables=True, figures=False))

    assert result.status == "ok"
    assert result.changed is True
    assert sha256_c14n(_style(package, LIST_ENTRY_STYLE_ID)) == before


def test_list_entry_style_verifies_format_fallback_tab(tmp_path: Path) -> None:
    body = _paragraph("BAB II", style="Heading1")
    path = _write_package(tmp_path, body, sect_pr="<w:sectPr/>")
    package = DocumentPackage.load(path)
    before = sha256_c14n(_style(package, LIST_ENTRY_STYLE_ID))

    result = ListsStage().run(
        _ctx(
            package,
            tables=True,
            figures=False,
            page=_a4_page(),
        )
    )

    assert result.status == "ok"
    assert sha256_c14n(_style(package, LIST_ENTRY_STYLE_ID)) == before


def _style_tab(package: DocumentPackage):
    style = _style(package, LIST_ENTRY_STYLE_ID)
    ppr = style.find(qn("w:pPr"))
    assert ppr is not None
    return ppr.find(f"{qn('w:tabs')}/{qn('w:tab')}")


def test_list_entry_style_missing_fails_with_clear_message(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    package.xml("word/styles.xml").remove(_style(package, LIST_ENTRY_STYLE_ID))

    with pytest.raises(StageError, match=r"wajib ada di word/styles\.xml"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_wrong_tab_position_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    _style_tab(package).set(qn("w:pos"), "8500")

    with pytest.raises(StageError, match="tidak memiliki tab kanan pada 9026 twip"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_wrong_tab_leader_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    _style_tab(package).set(qn("w:leader"), "none")

    with pytest.raises(StageError, match="leader 'none', seharusnya 'dot'"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_non_paragraph_type_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    _style(package, LIST_ENTRY_STYLE_ID).set(qn("w:type"), "character")

    with pytest.raises(StageError, match="bertipe 'character'"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_without_ppr_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    style = _style(package, LIST_ENTRY_STYLE_ID)
    style.remove(style.find(qn("w:pPr")))

    with pytest.raises(StageError, match="tidak memiliki w:pPr"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_without_name_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    style = _style(package, LIST_ENTRY_STYLE_ID)
    style.remove(style.find(qn("w:name")))

    with pytest.raises(StageError, match="tidak memiliki w:name"):
        ListsStage().run(_ctx(package))


def test_list_entry_style_wrong_based_on_fails(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    _style(package, LIST_ENTRY_STYLE_ID).find(qn("w:basedOn")).set(qn("w:val"), "BodyText")

    with pytest.raises(StageError, match="w:basedOn@val bernilai 'BodyText'"):
        ListsStage().run(_ctx(package))


def test_caption_seq_fields_use_explicit_reset(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    ListsStage().run(_ctx(package))

    table = _caption(package, "Tabel 2.1 Judul Tabel Satu")
    figure = _caption(package, "Gambar 2.1 Diagram Alur")
    table_fields = [
        field for field in iter_fields_in_paragraph(table) if field.kind is FieldKind.SEQ
    ]
    figure_fields = [
        field for field in iter_fields_in_paragraph(figure) if field.kind is FieldKind.SEQ
    ]
    assert len(table_fields) == 1
    assert len(figure_fields) == 1
    assert field_instruction(table_fields[0]) == "SEQ Tabel \\* ARABIC \\r 1"
    assert field_instruction(figure_fields[0]) == "SEQ Gambar \\* ARABIC \\r 1"
    assert paragraph_text(table) == "Tabel 2.1 Judul Tabel Satu"
    assert paragraph_text(figure) == "Gambar 2.1 Diagram Alur"


def test_caption_seq_preserves_run_formatting(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
        '<w:r><w:rPr><w:rStyle w:val="IstilahAsing"/><w:i/>'
        '<w:lang w:val="en-US"/></w:rPr><w:t>pipeline</w:t></w:r>'
        '<w:r><w:t xml:space="preserve"> AutoOffice</w:t></w:r>'
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    ListsStage().run(_ctx(package, tables=False, figures=False))

    table = _caption(package, "Tabel 2.1 pipeline AutoOffice")
    styled = []
    for run in table.findall(qn("w:r")):
        rpr = run.find(qn("w:rPr"))
        rstyle = rpr.find(qn("w:rStyle")) if rpr is not None else None
        if rstyle is not None and rstyle.get(qn("w:val")) == "IstilahAsing":
            styled.append(paragraph_text(run))
    assert styled == ["pipeline"]


def test_caption_seq_uses_canonical_insert_field(monkeypatch, tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    calls: list[tuple[tuple[str, ...], str]] = []
    real_insert_field = lists_module.insert_field

    def record(switches, position, result=""):
        calls.append((tuple(switches), result))
        return real_insert_field(switches, position, result)

    monkeypatch.setattr(lists_module, "insert_field", record)
    ListsStage().run(_ctx(package))

    assert calls == [
        (("SEQ", "Tabel", "\\*", "ARABIC", "\\r", "1"), "1"),
        (("SEQ", "Gambar", "\\*", "ARABIC", "\\r", "1"), "1"),
    ]


def test_list_toc_keeps_main_toc_with_keep_existing(monkeypatch, tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    main_toc = _toc_sdts(package)[0]
    calls: list[dict[str, object]] = []
    real_insert_toc = lists_module.insert_toc

    def record(pkg, **kwargs):
        calls.append(kwargs)
        return real_insert_toc(pkg, **kwargs)

    monkeypatch.setattr(lists_module, "insert_toc", record)
    ListsStage().run(_ctx(package))

    assert [call["caption"] for call in calls] == ["Tabel", "Gambar"]
    assert all(call["keep_existing"] is True for call in calls)
    assert _toc_sdts(package)[0] is main_toc


def test_existing_caption_field_is_not_duplicated(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("Tabel 2.1 Judul Tabel Satu", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption(package, "Tabel 2.1 Judul Tabel Satu")
    insert_seq(package, paragraph=caption, label="Tabel")
    before = len(iter_fields_in_paragraph(caption))

    ListsStage().run(_ctx(package, tables=True, figures=False))
    fields = iter_fields_in_paragraph(caption)
    assert len(fields) == before
    assert sum(field.kind is FieldKind.SEQ for field in fields) == 1


def test_list_order_is_tables_then_figures(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    ListsStage().run(
        _ctx(
            package,
            tables=True,
            figures=True,
        )
    )
    titles = [_sdt_title(sdt) for sdt in _toc_sdts(package)]
    assert titles == ["DAFTAR ISI", "DAFTAR TABEL", "DAFTAR GAMBAR"]


def test_no_main_toc_still_inserts_lists(tmp_path: Path) -> None:
    package = _build_package(tmp_path, with_main_toc=False)
    ListsStage().run(_ctx(package))
    titles = [_sdt_title(sdt) for sdt in _toc_sdts(package)]
    assert titles == ["DAFTAR TABEL", "DAFTAR GAMBAR"]


def test_stage_is_idempotent(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    ctx = _ctx(package)
    stage = ListsStage()
    before_styles = sha256_c14n(package.xml("word/styles.xml"))
    stage.run(ctx)
    assert sha256_c14n(package.xml("word/styles.xml")) == before_styles
    first = sha256_c14n(package.xml(DOCUMENT_PART))
    first_styles = sha256_c14n(package.xml("word/styles.xml"))
    result = stage.run(ctx)
    second = sha256_c14n(package.xml(DOCUMENT_PART))
    assert result.changed is False
    assert result.metrics["seq_fields"] == 0
    assert second == first
    assert sha256_c14n(package.xml("word/styles.xml")) == first_styles
    instructions = _instructions(package)
    assert sum('TOC \\c "Tabel"' in item for item in instructions) == 1
    assert sum('TOC \\c "Gambar"' in item for item in instructions) == 1


def test_no_lists_means_skipped(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    before = sha256_c14n(package.xml(DOCUMENT_PART))
    ctx = _ctx(package, tables=False, figures=False)
    stage = ListsStage()
    assert stage.enabled(ctx) is False
    result = stage.run(ctx)
    assert result.status == "skipped"
    assert result.changed is False
    assert sha256_c14n(package.xml(DOCUMENT_PART)) == before


def test_dry_run_skips_without_mutation(tmp_path: Path) -> None:
    package = _build_package(tmp_path)
    before = sha256_c14n(package.xml(DOCUMENT_PART))
    ctx = _ctx(package)
    ctx.dry_run = True
    result = ListsStage().run(ctx)
    assert result.status == "skipped"
    assert result.changed is False
    assert sha256_c14n(package.xml(DOCUMENT_PART)) == before


# ---------------------------------------------------------------------------
# Field SEQ memakai \r eksplisit sesuai angka yang tercetak
# ---------------------------------------------------------------------------


def _caption_paragraph(package: DocumentPackage):
    for paragraph in package.xml(DOCUMENT_PART).iter(qn("w:p")):
        style = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        if style is not None and style.get(qn("w:val")) == "TableCaption":
            return paragraph
    raise AssertionError("paragraf caption tabel tidak ditemukan")


def _caption_seq_instruction(package: DocumentPackage, text: str) -> str:
    caption = _caption(package, text)
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1
    return field_instruction(fields[0])


def _run_lists(package: DocumentPackage, *, tables: bool = True, figures: bool = False):
    return ListsStage().run(_ctx(package, tables=tables, figures=figures))


def test_caption_seq_resets_to_printed_counter(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("Pendahuluan", style="Heading1"),
            _paragraph("Tabel 1.1 Tabel Satu", style="TableCaption"),
            _paragraph("Tabel 1.2 Tabel Dua", style="TableCaption"),
            _paragraph("Hasil", style="Heading1"),
            _paragraph("Lampiran", style="Heading1"),
            _paragraph("Tabel 5.1 Tabel Lampiran", style="TableCaption"),
            _paragraph("Tabel 5.2 Tabel Lampiran Dua", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package)

    assert _caption_seq_instruction(package, "Tabel 1.1 Tabel Satu") == (
        "SEQ Tabel \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Tabel 1.2 Tabel Dua") == (
        "SEQ Tabel \\* ARABIC \\r 2"
    )
    assert _caption_seq_instruction(package, "Tabel 5.1 Tabel Lampiran") == (
        "SEQ Tabel \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Tabel 5.2 Tabel Lampiran Dua") == (
        "SEQ Tabel \\* ARABIC \\r 2"
    )
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.SEQ
    ]
    assert all("\\s" not in instruction for instruction in instructions)


def test_caption_seq_counters_are_independent_per_label(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("Pendahuluan", style="Heading1"),
            _paragraph("Tabel 1.1 Tabel Satu", style="TableCaption"),
            _paragraph("Gambar 1.1 Diagram Satu", style="ImageCaption"),
            _paragraph("Tabel 1.2 Tabel Dua", style="TableCaption"),
            _paragraph("Gambar 1.2 Diagram Dua", style="ImageCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package)

    assert _caption_seq_instruction(package, "Tabel 1.2 Tabel Dua") == (
        "SEQ Tabel \\* ARABIC \\r 2"
    )
    assert _caption_seq_instruction(package, "Gambar 1.1 Diagram Satu") == (
        "SEQ Gambar \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Gambar 1.2 Diagram Dua") == (
        "SEQ Gambar \\* ARABIC \\r 2"
    )


def test_caption_seq_two_appendices_keep_printed_counter(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("Pendahuluan", style="Heading1"),
            _paragraph("Tabel 1.1 Tabel Bab", style="TableCaption"),
            _paragraph("Lampiran", style="Heading1"),
            _paragraph("Tabel 5.1 Tabel Lampiran", style="TableCaption"),
            _paragraph("Lampiran Kedua", style="Heading1"),
            _paragraph("Tabel 5.2 Tabel Lampiran Dua", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package)

    assert _caption_seq_instruction(package, "Tabel 1.1 Tabel Bab") == (
        "SEQ Tabel \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Tabel 5.1 Tabel Lampiran") == (
        "SEQ Tabel \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Tabel 5.2 Tabel Lampiran Dua") == (
        "SEQ Tabel \\* ARABIC \\r 2"
    )


def test_caption_seq_before_first_chapter_uses_printed_counter(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("Tabel 1.1 Tabel Depan", style="TableCaption"),
            _paragraph("Pendahuluan", style="Heading1"),
            _paragraph("Tabel 1.2 Tabel Bab", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package)

    assert _caption_seq_instruction(package, "Tabel 1.1 Tabel Depan") == (
        "SEQ Tabel \\* ARABIC \\r 1"
    )
    assert _caption_seq_instruction(package, "Tabel 1.2 Tabel Bab") == (
        "SEQ Tabel \\* ARABIC \\r 2"
    )


# ---------------------------------------------------------------------------
# Offset teks caption dari segmen run nyata (tab dan line break)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("markup", "expected", "element"),
    [
        (
            '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
            "<w:r><w:tab/></w:r>"
            "<w:r><w:t>Judul Tabel</w:t></w:r>",
            "Tabel 2.1 \tJudul Tabel",
            "w:tab",
        ),
        (
            '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
            "<w:r><w:br/></w:r>"
            "<w:r><w:t>Judul Tabel</w:t></w:r>",
            "Tabel 2.1 \nJudul Tabel",
            "w:br",
        ),
        (
            "<w:r><w:t>Tabel</w:t></w:r>"
            "<w:r><w:tab/></w:r>"
            '<w:r><w:t xml:space="preserve">2.1 Judul Tabel</w:t></w:r>',
            "Tabel\t2.1 Judul Tabel",
            "w:tab",
        ),
        (
            "<w:r><w:t>Tabel 2.1 Judul Tabel</w:t></w:r><w:r><w:tab/></w:r>",
            "Tabel 2.1 Judul Tabel\t",
            "w:tab",
        ),
        (
            "<w:r><w:tab/></w:r><w:r><w:t>Tabel 2.1 Judul Tabel</w:t></w:r>",
            "\tTabel 2.1 Judul Tabel",
            "w:tab",
        ),
        (
            "<w:r><w:t>Tabel</w:t></w:r>"
            "<w:r><w:tab/></w:r>"
            "<w:r><w:tab/></w:r>"
            '<w:r><w:t xml:space="preserve">2.1 Judul Tabel</w:t></w:r>',
            "Tabel\t\t2.1 Judul Tabel",
            "w:tab",
        ),
    ],
)
def test_caption_seq_preserves_tab_and_break_without_duplication(
    tmp_path: Path,
    markup: str,
    expected: str,
    element: str,
) -> None:
    body = f'<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>{markup}</w:p>'
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)
    assert paragraph_text(caption) == expected

    _run_lists(package)

    assert paragraph_text(caption) == expected
    assert caption.find(f".//{qn(element)}") is not None
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1


def test_caption_seq_preserves_break_attributes(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
        '<w:r><w:br w:type="page"/></w:r>'
        "<w:r><w:t>Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)
    assert paragraph_text(caption) == "Tabel 2.1 \nJudul Tabel"

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 \nJudul Tabel"
    breaks = list(caption.iter(qn("w:br")))
    assert [item.get(qn("w:type")) for item in breaks] == ["page"]


def test_caption_seq_removes_nested_runs_without_duplication(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:ins w:id="1" w:author="reviewer">'
        '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
        "</w:ins>"
        "<w:r><w:t>Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)
    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"


def test_caption_seq_splits_single_run_keeping_run_attributes(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:i/><w:color w:val="FF0000"/></w:rPr>'
        "<w:t>Tabel 2.1 Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    for run in caption.findall(qn("w:r")):
        rpr = run.find(qn("w:rPr"))
        assert rpr is not None
        assert rpr.find(qn("w:b")) is not None
        assert rpr.find(qn("w:i")) is not None
        color = rpr.find(qn("w:color"))
        assert color is not None
        assert color.get(qn("w:val")) == "FF0000"


# ---------------------------------------------------------------------------
# Regex caption dibangun dari separator yang dikonfigurasi
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("separator", [": ", " - ", ".", "(", "|", "  ", "", "\\"])
def test_caption_seq_uses_configured_separator(tmp_path: Path, separator: str) -> None:
    caption_text = f"Tabel{separator}2.1 Judul Tabel Satu"
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph(caption_text, style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    ctx = _ctx(package, tables=True, figures=False)
    ctx.format.captions.table = SimpleNamespace(label="Tabel", separator=separator)

    result = ListsStage().run(ctx)

    assert result.metrics["seq_fields"] == 1
    caption = _caption(package, caption_text)
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1
    assert field_instruction(fields[0]) == "SEQ Tabel \\* ARABIC \\r 1"
    assert any(item.startswith('TOC \\c "Tabel"') for item in _instructions(package))


# ---------------------------------------------------------------------------
# Label caption harus satu token utuh
# ---------------------------------------------------------------------------


def test_caption_seq_requires_whole_label_token(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("GambarKerja 1.1 Diagram", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = _run_lists(package)

    assert result.metrics["seq_fields"] == 0
    assert paragraph_text(_caption(package, "GambarKerja 1.1 Diagram")) == (
        "GambarKerja 1.1 Diagram"
    )


def test_caption_seq_matches_configured_multi_character_label(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("GambarKerja 2.1 Diagram", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    ctx = _ctx(package, tables=True, figures=False)
    ctx.format.captions.table = SimpleNamespace(label="GambarKerja", separator=" ")

    result = ListsStage().run(ctx)

    assert result.metrics["seq_fields"] == 1
    field = next(
        field
        for field in iter_fields_in_paragraph(_caption(package, "GambarKerja 2.1 Diagram"))
        if field.kind is FieldKind.SEQ
    )
    assert field_instruction(field) == "SEQ GambarKerja \\* ARABIC \\r 1"


# ---------------------------------------------------------------------------
# Label field harus sama dengan label kind paragraf
# ---------------------------------------------------------------------------


def test_caption_seq_rejects_mismatched_label_for_style(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("Gambar 1.1 Diagram di caption tabel", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = _run_lists(package, tables=True, figures=True)

    caption = _caption(package, "Gambar 1.1 Diagram di caption tabel")
    assert result.metrics["seq_fields"] == 0
    assert not [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    instructions = _instructions(package)
    assert any(item.startswith('TOC \\c "Tabel"') for item in instructions)
    assert any(item.startswith('TOC \\c "Gambar"') for item in instructions)


# ---------------------------------------------------------------------------
# Field SEQ lama (tanpa \r atau dengan \s 1) dimigrasikan
# ---------------------------------------------------------------------------


def _caption_with_field(instruction: str) -> str:
    return (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:r><w:t xml:space="preserve">Tabel 2.</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve">{html.escape(instruction)}</w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        "<w:r><w:t>1</w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        '<w:r><w:t xml:space="preserve"> Judul Tabel Satu</w:t></w:r>'
        "</w:p>"
    )


def _only_seq_instruction_for(package: DocumentPackage, text: str) -> str:
    caption = _caption(package, text)
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1
    return field_instruction(fields[0])


def _only_seq_instruction(package: DocumentPackage) -> str:
    return _only_seq_instruction_for(package, "Tabel 2.1 Judul Tabel Satu")


def test_caption_seq_replaces_legacy_section_switch(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _caption_with_field(" SEQ Tabel \\* ARABIC \\s 1 "),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    assert "\\s" in _only_seq_instruction(package)

    result = _run_lists(package, tables=True, figures=False)

    assert result.metrics["seq_fields"] == 1
    assert _only_seq_instruction(package) == "SEQ Tabel \\* ARABIC \\r 1"
    assert paragraph_text(_caption(package, "Tabel 2.1 Judul Tabel Satu")) == (
        "Tabel 2.1 Judul Tabel Satu"
    )


def test_caption_seq_normalizes_bare_existing_seq_field(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _caption_with_field(" SEQ Tabel "),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package, tables=True, figures=False)

    assert _only_seq_instruction(package) == "SEQ Tabel \\* ARABIC \\r 1"


def test_caption_seq_replaces_simple_legacy_field(tmp_path: Path) -> None:
    field = (
        f'<w:fldSimple w:instr="{html.escape(" SEQ Tabel \\* ARABIC \\s 1 ")}">'
        "<w:r><w:t>1</w:t></w:r></w:fldSimple>"
    )
    body = (
        _paragraph("BAB II", style="Heading1")
        + '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        + '<w:r><w:t xml:space="preserve">Tabel 2.</w:t></w:r>'
        + field
        + '<w:r><w:t xml:space="preserve"> Judul Tabel Satu</w:t></w:r>'
        + "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    _run_lists(package, tables=True, figures=False)

    assert _only_seq_instruction(package) == "SEQ Tabel \\* ARABIC \\r 1"


# ---------------------------------------------------------------------------
# Wrapper run kosong dibersihkan, sdt bermakna dipertahankan
# ---------------------------------------------------------------------------


def test_caption_seq_removes_empty_run_wrappers(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:ins w:id="1" w:author="reviewer">'
        '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r>'
        "</w:ins>"
        '<w:smartTag w:uri="urn:autooffice" w:element="judul">'
        "<w:r><w:t>Judul Tabel</w:t></w:r>"
        "</w:smartTag>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    assert caption.find(f".//{qn('w:ins')}") is None
    assert caption.find(f".//{qn('w:smartTag')}") is None


def test_caption_seq_removes_empty_plain_sdt(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        "<w:sdt><w:sdtPr><w:rPr><w:i/></w:rPr></w:sdtPr>"
        '<w:sdtContent><w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r></w:sdtContent>'
        "</w:sdt>"
        "<w:r><w:t>Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    assert caption.find(qn("w:sdt")) is None


def test_caption_seq_keeps_sdt_with_meaningful_properties(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:sdt><w:sdtPr><w:tag w:val="caption"/><w:rPr><w:i/></w:rPr></w:sdtPr>'
        '<w:sdtContent><w:r><w:t xml:space="preserve">Tabel 2.1 </w:t></w:r></w:sdtContent>'
        "</w:sdt>"
        "<w:r><w:t>Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    sdt = caption.find(qn("w:sdt"))
    assert sdt is not None
    assert sdt.find(f"{qn('w:sdtPr')}/{qn('w:tag')}") is not None


# ---------------------------------------------------------------------------
# Run yang dihapus/dipindah tidak menggeser offset
# ---------------------------------------------------------------------------


def test_caption_seq_ignores_move_from_runs(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:moveFrom w:id="1" w:author="reviewer">'
        '<w:r><w:t xml:space="preserve">Tabel 9.9 </w:t></w:r>'
        "</w:moveFrom>"
        "<w:r><w:t>Tabel 2.1 Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)
    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1
    assert field_instruction(fields[0]) == "SEQ Tabel \\* ARABIC \\r 1"


# ---------------------------------------------------------------------------
# Child non-teks pada run tidak hilang saat rebuild
# ---------------------------------------------------------------------------


def test_caption_seq_keeps_non_text_run_children(tmp_path: Path) -> None:
    body = (
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        '<w:r><w:t xml:space="preserve">Tabel 2.1 </w:t>'
        '<w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/'
        'drawingml/2006/wordprocessingDrawing"><wp:extent cx="9525" cy="9525"/>'
        "</wp:inline></w:drawing>"
        '<w:footnoteReference w:id="7"/>'
        "<w:t>Judul Tabel</w:t></w:r>"
        "</w:p>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    caption = _caption_paragraph(package)

    _run_lists(package)

    assert paragraph_text(caption) == "Tabel 2.1 Judul Tabel"
    drawing = caption.find(f".//{qn('w:drawing')}")
    assert drawing is not None
    inline = drawing.find(
        "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline"
    )
    assert inline is not None
    assert caption.find(f".//{qn('w:footnoteReference')}") is not None


# ---------------------------------------------------------------------------
# Caption di dalam sel tabel
# ---------------------------------------------------------------------------


def test_caption_seq_inside_table_cell(tmp_path: Path) -> None:
    body = (
        _paragraph("BAB II", style="Heading1")
        + '<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid>'
        "<w:tr><w:tc><w:tcPr/>"
        '<w:p><w:pPr><w:pStyle w:val="TableCaption"/></w:pPr>'
        "<w:r><w:t>Tabel 2.1 Judul Tabel Sel</w:t></w:r></w:p>"
        "</w:tc></w:tr></w:tbl>"
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = _run_lists(package, tables=True, figures=False)

    assert result.metrics["seq_fields"] == 1
    caption = _caption(package, "Tabel 2.1 Judul Tabel Sel")
    fields = [field for field in iter_fields_in_paragraph(caption) if field.kind is FieldKind.SEQ]
    assert len(fields) == 1
    assert field_instruction(fields[0]) == "SEQ Tabel \\* ARABIC \\r 1"


# ---------------------------------------------------------------------------
# Label kustom end-to-end dari format.yaml ke SEQ dan TOC \c
# ---------------------------------------------------------------------------


def _format_with_table_label(tmp_path: Path, label: str, separator: str = ""):
    root = tmp_path / "data"
    target = root / "formats" / "undip-msi"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(paths.format_dir("undip-msi"), target)
    path = target / "format.yaml"
    yaml = YAML()
    data = yaml.load(path)
    data["captions"]["table"]["label"] = label
    data["captions"]["table"]["separator"] = separator
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(data, handle)
    return load_format("undip-msi", root=root)


def test_caption_seq_custom_label_from_loaded_format(tmp_path: Path) -> None:
    format_ = _format_with_table_label(tmp_path, "Grafik")
    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("Grafik2.1 Diagram alur", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    ctx = _ctx(package, tables=True, figures=False)
    ctx.format = format_

    result = ListsStage().run(ctx)

    assert result.metrics["seq_fields"] == 1
    assert _only_seq_instruction_for(package, "Grafik2.1 Diagram alur") == (
        "SEQ Grafik \\* ARABIC \\r 1"
    )
    assert any(item.startswith('TOC \\c "Grafik"') for item in _instructions(package))


# ---------------------------------------------------------------------------
# Pembersihan daftar lama peka huruf, menembus wrapper, dan tidak menghapus isi
# ---------------------------------------------------------------------------

CUSTOM_HEADING_STYLE = (
    b'<w:style w:type="paragraph" w:styleId="JudulDaftar">'
    b'<w:name w:val="Judul Daftar"/><w:basedOn w:val="Normal"/>'
    b'<w:pPr><w:jc w:val="left"/></w:pPr>'
    b'<w:rPr><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
    b"</w:style>"
)


def _styles_with_custom_heading() -> bytes:
    return STYLES_XML.replace(b"</w:styles>", CUSTOM_HEADING_STYLE + b"</w:styles>")


def _field_paragraph(instruction: str, result: str = "") -> str:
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


def _gallery_sdt(content: str) -> str:
    return (
        '<w:sdt><w:sdtPr><w:docPartGallery w:val="Table of Contents"/></w:sdtPr>'
        f"<w:sdtContent>{content}</w:sdtContent></w:sdt>"
    )


def _list_toc_instructions(package: DocumentPackage) -> list[str]:
    scan = scan_fields_in_root(package.xml(DOCUMENT_PART))
    return [
        field_instruction(field)
        for field in scan.fields
        if field.kind is FieldKind.TOC and is_list_toc_instruction(field.instruction)
    ]


def _list_toc_count(package: DocumentPackage, caption: str) -> int:
    return sum(f'\\c "{caption}"' in item for item in _list_toc_instructions(package))


def _document_texts(package: DocumentPackage) -> list[str]:
    return [
        paragraph_text(paragraph).strip()
        for paragraph in package.xml(DOCUMENT_PART).iter(qn("w:p"))
    ]


def test_uppercase_list_switch_removes_old_list(tmp_path: Path) -> None:
    r"""Switch ``\C`` tetap dikenali sehingga daftar lama tidak terduplikasi."""

    old = _gallery_sdt(_field_paragraph('TOC \\C "Tabel"', "Tabel 1"))
    package = DocumentPackage.load(
        _write_package(tmp_path, old + _paragraph("BAB II", style="Heading1"))
    )

    result = ListsStage().run(_ctx(package, tables=True, figures=False))

    assert result.status == "ok"
    assert len(_list_toc_instructions(package)) == 1


def test_list_inside_block_wrapper_is_removed_without_losing_wrapper_content(
    tmp_path: Path,
) -> None:
    """Field daftar di dalam wrapper blok non-gallery dibersihkan tanpa data hilang."""

    wrapper = (
        "<w:customXml>"
        '<w:sdt><w:sdtPr><w:tag w:val="list"/></w:sdtPr><w:sdtContent>'
        + _field_paragraph('TOC \\c "Tabel"', "Tabel 1")
        + "</w:sdtContent></w:sdt>"
        "</w:customXml>"
    )
    body = wrapper + _paragraph("Pengantar") + _paragraph("BAB II", style="Heading1")
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = ListsStage().run(_ctx(package, tables=True, figures=False))

    assert result.status == "ok"
    assert _list_toc_count(package, "Tabel") == 1
    assert package.xml(DOCUMENT_PART).find(f".//{qn('w:customXml')}") is not None
    assert package.xml(DOCUMENT_PART).find(f".//{qn('w:tag')}") is not None
    assert "Pengantar" in _document_texts(package)


def test_gallery_list_sdt_with_extra_content_keeps_other_paragraphs(tmp_path: Path) -> None:
    """SDT gallery berisi judul, field daftar, dan isi lain tidak dihapus utuh."""

    gallery = _gallery_sdt(
        _paragraph("DAFTAR TABEL", style="TOCHeading")
        + _field_paragraph('TOC \\c "Tabel"', "Tabel 1")
        + _paragraph("Pengantar")
    )
    package = DocumentPackage.load(
        _write_package(tmp_path, gallery + _paragraph("BAB II", style="Heading1"))
    )

    result = ListsStage().run(_ctx(package, tables=True, figures=False))

    assert result.status == "ok"
    assert _list_toc_count(package, "Tabel") == 1
    texts = _document_texts(package)
    assert "Pengantar" in texts
    assert texts.count("DAFTAR TABEL") == 1


def test_list_headings_use_configured_heading_style(tmp_path: Path) -> None:
    """Judul daftar memakai style judul TOC dari format, bukan default."""

    body = "".join(
        [
            _paragraph("BAB II", style="Heading1"),
            _paragraph("Tabel 2.1 Judul Tabel", style="TableCaption"),
        ]
    )
    package = DocumentPackage.load(
        _write_package(tmp_path, body, styles=_styles_with_custom_heading())
    )
    ctx = _ctx(package, tables=True, figures=False)
    ctx.format.toc_heading = SimpleNamespace(heading_style="JudulDaftar")

    result = ListsStage().run(ctx)

    assert result.status == "ok"
    sdts = _toc_sdts(package)
    assert [_sdt_title(sdt) for sdt in sdts] == ["DAFTAR TABEL"]
    style = _sdt_heading(sdts[0]).find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
    assert style.get(qn("w:val")) == "JudulDaftar"


def test_malformed_field_does_not_fail_list_cleanup(tmp_path: Path) -> None:
    """Field malformed dilewati, daftar lama dibersihkan, dan warning dilaporkan."""

    malformed = (
        "<w:p>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        "<w:r><w:instrText> PAGE </w:instrText></w:r>"
        "</w:p>"
    )
    old = _gallery_sdt(
        _paragraph("DAFTAR TABEL", style="TOCHeading")
        + _field_paragraph('TOC \\c "Tabel"', "Tabel 1")
        + malformed
    )
    body = old + _paragraph("BAB II", style="Heading1")
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = ListsStage().run(_ctx(package, tables=True, figures=False))

    assert result.status == "ok"
    assert result.metrics["list_fields_malformed"] == 1
    assert result.warnings
    assert _list_toc_count(package, "Tabel") == 1


# ---------------------------------------------------------------------------
# Marker posisi daftar di document.md
# ---------------------------------------------------------------------------


def _marker_body(marker: str) -> str:
    return f"# BAB I\n\nIsi bab satu.\n\n{marker}\n\n# BAB II\n\nIsi bab dua.\n"


def test_list_marker_places_block_before_following_heading(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB I", style="Heading1"),
            _paragraph("Isi bab satu."),
            _paragraph("BAB II", style="Heading1"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    ctx = _ctx(
        package,
        tables=True,
        figures=False,
        document_body=_marker_body("<!-- list-of-tables -->"),
    )

    ListsStage().run(ctx)

    elements = list(_body(package))
    tables_sdt = next(
        sdt
        for sdt in elements
        if isinstance(sdt.tag, str) and sdt.tag == qn("w:sdt") and _sdt_title(sdt) == "DAFTAR TABEL"
    )
    second_chapter = next(
        child
        for child in elements
        if child.tag == qn("w:p") and paragraph_text(child).strip() == "BAB II"
    )
    assert elements.index(tables_sdt) == elements.index(second_chapter) - 1
    assert elements.index(tables_sdt) > elements.index(
        next(child for child in elements if paragraph_text(child).strip() == "Isi bab satu.")
    )


@pytest.mark.parametrize(
    ("marker", "title"),
    [
        ("<!-- list-of-tables -->", "DAFTAR TABEL"),
        ("<!-- list-of-figures -->", "DAFTAR GAMBAR"),
        ("<!-- list-of-equations -->", "DAFTAR PERSAMAAN"),
    ],
)
def test_each_list_marker_uses_its_own_position(
    tmp_path: Path,
    marker: str,
    title: str,
) -> None:
    body = "".join(
        [
            _paragraph("BAB I", style="Heading1"),
            _paragraph("Isi."),
            _paragraph("BAB II", style="Heading1"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    flags = {
        "tables": title == "DAFTAR TABEL",
        "figures": title == "DAFTAR GAMBAR",
        "equations": title == "DAFTAR PERSAMAAN",
    }

    ListsStage().run(_ctx(package, document_body=_marker_body(marker), **flags))

    titles = [_sdt_title(sdt) for sdt in _toc_sdts(package)]
    assert titles == [title]
    elements = list(_body(package))
    sdt = _toc_sdts(package)[0]
    second_chapter = next(child for child in elements if paragraph_text(child).strip() == "BAB II")
    assert elements.index(sdt) == elements.index(second_chapter) - 1


# ---------------------------------------------------------------------------
# Daftar singkatan dan lampiran native
# ---------------------------------------------------------------------------

ABBREVIATION_MARKDOWN = (
    "<!-- list-of-abbreviations -->\n\n"
    "<!-- native-list -->\n\n"
    "| Singkatan | Kepanjangan |\n"
    "| --- | --- |\n"
    "| API | Application Programming Interface |\n"
    "| DOCX | Office Open XML |\n"
)

APPENDIX_MARKDOWN = (
    "<!-- list-of-appendices -->\n\n"
    "<!-- native-list -->\n\n"
    "| Lampiran | Judul |\n"
    "| --- | --- |\n"
    "| Lampiran 1 | Berkas Contoh |\n"
    "| Lampiran 2 | Data Pendukung |\n"
)


def _native_sdt(package: DocumentPackage, title: str):
    for sdt in _body(package).iter(qn("w:sdt")):
        if any(
            paragraph_style_id(paragraph) == "TOCHeading"
            and paragraph_text(paragraph).strip() == title
            for paragraph in sdt.iter(qn("w:p"))
        ):
            return sdt
    raise AssertionError(f"SDT native tidak ditemukan: {title}")


def _style_paragraphs(element, style_id: str):
    return [
        paragraph
        for paragraph in element.iter(qn("w:p"))
        if paragraph_style_id(paragraph) == style_id
    ]


def test_native_abbreviation_list_replaces_table_with_paragraphs(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB I", style="Heading1"),
            _table_2col(
                [
                    ("Singkatan", "Kepanjangan"),
                    ("API", "Application Programming Interface"),
                    ("DOCX", "Office Open XML"),
                ]
            ),
            _paragraph("BAB II", style="Heading1"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    result = ListsStage().run(
        _ctx(
            package,
            tables=False,
            figures=False,
            abbreviations=True,
            document_body=ABBREVIATION_MARKDOWN + "\n# BAB II\n",
        )
    )

    assert result.metrics["native_list_fields"] == 1
    assert result.metrics["native_entries"] == 2
    assert _body(package).findall(qn("w:tbl")) == []
    sdt = _native_sdt(package, "DAFTAR SINGKATAN")
    entries = _style_paragraphs(sdt, "TOC1")
    assert [paragraph_text(paragraph) for paragraph in entries] == [
        "API\tApplication Programming Interface",
        "DOCX\tOffice Open XML",
    ]
    for paragraph in entries:
        tabs = paragraph.find(f"{qn('w:pPr')}/{qn('w:tabs')}")
        assert tabs is not None
        left = tabs.find(qn("w:tab"))
        assert left.get(qn("w:val")) == "left"
        assert left.get(qn("w:pos")) == "2268"
    assert not list(sdt.iter(qn("w:tblBorders")))


def test_native_appendix_list_adds_pageref_to_heading_bookmark(tmp_path: Path) -> None:
    body = "".join(
        [
            _paragraph("BAB I", style="Heading1"),
            _table_2col(
                [
                    ("Lampiran", "Judul"),
                    ("Lampiran 1", "Berkas Contoh"),
                    ("Lampiran 2", "Data Pendukung"),
                ]
            ),
            _paragraph("Lampiran 1", style="Heading1"),
            _paragraph("Lampiran 2", style="Heading1"),
        ]
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))

    ListsStage().run(
        _ctx(
            package,
            tables=False,
            figures=False,
            appendices=True,
            document_body=APPENDIX_MARKDOWN,
        )
    )

    assert _body(package).findall(qn("w:tbl")) == []
    sdt = _native_sdt(package, "DAFTAR LAMPIRAN")
    entries = _style_paragraphs(sdt, "TOC1")
    assert [paragraph_text(paragraph) for paragraph in entries] == [
        "Lampiran 1\tBerkas Contoh\t0",
        "Lampiran 2\tData Pendukung\t0",
    ]
    instructions = [
        field_instruction(field)
        for entry in entries
        for field in iter_fields_in_paragraph(entry)
        if field.kind is FieldKind.PAGEREF
    ]
    assert instructions == ["PAGEREF _TocLampiran1 \\h", "PAGEREF _TocLampiran2 \\h"]
    bookmarks = {
        start.get(qn("w:name"))
        for paragraph in _body(package).iter(qn("w:p"))
        if paragraph_text(paragraph).strip() in {"Lampiran 1", "Lampiran 2"}
        for start in paragraph.iter(qn("w:bookmarkStart"))
    }
    assert {"_TocLampiran1", "_TocLampiran2"} <= bookmarks
    for entry in entries:
        tabs = entry.find(f"{qn('w:pPr')}/{qn('w:tabs')}")
        leaders = [tab for tab in tabs.findall(qn("w:tab")) if tab.get(qn("w:leader")) == "dot"]
        assert leaders
        assert leaders[0].get(qn("w:pos")) == str(CONTENT_WIDTH)


def test_native_list_without_list_marker_only_converts_table(tmp_path: Path) -> None:
    body = (
        _paragraph("BAB I", style="Heading1")
        + _table_2col([("Singkatan", "Kepanjangan"), ("API", "Application Interface")])
        + _paragraph("BAB II", style="Heading1")
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    markdown = (
        "<!-- native-list -->\n\n"
        "| Singkatan | Kepanjangan |\n| --- | --- |\n| API | Application Interface |\n"
    )

    result = ListsStage().run(_ctx(package, tables=False, figures=False, document_body=markdown))

    assert result.metrics["native_list_fields"] == 1
    assert _body(package).findall(qn("w:tbl")) == []
    native = next(
        sdt
        for sdt in _body(package).iter(qn("w:sdt"))
        if any(paragraph_style_id(paragraph) == "TOC1" for paragraph in sdt.iter(qn("w:p")))
    )
    entries = _style_paragraphs(native, "TOC1")
    assert [paragraph_text(paragraph) for paragraph in entries] == ["API\tApplication Interface"]
    assert _style_paragraphs(native, "TOCHeading") == []


def test_equation_list_uses_persamaan_toc_and_ten_entries(tmp_path: Path) -> None:
    body = _paragraph("BAB I", style="Heading1") + "".join(
        _paragraph(f"Persamaan {index}") for index in range(1, 11)
    )
    package = DocumentPackage.load(_write_package(tmp_path, body))
    paragraphs = [
        paragraph
        for paragraph in package.xml(DOCUMENT_PART).iter(qn("w:p"))
        if paragraph_text(paragraph).startswith("Persamaan ")
    ]
    for index, paragraph in enumerate(paragraphs, start=1):
        insert_tc_field(paragraph, f"1.{index}")

    result = ListsStage().run(_ctx(package, tables=False, figures=False, equations=True))

    assert result.metrics["list_fields"] == 1
    instructions = [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TOC
    ]
    assert instructions == ['TOC \\c "Persamaan" \\h \\z']
    assert [
        field_instruction(field) for field in iter_fields(package) if field.kind is FieldKind.TC
    ] == [f'TC "1.{index}" \\f "Persamaan" \\l 1' for index in range(1, 11)]
    assert [_sdt_title(sdt) for sdt in _toc_sdts(package)] == ["DAFTAR PERSAMAAN"]
