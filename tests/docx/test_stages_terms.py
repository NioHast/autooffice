"""Tes unit ``docx/terms.py`` dan stage ``stages/terms.py``."""

import dataclasses
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from autooffice.docx import paths
from autooffice.docx.command import build_docx
from autooffice.docx.config import load_format
from autooffice.docx.errors import AssetError
from autooffice.docx.package import DocumentPackage, InvalidPackageError
from autooffice.docx.package.captions import (
    CaptionFontSpec,
    CaptionKind,
    CaptionSpec,
    format_caption_paragraph,
)
from autooffice.docx.package.paragraphs import paragraph_text
from autooffice.docx.package.xml import iter_paragraphs, iter_runs
from autooffice.docx.pipeline import BuildOptions
from autooffice.docx.stages import terms as terms_stage
from autooffice.docx.stages.terms import TermsStage, resolve_glossary, review_path_for
from autooffice.docx.terms import (
    GlossaryError,
    MarkerError,
    StyleResolution,
    TermsError,
    TermsVerifyReport,
    apply_terms,
    collect_markdown_terms,
    ensure_styles,
    iter_markers,
    list_review_items,
    load_glossary,
    match_terms,
    merge_glossaries,
    resolve_style,
    verify_terms,
)
from autooffice.docx.terms.model import _relation_index
from tests._helpers.pandoc import pandoc_available

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
FOOTNOTES_PART = "word/footnotes.xml"
FOOTNOTES_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
)
MINIMAL_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "docx" / "minimal"
PROPOSAL_EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "proposal-single"


def write_format_terms(directory: Path, terms: list[str]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    lines = ["terms:"]
    lines.extend(f"  - {term}" for term in terms)
    path = directory / "terms.yaml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def docx_parts(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write_glossary(
    tmp_path: Path,
    rows: list[tuple[str, ...]],
    *,
    header: str = "term\titalic",
    filename: str = "istilah.tsv",
) -> Path:
    path = tmp_path / filename
    lines = ["# glosarium tes", header]
    for row in rows:
        lines.append("\t".join(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def make_docx(tmp_path: Path, paragraphs: list[str], name: str = "dokumen.docx") -> Path:
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    path = tmp_path / name
    document.save(path)
    return path


def run_style(run) -> str | None:
    rpr = run.find(f"{W}rPr")
    if rpr is None:
        return None
    rstyle = rpr.find(f"{W}rStyle")
    if rstyle is None:
        return None
    return rstyle.get(f"{W}val")


def add_style(document, name: str, style_type: WD_STYLE_TYPE):
    try:
        return document.styles[name]
    except KeyError:
        return document.styles.add_style(name, style_type)


def part_style_spans(package: DocumentPackage, part: str, style_id: str) -> list[str]:
    spans: list[str] = []
    current: list[str] = []
    root = package.xml(part)
    for paragraph in iter_paragraphs(root):
        for run in iter_runs(paragraph):
            text = "".join(node.text or "" for node in run.findall(f"{W}t"))
            if run_style(run) == style_id:
                current.append(text)
            elif current:
                spans.append("".join(current))
                current = []
    if current:
        spans.append("".join(current))
    return spans


def style_spans(package: DocumentPackage, style_id: str) -> list[str]:
    return part_style_spans(package, "word/document.xml", style_id)


def add_footnotes(
    package: DocumentPackage,
    paragraphs: list[str],
    *,
    ids: list[int] | None = None,
) -> None:
    """Tambahkan part footnote sintetis dengan satu paragraf per isi."""

    footnote_ids = list(range(1, len(paragraphs) + 1)) if ids is None else ids
    if len(footnote_ids) != len(paragraphs):
        raise ValueError("ids harus sepanjang paragraphs")
    entries = "".join(
        f'<w:footnote w:id="{footnote_id}">'
        "<w:p>"
        "<w:r><w:footnoteRef/></w:r>"
        f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'
        "</w:p></w:footnote>"
        for footnote_id, text in zip(footnote_ids, paragraphs, strict=True)
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"{entries}</w:footnotes>"
    )
    package.set_part(FOOTNOTES_PART, xml.encode("utf-8"), content_type=FOOTNOTES_CONTENT_TYPE)


def add_external_hyperlink(paragraph, text: str, url: str) -> None:
    rel_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)
    run = OxmlElement("w:r")
    text_node = OxmlElement("w:t")
    text_node.text = text
    run.append(text_node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_complex_field(paragraph, result_text: str) -> None:
    begin_run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin_run._r.append(begin)

    instruction_run = paragraph.add_run()
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " MERGEFIELD X "
    instruction_run._r.append(instruction)

    separate_run = paragraph.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    separate_run._r.append(separate)

    paragraph.add_run(result_text)

    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def code_format_with_detect_styles(*styles: str):
    base = load_format("undip-msi")
    return dataclasses.replace(
        base,
        code=dataclasses.replace(base.code, detect_styles=styles),
    )


def context(
    tmp_path: Path,
    package: DocumentPackage,
    *,
    terms: bool = True,
    body: str = "",
    glossary: Path | None = None,
    format_value: object | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        document=SimpleNamespace(path=tmp_path / "document.md", body=body),
        options=BuildOptions(terms=terms),
        package=package,
        glossary=glossary,
        format=format_value,
    )


# ---------------------------------------------------------------------------
# Glosarium dan pencocokan
# ---------------------------------------------------------------------------


def test_glossary_only_loads_live_fields(tmp_path: Path) -> None:
    path = write_glossary(tmp_path, [("training data", "yes")])

    glossary = load_glossary(path)
    entry = glossary.entries["training data"]

    fields = {field.name for field in dataclasses.fields(entry)}
    assert "line_no" not in fields
    assert "gloss_first" not in fields
    assert "status" not in fields
    assert entry.term == "training data"
    assert entry.italic is True


def test_glossary_old_header_rejected(tmp_path: Path) -> None:
    path = tmp_path / "istilah.tsv"
    path.write_text(
        "term\titalic\tgloss_first\tstatus\ndata\tno\tno\tconfirmed\n",
        encoding="utf-8",
        newline="\n",
    )

    with pytest.raises(GlossaryError) as error:
        load_glossary(path)

    assert error.value.code == "GLOSSARY-HEADER"


def test_package_glossary_loads_all_entries() -> None:
    path = paths.glossary_file()
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]

    glossary = load_glossary(path)

    assert lines[0] == "term\titalic"
    assert len(glossary) == len(lines) - 1
    assert len(glossary) == 80
    assert all(entry.italic for entry in glossary)
    assert "dataset" in glossary.entries


def test_glossary_duplicate_and_invalid_value(tmp_path: Path) -> None:
    path = write_glossary(
        tmp_path,
        [("data", "yes"), ("DATA", "no"), ("salah", "mungkin")],
    )

    with pytest.raises(GlossaryError) as error:
        load_glossary(path)

    message = str(error.value)
    assert "duplikat" in message
    assert "italic harus" in message


def test_match_terms_longest_phrase_and_word_boundary(tmp_path: Path) -> None:
    glossary = load_glossary(
        write_glossary(
            tmp_path,
            [("big data", "yes"), ("data", "no"), ("training data", "yes")],
        )
    )

    matches = match_terms("big data, training data, metadata, datang", glossary)
    values = [match.entry.term for match in matches]

    assert values == ["big data", "training data"]
    assert [match.start for match in matches] == [0, 10]


def test_merge_glossary_override_wins_per_phrase(tmp_path: Path) -> None:
    base = load_glossary(write_glossary(tmp_path, [("data", "no")], filename="base.tsv"))
    override = load_glossary(write_glossary(tmp_path, [("data", "yes")], filename="override.tsv"))

    merged = merge_glossaries(base, override)

    assert merged.entries["data"].italic is True
    assert merged.source == override.source


def test_relation_index_without_relationships_boundary_returns_empty() -> None:
    assert _relation_index(object()) == {}


def test_relation_index_propagates_corrupt_package_relationships() -> None:
    class CorruptPackage:
        def relationships(self, source: str) -> tuple[object, ...]:
            raise InvalidPackageError(f"relationships rusak: {source}")

    with pytest.raises(InvalidPackageError, match="relationships rusak"):
        _relation_index(CorruptPackage())


# ---------------------------------------------------------------------------
# Apply / verify
# ---------------------------------------------------------------------------


def test_apply_verify_and_idempotent(tmp_path: Path) -> None:
    glossary = load_glossary(
        write_glossary(
            tmp_path,
            [("training data", "yes"), ("data", "no")],
        )
    )
    source = make_docx(tmp_path, ["Awal training data dan data akhir."])
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.applied == 1
    assert report.changed is True
    assert style_spans(package, "IstilahAsing") == ["training data"]
    assert verify_terms(package, glossary).violations == ()

    first = tmp_path / "first.docx"
    package.save(first)

    second_report = apply_terms(package, glossary)
    assert second_report.applied == 0
    assert second_report.changed is False

    second = tmp_path / "second.docx"
    package.save(second)
    assert first.read_bytes() == second.read_bytes()


def test_marker_becomes_review_and_text_intact(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("Bagian {{?validation ")
    paragraph.add_run("dataset?}} perlu dicek.")
    source = tmp_path / "marker.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    text = "\n".join(
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    )
    assert "{{?" not in text
    assert "?}}" not in text
    assert "Bagian validation dataset perlu dicek." in text
    assert style_spans(package, "IstilahReview") == ["validation dataset"]
    assert report.reviews == ("validation dataset",)
    assert review.read_text(encoding="utf-8") == "validation dataset\n"
    assert verify_terms(package, glossary).violations == ()


def test_apply_terms_ignores_code_block_paragraphs(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()
    code_style = add_style(document, "SourceCode", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("training data di blok kode", style=code_style)
    document.add_paragraph("training data di teks biasa")
    source = tmp_path / "blok-kode.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.applied == 1
    assert style_spans(package, "IstilahAsing") == ["training data"]
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts[0] == "training data di blok kode"
    assert verify_terms(package, glossary).violations == ()


def test_apply_terms_ignores_inline_code_runs(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()
    inline_style = add_style(document, "VerbatimChar", WD_STYLE_TYPE.CHARACTER)
    paragraph = document.add_paragraph("Awal ")
    inline = paragraph.add_run("training data")
    inline.style = inline_style
    paragraph.add_run(" akhir")
    source = tmp_path / "inline-kode.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.applied == 0
    assert style_spans(package, "IstilahAsing") == []
    runs = [
        run
        for paragraph in iter_paragraphs(package.xml("word/document.xml"))
        for run in iter_runs(paragraph)
    ]
    assert [
        ("".join(node.text or "" for node in run.findall(f"{W}t")), run_style(run)) for run in runs
    ] == [
        ("Awal ", None),
        ("training data", "VerbatimChar"),
        (" akhir", None),
    ]
    assert verify_terms(package, glossary).violations == ()


def test_apply_terms_styles_term_after_inline_code(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()
    inline_style = add_style(document, "VerbatimChar", WD_STYLE_TYPE.CHARACTER)
    paragraph = document.add_paragraph("Awal ")
    inline = paragraph.add_run("kode contoh")
    inline.style = inline_style
    paragraph.add_run(" lalu training data akhir.")
    source = tmp_path / "offset-inline-kode.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.applied == 1
    assert style_spans(package, "IstilahAsing") == ["training data"]
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts[0] == "Awal kode contoh lalu training data akhir."
    assert verify_terms(package, glossary).violations == ()


def test_apply_terms_marker_with_tab_review_keeps_text(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("{{?a")
    paragraph.add_run().add_tab()
    paragraph.add_run("b?}}")
    source = tmp_path / "marker-tab.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    assert report.reviews == ("a\tb",)
    content = review.read_text(encoding="utf-8")
    assert content == "a\tb\n"
    assert "\ufffc" not in content


def test_apply_terms_marker_with_field_review_omits_barrier(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("{{?a")
    add_complex_field(paragraph, "FIELD")
    paragraph.add_run("b?}}")
    source = tmp_path / "marker-field.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    assert report.reviews == ("ab",)
    content = review.read_text(encoding="utf-8")
    assert content == "ab\n"
    assert "\ufffc" not in content


def test_apply_terms_ignores_marker_inside_code_block(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    code_style = add_style(document, "SourceCode", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("{{?validation dataset?}}", style=code_style)
    document.add_paragraph("Teks {{?istilah baru?}} biasa.")
    source = tmp_path / "marker-kode.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts[0] == "{{?validation dataset?}}"
    assert texts[1] == "Teks istilah baru biasa."
    assert report.reviews == ("istilah baru",)
    assert review.read_text(encoding="utf-8") == "istilah baru\n"
    assert verify_terms(package, glossary).violations == ()


def test_apply_terms_removes_markers_in_non_body_paragraphs(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    caption_style = add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Judul {{?judul baru?}}", style=heading_style)
    document.add_paragraph("Gambar 1. Diagram {{?alur baru?}}", style=caption_style)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Sel {{?sel baru?}}"
    document.add_paragraph("Teks {{?istilah body?}}.")
    source = tmp_path / "marker-non-body.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts == [
        "Judul judul baru",
        "Gambar 1. Diagram alur baru",
        "Sel sel baru",
        "Teks istilah body.",
    ]
    assert report.reviews == ("judul baru", "alur baru", "sel baru", "istilah body")
    assert style_spans(package, "IstilahReview") == ["istilah body"]
    assert review.read_text(encoding="utf-8") == ("judul baru\nalur baru\nsel baru\nistilah body\n")
    assert verify_terms(package, glossary).violations == ()


def test_stage_terms_removes_non_body_markers_and_reviews_them(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [])
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Judul {{?judul baru?}}", style=heading_style)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Sel {{?sel baru?}}"
    source = tmp_path / "marker-non-body-stage.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    ctx = context(tmp_path, package, terms=True, body="", glossary=glossary_path)

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    assert result.metrics["skipped_non_body"] == 2
    assert result.metrics["markers_removed_non_body"] == 2
    review = review_path_for(tmp_path / "document.md")
    assert review.read_text(encoding="utf-8") == "judul baru\nsel baru\n"
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts == ["Judul judul baru", "Sel sel baru"]
    assert style_spans(package, "IstilahReview") == []


def test_apply_terms_processes_footnotes(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("deep learning", "yes")]))
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks body."]))
    add_footnotes(
        package,
        ["Catatan {{?istilah baru?}} deep learning."],
    )
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)

    footnote_texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml(FOOTNOTES_PART))
    ]
    assert footnote_texts == ["Catatan istilah baru deep learning."]
    assert report.reviews == ("istilah baru",)
    assert part_style_spans(package, FOOTNOTES_PART, "IstilahAsing") == ["deep learning"]
    assert verify_terms(package, glossary).violations == ()


def test_verify_terms_reports_footnote_term_and_marker(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("deep learning", "yes")]))
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks body."]))
    add_footnotes(package, ["Catatan deep learning dan {{?belum diputuskan?}}."])

    report = verify_terms(package, glossary)

    assert any("tanpa style IstilahAsing" in violation for violation in report.violations)
    assert any("masih ada penanda" in violation for violation in report.violations)


def test_verify_terms_footnote_label_uses_footnote_id(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("deep learning", "yes")]))
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks body."]))
    add_footnotes(package, ["Catatan deep learning."], ids=[7])

    report = verify_terms(package, glossary)

    assert any("Catatan kaki 7" in violation for violation in report.violations)
    assert not any("Catatan kaki 1" in violation for violation in report.violations)


def test_apply_terms_footnote_survives_save_and_reload(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("deep learning", "yes")]))
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks body."]))
    add_footnotes(
        package,
        ["Catatan {{?istilah baru?}} deep learning."],
        ids=[7],
    )
    review = tmp_path / ".laporan" / "istilah-baru.txt"

    report = apply_terms(package, glossary, review_path=review)
    saved = tmp_path / "footnote-tersimpan.docx"
    package.save(saved)

    reloaded = DocumentPackage.load(saved)
    raw = reloaded.part(FOOTNOTES_PART)
    assert b"{{?" not in raw
    assert b"?}}" not in raw
    footnote = reloaded.xml(FOOTNOTES_PART).find(f"{W}footnote")
    assert footnote is not None
    assert footnote.get(f"{W}id") == "7"
    assert footnote.find(f".//{W}footnoteRef") is not None
    footnote_texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(reloaded.xml(FOOTNOTES_PART))
    ]
    assert footnote_texts == ["Catatan istilah baru deep learning."]
    assert part_style_spans(reloaded, FOOTNOTES_PART, "IstilahAsing") == ["deep learning"]
    assert report.reviews == ("istilah baru",)
    assert verify_terms(reloaded, glossary).violations == ()


def test_verify_terms_allows_uniformly_italic_caption(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [("machine learning", "yes")])
    document = Document()
    caption_style = add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Gambar 1. machine learning", style=caption_style)
    source = tmp_path / "caption-italic.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    caption = next(iter_paragraphs(package.xml("word/document.xml")))
    format_caption_paragraph(
        caption,
        CaptionKind.FIGURE,
        CaptionSpec(label="Gambar", font=CaptionFontSpec(italic=True)),
    )
    runs = list(iter_runs(caption))
    assert runs
    for run in runs:
        italic = run.find(f"{W}rPr/{W}i")
        assert italic is not None
        assert italic.get(f"{W}val") == "1"
    ctx = context(tmp_path, package, terms=True, glossary=glossary_path)

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    assert verify_terms(package, load_glossary(glossary_path)).violations == ()


def test_verify_terms_rejects_term_style_in_uniform_italic_caption(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("dataset", "yes")]))
    document = Document()
    add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    add_style(document, "IstilahAsing", WD_STYLE_TYPE.CHARACTER)
    caption = document.add_paragraph("Gambar 1. Dataset", style="Caption")
    caption.runs[0].style = "IstilahAsing"
    source = tmp_path / "caption-italic-style.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    caption_element = next(iter_paragraphs(package.xml("word/document.xml")))
    format_caption_paragraph(
        caption_element,
        CaptionKind.FIGURE,
        CaptionSpec(label="Gambar", font=CaptionFontSpec(italic=True)),
    )

    report = verify_terms(package, glossary)

    assert any("IstilahAsing" in violation for violation in report.violations)


def test_verify_terms_rejects_uniform_italic_heading(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("machine learning", "yes")]))
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    heading = document.add_paragraph(style=heading_style)
    heading.add_run("machine learning").italic = True
    source = tmp_path / "heading-italic.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert any("italic manual" in violation for violation in report.violations)


def test_verify_terms_rejects_uniform_italic_table_cell(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("machine learning", "yes")]))
    document = Document()
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).paragraphs[0].add_run("machine learning").italic = True
    source = tmp_path / "cell-italic.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert any("italic manual" in violation for violation in report.violations)


def test_verify_terms_rejects_mixed_italic_caption(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("machine learning", "yes")]))
    document = Document()
    add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    caption = document.add_paragraph(style="Caption")
    caption.add_run("Gambar 1. ")
    caption.add_run("machine learning").italic = True
    source = tmp_path / "caption-mixed-italic.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert any("italic manual" in violation for violation in report.violations)


def test_list_review_items_footnote_uses_label(tmp_path: Path) -> None:
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks body."]))
    add_footnotes(package, ["Catatan {{?istilah baru?}}."], ids=[7])

    items = list_review_items(package)

    assert any(item.text == "istilah baru" and item.paragraph == "Catatan kaki 7" for item in items)


def test_verify_terms_rejects_styling_outside_prose(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("machine learning", "yes")]))
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    caption_style = add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    add_style(document, "IstilahAsing", WD_STYLE_TYPE.CHARACTER)

    heading = document.add_paragraph(style=heading_style)
    heading.add_run("Analisis ")
    heading.add_run("machine learning").italic = True
    caption = document.add_paragraph(style=caption_style)
    caption.add_run("Gambar 1. ")
    styled_caption = caption.add_run("Dataset")
    styled_caption.style = "IstilahAsing"
    table = document.add_table(rows=1, cols=1)
    cell_paragraph = table.cell(0, 0).paragraphs[0]
    cell_paragraph.add_run("Sel ")
    cell_paragraph.add_run("machine learning").italic = True
    source = tmp_path / "styling-non-prosa.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert any(
        "machine learning" in violation and "italic manual" in violation
        for violation in report.violations
    )
    assert any("IstilahAsing" in violation for violation in report.violations)
    assert any("non-prosa" in violation for violation in report.violations)


def test_apply_terms_counts_markers_removed_outside_prose(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Judul {{?satu?}}", style=heading_style)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Sel {{?dua?}}"
    document.add_paragraph("Teks {{?tiga?}}.")
    source = tmp_path / "hitung-marker.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.markers_removed_non_body == 2
    assert report.skipped_non_body == 2
    assert report.reviews == ("satu", "dua", "tiga")


def test_collect_markdown_terms_ignores_fenced_code() -> None:
    body = "Teks dengan {{?istilah luar?}}.\n\n```markdown\n{{?contoh kode?}}\n```\n"

    assert collect_markdown_terms(body) == ("istilah luar",)


@pytest.mark.parametrize(
    "body",
    [
        "> ```markdown\n> {{?validation dataset?}}\n> ```\n\n{{?istilah luar?}}\n",
        (
            "- langkah\n"
            "    ```markdown\n"
            "    {{?validation dataset?}}\n"
            "    ```\n\n"
            "{{?istilah luar?}}\n"
        ),
        "Teks.\n\n    {{?validation dataset?}}\n\n{{?istilah luar?}}\n",
        "\t```markdown\n\t{{?validation dataset?}}\n\t```\n\n{{?istilah luar?}}\n",
    ],
)
def test_collect_markdown_terms_ignores_code_containers(body: str) -> None:
    assert collect_markdown_terms(body) == ("istilah luar",)


def test_collect_markdown_terms_ignores_marker_inside_inline_code() -> None:
    body = "Contoh `{{?contoh kode?}}` dan {{?istilah luar?}}."

    assert collect_markdown_terms(body) == ("istilah luar",)


@pytest.mark.parametrize(
    "body",
    [
        "Contoh `kode\n{{?contoh kode?}}` dan {{?istilah luar?}}.",
        "<pre>\n{{?contoh kode?}}\n</pre>\n\n{{?istilah luar?}}\n",
        "<code>{{?contoh kode?}}</code> dan {{?istilah luar?}}\n",
    ],
)
def test_collect_markdown_terms_ignores_multiline_and_html_code(body: str) -> None:
    assert collect_markdown_terms(body) == ("istilah luar",)


def test_collect_markdown_terms_does_not_cross_block_boundary() -> None:
    body = "Teks `kode\n# Judul\n{{?istilah luar?}}` selesai.\n"

    assert collect_markdown_terms(body) == ("istilah luar",)


def test_collect_markdown_terms_sees_marker_in_table_after_code_span() -> None:
    body = "Teks `kode\n| A | B |\n| --- | --- |\n| {{?sel tabel?}} | 2 |\n` selesai.\n"

    assert collect_markdown_terms(body) == ("sel tabel",)


def test_collect_markdown_terms_accepts_inline_code_inside_marker() -> None:
    assert collect_markdown_terms("Gunakan {{?`request_id`?}}.") == ("request_id",)


def test_apply_terms_uses_configured_code_styles(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()
    code_style = add_style(document, "Kode", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("training data", style=code_style)
    inline_style = add_style(document, "KodeChar", WD_STYLE_TYPE.CHARACTER)
    paragraph = document.add_paragraph("Awal ")
    inline = paragraph.add_run("training data")
    inline.style = inline_style
    paragraph.add_run(" akhir")
    source = tmp_path / "kode-kustom.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary, detect_styles=("Kode", "KodeChar"))

    assert report.applied == 0
    assert style_spans(package, "IstilahAsing") == []
    assert (
        verify_terms(
            package,
            glossary,
            detect_styles=("Kode", "KodeChar"),
        ).violations
        == ()
    )


def test_verify_fails_for_plain_text(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    package = DocumentPackage.load(make_docx(tmp_path, ["training data"]))

    report = verify_terms(package, glossary)

    assert report.violations
    assert "tanpa style IstilahAsing" in report.violations[0]


def test_verify_paragraph_number_counts_code_paragraphs(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()
    code_style = add_style(document, "SourceCode", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("contoh kode", style=code_style)
    document.add_paragraph("training data")
    source = tmp_path / "nomor-paragraf.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert report.violations
    assert report.violations[0].startswith("Paragraf 2:")


def test_verify_fails_for_remaining_marker(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, []))
    package = DocumentPackage.load(make_docx(tmp_path, ["Bagian {{?belum diputuskan?}}."]))

    report = verify_terms(package, glossary)

    assert report.violations
    assert "masih ada penanda" in report.violations[0]


def test_verify_ignores_italic_no_entry(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("data", "no")]))
    document = Document()
    run = document.add_paragraph().add_run("data")
    run.italic = True
    path = tmp_path / "data-miring.docx"
    document.save(path)

    report = verify_terms(DocumentPackage.load(path), glossary)

    assert report.violations == ()


def test_external_hyperlink_and_field_untouched(tmp_path: Path) -> None:
    glossary = load_glossary(write_glossary(tmp_path, [("training data", "yes")]))
    document = Document()

    hyperlink_paragraph = document.add_paragraph("Awal ")
    add_external_hyperlink(
        hyperlink_paragraph,
        "training data",
        "https://example.com",
    )
    hyperlink_paragraph.add_run(" akhir")

    field_paragraph = document.add_paragraph("Awal ")
    add_complex_field(field_paragraph, "training data")
    field_paragraph.add_run(" akhir")

    source = tmp_path / "aman.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = apply_terms(package, glossary)

    assert report.applied == 0
    assert style_spans(package, "IstilahAsing") == []
    assert verify_terms(package, glossary).violations == ()
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts == ["Awal training data akhir", "Awal training data akhir"]


def test_marker_validation() -> None:
    assert [marker.content for marker in iter_markers("{{?satu?}}")] == ["satu"]
    for value in (
        "{{??}}",
        "{{? ?}}",
        "{{?tanpa penutup",
        "{{?a\nb?}}",
        "{{?`a\nb`?}}",
        "teks ??}}",
    ):
        with pytest.raises(MarkerError):
            list(iter_markers(value))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("{{?a??b?}}", "a??b"),
        ("{{?`a??b`?}}", "`a??b`"),
        ("{{?`{{x}}`?}}", "`{{x}}`"),
        ("{{?`x` dan y?}}", "`x` dan y"),
    ],
)
def test_marker_allows_question_marks_and_braces_in_code(value: str, expected: str) -> None:
    assert [marker.content for marker in iter_markers(value)] == [expected]


def test_collect_markdown_terms_with_code_markers() -> None:
    body = "{{?a??b?}} dan {{?`a??b`?}} dan {{?`{{x}}`?}} dan {{?`x` dan y?}}"

    assert collect_markdown_terms(body) == ("a??b", "{{x}}", "x dan y")


def test_resolver_unified_style(tmp_path: Path) -> None:
    package = DocumentPackage.load(make_docx(tmp_path, ["data"]))
    ensure_styles(package)

    resolution = resolve_style(package, "IstilahAsing")

    assert isinstance(resolution, StyleResolution)
    assert resolution.italic is True
    assert resolution.lang == "en-US"


# ---------------------------------------------------------------------------
# Stage
# ---------------------------------------------------------------------------


def test_stage_terms_off_does_not_write_review(tmp_path: Path) -> None:
    package = DocumentPackage.load(make_docx(tmp_path, ["training data"]))
    before = package.part("word/document.xml")
    ctx = context(tmp_path, package, terms=False)

    stage = TermsStage()
    result = stage.run(ctx)

    assert stage.enabled(ctx) is False
    assert result.status == "skipped"
    assert result.changed is False
    assert package.part("word/document.xml") == before
    assert not (tmp_path / ".laporan").exists()


def test_stage_terms_default_on_applies_format_terms(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    write_format_terms(format_dir, ["survival analysis", "machine learning"])
    package = DocumentPackage.load(
        make_docx(tmp_path, ["Sistem memakai Survival Analysis dan machine learning."])
    )
    ctx = context(
        tmp_path,
        package,
        terms=False,
        format_value=SimpleNamespace(path=format_dir),
    )

    stage = TermsStage()
    result = stage.run(ctx)

    assert stage.enabled(ctx) is True
    assert result.status == "ok"
    assert result.changed is True
    assert result.metrics["applied"] == 2
    assert result.metrics["mode"] == "format"
    assert style_spans(package, "IstilahAsing") == ["Survival Analysis", "machine learning"]
    assert (
        verify_terms(
            package,
            load_glossary(
                write_glossary(
                    tmp_path,
                    [("survival analysis", "yes"), ("machine learning", "yes")],
                    filename="combined.tsv",
                )
            ),
        ).violations
        == ()
    )
    assert not (tmp_path / ".laporan").exists()


def test_stage_terms_default_skips_without_format_file(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    format_dir.mkdir()
    package = DocumentPackage.load(make_docx(tmp_path, ["machine learning"]))
    before = package.part("word/document.xml")
    ctx = context(
        tmp_path,
        package,
        terms=False,
        format_value=SimpleNamespace(path=format_dir),
    )

    stage = TermsStage()

    assert stage.enabled(ctx) is False
    result = stage.run(ctx)
    assert result.status == "skipped"
    assert result.changed is False
    assert package.part("word/document.xml") == before


def test_stage_terms_default_keeps_markers_and_unmatched_text(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    write_format_terms(format_dir, ["machine learning"])
    package = DocumentPackage.load(make_docx(tmp_path, ["Gunakan {{?machine learning?}}."]))
    before = package.part("word/document.xml")
    ctx = context(
        tmp_path,
        package,
        terms=False,
        format_value=SimpleNamespace(path=format_dir),
    )

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    assert result.metrics["applied"] == 0
    assert result.changed is False
    assert package.part("word/document.xml") == before
    assert style_spans(package, "IstilahAsing") == []
    text = paragraph_text(next(iter_paragraphs(package.xml("word/document.xml"))))
    assert text == "Gunakan {{?machine learning?}}."


def test_stage_terms_opt_in_merges_format_terms(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    write_format_terms(format_dir, ["survival analysis"])
    glossary_path = write_glossary(tmp_path, [("machine learning", "yes")])
    package = DocumentPackage.load(make_docx(tmp_path, ["survival analysis dan machine learning."]))
    ctx = context(
        tmp_path,
        package,
        terms=True,
        glossary=glossary_path,
        format_value=SimpleNamespace(path=format_dir),
    )

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    assert result.metrics["applied"] == 2
    assert result.metrics["mode"] == "glossary"
    assert style_spans(package, "IstilahAsing") == ["survival analysis", "machine learning"]
    combined = write_glossary(
        tmp_path,
        [("machine learning", "yes"), ("survival analysis", "yes")],
        filename="combined.tsv",
    )
    assert verify_terms(package, load_glossary(combined)).violations == ()
    assert review_path_for(tmp_path / "document.md").is_file()


def test_stage_terms_on_override_user_wins(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [("data", "yes")])
    package = DocumentPackage.load(make_docx(tmp_path, ["data dan data lain"]))
    ctx = context(tmp_path, package, terms=True, glossary=glossary_path)

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    assert result.changed is True
    assert result.metrics["applied"] == 2
    assert style_spans(package, "IstilahAsing") == ["data", "data"]
    review = review_path_for(tmp_path / "document.md")
    assert review == tmp_path / ".laporan" / "istilah-baru.txt"
    assert review.is_file()
    assert verify_terms(package, load_glossary(glossary_path)).violations == ()


def test_stage_review_ignores_marker_inside_code_block(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [])
    document = Document()
    code_style = add_style(document, "SourceCode", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("{{?validation dataset?}}", style=code_style)
    source = tmp_path / "marker-kode.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    body = "```markdown\n{{?validation dataset?}}\n```\n"
    ctx = context(tmp_path, package, terms=True, body=body, glossary=glossary_path)

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    review = review_path_for(tmp_path / "document.md")
    assert review.read_text(encoding="utf-8") == ""
    text = paragraph_text(next(iter_paragraphs(package.xml("word/document.xml"))))
    assert text == "{{?validation dataset?}}"


def test_stage_review_excludes_markers_inside_all_code_forms(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [])
    package = DocumentPackage.load(make_docx(tmp_path, ["Teks biasa."]))
    body = (
        "> ```markdown\n> {{?satu?}}\n> ```\n\n"
        "- langkah\n"
        "    ```markdown\n"
        "    {{?dua?}}\n"
        "    ```\n\n"
        "Teks.\n\n"
        "    {{?tiga?}}\n\n"
        "\t```markdown\n\t{{?empat?}}\n\t```\n"
    )
    ctx = context(tmp_path, package, terms=True, body=body, glossary=glossary_path)

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    review = review_path_for(tmp_path / "document.md")
    assert review.read_text(encoding="utf-8") == ""


def test_stage_uses_format_code_detect_styles(tmp_path: Path) -> None:
    glossary_path = write_glossary(tmp_path, [("training data", "yes")])
    document = Document()
    code_style = add_style(document, "KodeKustom", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("training data {{?istilah kode?}}", style=code_style)
    document.add_paragraph("training data di teks biasa")
    source = tmp_path / "kode-kustom-stage.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    body = "```text\n{{?istilah kode?}}\n```\n"
    ctx = context(
        tmp_path,
        package,
        terms=True,
        body=body,
        glossary=glossary_path,
        format_value=code_format_with_detect_styles("KodeKustom"),
    )

    result = TermsStage().run(ctx)

    assert result.status == "ok"
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert texts[0] == "training data {{?istilah kode?}}"
    assert texts[1] == "training data di teks biasa"
    assert style_spans(package, "IstilahAsing") == ["training data"]
    review = review_path_for(tmp_path / "document.md")
    assert review.read_text(encoding="utf-8") == ""


@pytest.mark.integration
@pytest.mark.skipif(
    not pandoc_available(),
    reason="Pandoc diperlukan untuk build end-to-end",
)
@pytest.mark.parametrize(
    ("marker", "expected", "inline_text"),
    [
        ("{{?`request_id`?}}", "request_id", "request_id"),
        ("{{?a??b?}}", "a??b", None),
        ("{{?`a??b`?}}", "a??b", "a??b"),
        ("{{?`{{x}}`?}}", "{{x}}", "{{x}}"),
        ("{{?`x` dan y?}}", "x dan y", "x"),
    ],
)
def test_stage_terms_marker_with_inline_code_end_to_end(
    tmp_path: Path,
    marker: str,
    expected: str,
    inline_text: str | None,
) -> None:
    project = tmp_path / "project"
    shutil.copytree(MINIMAL_FIXTURE, project)
    document = project / "document.md"
    document.write_text(
        document.read_text(encoding="utf-8").replace(
            "Isi pembahasan dengan `inline code`.",
            f"Gunakan {marker}.",
        ),
        encoding="utf-8",
        newline="\n",
    )

    result = build_docx(document, out=tmp_path / "out", terms=True)

    assert result.terms is not None
    review = result.terms.read_text(encoding="utf-8")
    assert review == f"{expected}\n"
    assert "\ufffc" not in review
    package = DocumentPackage.load(result.docx)
    runs = [
        run
        for paragraph in iter_paragraphs(package.xml("word/document.xml"))
        for run in iter_runs(paragraph)
    ]
    texts = [
        (
            "".join(node.text or "" for node in run.findall(f"{W}t")),
            run_style(run),
        )
        for run in runs
    ]
    assert ("Gunakan ", None) in texts
    if inline_text is None:
        assert (expected, "IstilahReview") in texts
    else:
        assert (inline_text, "VerbatimChar") in texts
        assert all(
            style not in {"IstilahAsing", "IstilahReview"}
            for text, style in texts
            if text == inline_text
        )


@pytest.mark.integration
@pytest.mark.skipif(
    not pandoc_available(),
    reason="Pandoc diperlukan untuk build end-to-end",
)
def test_stage_terms_removes_markers_in_pandoc_table_and_caption(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(MINIMAL_FIXTURE, project)
    document = project / "document.md"
    document.write_text(
        document.read_text(encoding="utf-8").replace(
            "Isi pembahasan dengan `inline code`.",
            "Isi pembahasan.\n\n"
            ": Tabel {{?judul tabel?}}\n\n"
            "| A | B |\n"
            "| --- | --- |\n"
            "| Sel {{?sel tabel?}} | 2 |\n",
        ),
        encoding="utf-8",
        newline="\n",
    )

    result = build_docx(document, out=tmp_path / "out", terms=True)

    package = DocumentPackage.load(result.docx)
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert not any("{{?" in text for text in texts)
    assert any(text.endswith("judul tabel") for text in texts)
    assert any("Sel sel tabel" in text for text in texts)
    assert result.terms is not None
    review = result.terms.read_text(encoding="utf-8")
    assert "judul tabel" in review
    assert "sel tabel" in review


@pytest.mark.integration
@pytest.mark.skipif(
    not pandoc_available(),
    reason="Pandoc diperlukan untuk build end-to-end",
)
def test_stage_terms_processes_pandoc_footnotes(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(MINIMAL_FIXTURE, project)
    document = project / "document.md"
    document.write_text(
        document.read_text(encoding="utf-8").replace(
            "Isi penutup.",
            "Isi penutup.[^catatan]\n\n[^catatan]: Catatan {{?istilah baru?}} deep learning.",
        ),
        encoding="utf-8",
        newline="\n",
    )

    result = build_docx(document, out=tmp_path / "out", terms=True)

    package = DocumentPackage.load(result.docx)
    assert package.has_part(FOOTNOTES_PART)
    document_root = package.xml("word/document.xml")
    reference = document_root.find(f".//{W}footnoteReference")
    assert reference is not None
    reference_id = reference.get(f"{W}id")
    assert reference_id is not None
    footnotes_root = package.xml(FOOTNOTES_PART)
    content_footnotes = [
        footnote
        for footnote in footnotes_root.findall(f"{W}footnote")
        if footnote.find(f".//{W}footnoteRef") is not None
    ]
    assert len(content_footnotes) == 1
    assert content_footnotes[0].get(f"{W}id") == reference_id
    footnote_texts = [paragraph_text(paragraph) for paragraph in iter_paragraphs(footnotes_root)]
    assert any("Catatan istilah baru deep learning." in text for text in footnote_texts)
    raw_footnotes = package.part(FOOTNOTES_PART)
    assert b"{{?" not in raw_footnotes
    assert b"?}}" not in raw_footnotes
    assert part_style_spans(package, FOOTNOTES_PART, "IstilahAsing") == ["deep learning"]
    assert result.terms is not None
    assert "istilah baru" in result.terms.read_text(encoding="utf-8")


@pytest.mark.integration
@pytest.mark.skipif(
    not pandoc_available(),
    reason="Pandoc diperlukan untuk build end-to-end",
)
def test_build_example_defaults_to_format_terms(tmp_path: Path) -> None:
    project = tmp_path / "proposal"
    shutil.copytree(PROPOSAL_EXAMPLE, project)
    document = project / "document.md"

    result = build_docx(document, out=tmp_path / "out")

    assert result.terms is None
    package = DocumentPackage.load(result.docx)
    spans = style_spans(package, "IstilahAsing")
    assert spans
    assert any("pipeline" in span.casefold() for span in spans)
    texts = [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]
    assert any("pipeline" in text.casefold() for text in texts)
    assert not (project / ".laporan" / "istilah-baru.txt").exists()


@pytest.mark.integration
@pytest.mark.skipif(
    not pandoc_available(),
    reason="Pandoc diperlukan untuk build end-to-end",
)
def test_build_example_hash_changes_only_for_term_formatting_and_styles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proposal"
    shutil.copytree(PROPOSAL_EXAMPLE, project)
    document = project / "document.md"

    with monkeypatch.context() as patch:
        patch.setattr(terms_stage, "find_format_terms", lambda format_value: None)
        plain = build_docx(document, out=tmp_path / "plain")

    styled = build_docx(document, out=tmp_path / "styled")

    assert plain.docx.read_bytes() != styled.docx.read_bytes()
    plain_parts = docx_parts(plain.docx)
    styled_parts = docx_parts(styled.docx)
    assert plain_parts.keys() == styled_parts.keys()
    changed = {name for name in plain_parts if plain_parts[name] != styled_parts[name]}
    assert changed
    assert changed <= {"word/document.xml", "word/styles.xml"}

    plain_package = DocumentPackage.load(plain.docx)
    styled_package = DocumentPackage.load(styled.docx)
    plain_texts = [
        paragraph_text(paragraph)
        for paragraph in iter_paragraphs(plain_package.xml("word/document.xml"))
    ]
    styled_texts = [
        paragraph_text(paragraph)
        for paragraph in iter_paragraphs(styled_package.xml("word/document.xml"))
    ]
    assert styled_texts == plain_texts
    assert style_spans(plain_package, "IstilahAsing") == []
    assert style_spans(styled_package, "IstilahAsing")


def test_stage_terms_gate_verify_fails(tmp_path: Path, monkeypatch) -> None:
    glossary_path = write_glossary(tmp_path, [("training data", "yes")])
    package = DocumentPackage.load(make_docx(tmp_path, ["training data"]))
    ctx = context(tmp_path, package, terms=True, glossary=glossary_path)

    monkeypatch.setattr(
        terms_stage,
        "verify_terms",
        lambda package, glossary, *, detect_styles=None: TermsVerifyReport(
            violations=("pelanggaran uji",),
            warnings=(),
        ),
    )

    with pytest.raises(TermsError) as error:
        TermsStage().run(ctx)

    assert "verifikasi istilah gagal" in str(error.value)


def test_stage_terms_without_package(tmp_path: Path) -> None:
    ctx = context(tmp_path, package=None)  # type: ignore[arg-type]

    with pytest.raises(TermsError):
        TermsStage().run(ctx)


def test_resolve_glossary_package_and_user_override(tmp_path: Path) -> None:
    (tmp_path / "document.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")
    write_glossary(tmp_path, [("data", "yes")])

    glossary = resolve_glossary(tmp_path / "document.md")

    assert glossary.entries["data"].italic is True
    assert glossary.source == tmp_path / "istilah.tsv"


def _missing_package_glossary() -> Path:
    raise AssetError(
        "glosarium paket tidak ditemukan",
        code="CFG-ASSET-MISSING",
    )


def test_resolve_glossary_missing_package_fails_with_user_glossary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_glossary(tmp_path, [("data", "yes")])
    monkeypatch.setattr(terms_stage.paths, "glossary_file", _missing_package_glossary)

    with pytest.raises(AssetError) as caught:
        resolve_glossary(tmp_path / "document.md")

    assert caught.value.code == "CFG-ASSET-MISSING"


def test_resolve_glossary_missing_package_fails_with_explicit_glossary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    override = load_glossary(write_glossary(tmp_path, [("data", "yes")]))
    monkeypatch.setattr(terms_stage.paths, "glossary_file", _missing_package_glossary)

    with pytest.raises(AssetError) as caught:
        resolve_glossary(tmp_path / "document.md", override)

    assert caught.value.code == "CFG-ASSET-MISSING"


def test_resolve_glossary_rejects_unsupported_override_type(tmp_path: Path) -> None:
    with pytest.raises(GlossaryError) as caught:
        resolve_glossary(tmp_path / "document.md", object())

    assert caught.value.code == "GLOSSARY-TYPE"
    assert caught.value.path == tmp_path / "document.md"


def test_resolve_glossary_explicit_path_wins_over_package(tmp_path: Path) -> None:
    (tmp_path / "document.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")
    explicit = write_glossary(
        tmp_path,
        [("data", "yes"), ("explicit only", "yes")],
        filename="explicit.tsv",
    )

    glossary = resolve_glossary(tmp_path / "document.md", explicit)

    assert glossary.entries["data"].italic is True
    assert glossary.entries["explicit only"].italic is True
    assert glossary.source == explicit


def test_resolve_glossary_local_user_wins_over_explicit_path(tmp_path: Path) -> None:
    (tmp_path / "document.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")
    explicit = write_glossary(
        tmp_path,
        [("data", "yes"), ("explicit only", "yes")],
        filename="explicit.tsv",
    )
    local = write_glossary(tmp_path, [("data", "no"), ("big data", "no")])

    glossary = resolve_glossary(tmp_path / "document.md", explicit)

    assert glossary.entries["data"].italic is False
    assert glossary.entries["big data"].italic is False
    assert glossary.entries["explicit only"].italic is True
    assert glossary.source == local


def test_resolve_glossary_local_user_wins_over_explicit_glossary(tmp_path: Path) -> None:
    (tmp_path / "document.md").write_text("---\ntitle: x\n---\n", encoding="utf-8")
    explicit = load_glossary(
        write_glossary(
            tmp_path,
            [("data", "yes"), ("explicit only", "yes")],
            filename="explicit-glossary.tsv",
        )
    )
    local = write_glossary(tmp_path, [("data", "no"), ("big data", "no")])

    glossary = resolve_glossary(tmp_path / "document.md", explicit)

    assert glossary.entries["data"].italic is False
    assert glossary.entries["big data"].italic is False
    assert glossary.entries["explicit only"].italic is True
    assert glossary.source == local
