"""Tes field TC dan daftar persamaan native pada stage ``equations``."""

from pathlib import Path
from types import SimpleNamespace

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Twips

from autooffice.docx.package import DOCUMENT_PART, DocumentPackage
from autooffice.docx.package.fields import (
    FieldKind,
    field_instruction,
    field_result_text,
    iter_fields,
    iter_fields_in_paragraph,
    scan_fields_in_root,
)
from autooffice.docx.package.paragraphs import paragraph_text
from autooffice.docx.pipeline import BuildOptions
from autooffice.docx.stages import equations
from autooffice.docx.stages.equations import EquationsStage

W_P = qn("w:p")
W_PPR = qn("w:pPr")
W_PSTYLE = qn("w:pStyle")
W_VAL = qn("w:val")
M_T = qn("m:t")
M_O_MATH_PARA = qn("m:oMathPara")
M_O_MATH = qn("m:oMath")
W_RPR = qn("w:rPr")
W_VANISH = qn("w:vanish")


def _set_style(paragraph, style_id: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pstyle = ppr.find(W_PSTYLE)
    if pstyle is None:
        pstyle = OxmlElement("w:pStyle")
        ppr.insert(0, pstyle)
    pstyle.set(W_VAL, style_id)


def _configure_a4(document: Document) -> None:
    section = document.sections[0]
    section.page_width = Twips(11906)
    section.page_height = Twips(16838)
    section.left_margin = Twips(2268)
    section.right_margin = Twips(1701)
    section.gutter = Twips(0)


def _add_equation(paragraph, text: str) -> None:
    container = OxmlElement("m:oMathPara")
    math = OxmlElement("m:oMath")
    run = OxmlElement("m:r")
    math_text = OxmlElement("m:t")
    math_text.text = text
    run.append(math_text)
    math.append(run)
    container.append(math)
    paragraph._p.append(container)


def build_ten_equations(path: Path) -> Path:
    document = Document()
    _configure_a4(document)
    heading = document.add_paragraph("BAB 1 PENDAHULUAN")
    _set_style(heading, "Heading1")
    for index in range(1, 11):
        paragraph = document.add_paragraph()
        _add_equation(paragraph, f"x{index} = y{index}")
    document.save(path)
    return path


def _equation_paragraphs(package: DocumentPackage):
    body = package.xml(DOCUMENT_PART).find(qn("w:body"))
    assert body is not None
    return [
        paragraph
        for paragraph in body.iter(W_P)
        if paragraph.find(M_O_MATH_PARA) is not None or paragraph.find(M_O_MATH) is not None
    ]


def _display_text(paragraph) -> str:
    return "".join(
        (text.text or "") for run in paragraph.findall(qn("w:r")) for text in run.findall(qn("w:t"))
    )


def _tc_fields(package: DocumentPackage):
    return [field for field in iter_fields(package) if field.kind is FieldKind.TC]


def _tc_instructions(package: DocumentPackage) -> list[str]:
    return [field_instruction(field) for field in _tc_fields(package)]


def test_equation_numbers_get_hidden_tc_fields(tmp_path: Path) -> None:
    source = build_ten_equations(tmp_path / "ten.docx")
    package = DocumentPackage.load(source)

    report = equations.format_equations(package, write_tc=True)

    assert report.numbered == 10
    assert report.tc_fields == 10
    assert [_display_text(paragraph) for paragraph in _equation_paragraphs(package)] == [
        f"(1.{index})" for index in range(1, 11)
    ]
    assert _tc_instructions(package) == [
        f'TC "1.{index}" \\f "Persamaan" \\l 1' for index in range(1, 11)
    ]
    for field in _tc_fields(package):
        assert field_result_text(field) == ""
        assert field.begin.tag != qn("w:fldSimple")
        for run in field.begin.getparent().getparent().iter(qn("w:r")):
            if (
                run.find(f".//{qn('w:instrText')}") is not None
                or run.find(f".//{qn('w:fldChar')}") is not None
            ):
                rpr = run.find(W_RPR)
                assert rpr is not None
                assert rpr.find(W_VANISH) is not None


def test_equations_stage_only_writes_tc_when_list_enabled(tmp_path: Path) -> None:
    source = build_ten_equations(tmp_path / "ten.docx")
    package = DocumentPackage.load(source)
    ctx = SimpleNamespace(
        package=package,
        options=BuildOptions(),
        format=None,
        structure=SimpleNamespace(
            body=(),
            back_matter=(),
            lists=SimpleNamespace(equations=False),
        ),
    )

    without_tc = EquationsStage().run(ctx)
    assert without_tc.metrics["tc_fields"] == 0
    assert _tc_fields(package) == []

    enabled = SimpleNamespace(
        package=package,
        options=BuildOptions(),
        format=None,
        structure=SimpleNamespace(
            body=(),
            back_matter=(),
            lists=SimpleNamespace(equations=True),
        ),
    )
    with_tc = EquationsStage().run(enabled)
    assert with_tc.metrics["tc_fields"] == 10
    assert len(_tc_fields(package)) == 10
    assert len(scan_fields_in_root(package.xml(DOCUMENT_PART)).fields) == 10


def test_equation_stage_with_tc_is_idempotent(tmp_path: Path) -> None:
    source = build_ten_equations(tmp_path / "ten.docx")
    package = DocumentPackage.load(source)
    ctx = SimpleNamespace(
        package=package,
        options=BuildOptions(),
        format=None,
        structure=SimpleNamespace(
            body=(),
            back_matter=(),
            lists=SimpleNamespace(equations=True),
        ),
    )

    first = EquationsStage().run(ctx)
    first_document = package.part(DOCUMENT_PART)
    second = EquationsStage().run(ctx)

    assert first.changed is True
    assert second.changed is False
    assert package.part(DOCUMENT_PART) == first_document
    assert len(_tc_fields(package)) == 10


def test_tc_field_entries_are_inside_equation_paragraphs(tmp_path: Path) -> None:
    source = build_ten_equations(tmp_path / "ten.docx")
    package = DocumentPackage.load(source)

    equations.format_equations(package, write_tc=True)

    for paragraph, number in zip(_equation_paragraphs(package), range(1, 11), strict=True):
        fields = [
            field for field in iter_fields_in_paragraph(paragraph) if field.kind is FieldKind.TC
        ]
        assert len(fields) == 1
        assert field_instruction(fields[0]) == f'TC "1.{number}" \\f "Persamaan" \\l 1'
        assert paragraph_text(paragraph) == f"\t(1.{number})"
        assert paragraph.find(f".//{M_T}") is not None


def test_equation_tc_without_structure_keeps_old_output(tmp_path: Path) -> None:
    source = build_ten_equations(tmp_path / "ten.docx")
    package = DocumentPackage.load(source)
    ctx = SimpleNamespace(package=package, options=BuildOptions(), format=None)

    result = EquationsStage().run(ctx)

    assert result.metrics["tc_fields"] == 0
    assert _tc_fields(package) == []
