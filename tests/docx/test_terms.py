"""Tes daftar istilah asing tingkat format dan penerapannya ke paragraf body."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE

from autooffice.docx import paths
from autooffice.docx.config import load_format
from autooffice.docx.package import DocumentPackage
from autooffice.docx.package.paragraphs import paragraph_text
from autooffice.docx.package.xml import iter_paragraphs, iter_runs
from autooffice.docx.terms import (
    FOREIGN_TERM_STYLE,
    GlossaryError,
    apply_terms,
    find_format_terms,
    load_format_terms,
    match_prose_terms,
    verify_terms,
)

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PACKAGE_TERMS = frozenset(
    {
        "survival analysis",
        "machine learning",
        "deep learning",
        "remaining useful life",
        "right-censored",
        "fouling",
        "scaling",
        "dataset",
        "pipeline",
        "baseline",
        "censoring",
        "hazard",
        "survival-aware",
        "run-to-failure",
        "clean-in-place",
        "design principles",
        "trade-off",
        "dashboard",
        "overfitting",
        "random survival forest",
        "deep survival learning",
        "design science research",
        "predictive maintenance",
        "proportional hazards",
        "differential pressure",
        "transfer learning",
        "data augmentation",
        "expert review",
        "soft failure",
        "deep survival",
        "time-to-event",
        "partial likelihood",
        "specific flux",
        "salt passage",
        "missing values",
        "survival function",
        "cost-risk",
        "water reuse",
    }
)


def write_format_terms(tmp_path: Path, text: str, name: str = "terms.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def format_glossary(tmp_path: Path, terms: list[str]):
    lines = ["terms:"]
    lines.extend(f"  - {term}" for term in terms)
    path = write_format_terms(tmp_path, "\n".join(lines) + "\n")
    return load_format_terms(path)


def make_docx(tmp_path: Path, paragraphs: list[str], name: str = "dokumen.docx") -> Path:
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    path = tmp_path / name
    document.save(path)
    return path


def add_style(document, name: str, style_type: WD_STYLE_TYPE):
    for style in document.styles:
        if style.name == name:
            return style
    return document.styles.add_style(name, style_type)


def run_style(run) -> str | None:
    rpr = run.find(f"{W}rPr")
    if rpr is None:
        return None
    rstyle = rpr.find(f"{W}rStyle")
    if rstyle is None:
        return None
    return rstyle.get(f"{W}val")


def foreign_term_spans(package: DocumentPackage) -> list[str]:
    spans: list[str] = []
    current: list[str] = []
    for paragraph in iter_paragraphs(package.xml("word/document.xml")):
        for run in iter_runs(paragraph):
            text = "".join(node.text or "" for node in run.findall(f"{W}t"))
            if run_style(run) == FOREIGN_TERM_STYLE:
                current.append(text)
            elif current:
                spans.append("".join(current))
                current = []
            if not text:
                continue
        if current:
            spans.append("".join(current))
            current = []
    if current:
        spans.append("".join(current))
    return spans


def all_texts(package: DocumentPackage) -> list[str]:
    return [
        paragraph_text(paragraph) for paragraph in iter_paragraphs(package.xml("word/document.xml"))
    ]


# ---------------------------------------------------------------------------
# Loader terms.yaml
# ---------------------------------------------------------------------------


def test_load_format_terms_reads_list_as_italic_glossary(tmp_path: Path) -> None:
    path = write_format_terms(
        tmp_path,
        "# istilah format\nterms:\n  - survival analysis\n  - Machine Learning\n",
    )

    glossary = load_format_terms(path)

    assert glossary.source == path
    assert len(glossary) == 2
    assert glossary.entries["survival analysis"].term == "survival analysis"
    assert glossary.entries["machine learning"].term == "Machine Learning"
    assert all(entry.italic for entry in glossary)


def test_load_format_terms_allows_empty_list(tmp_path: Path) -> None:
    path = write_format_terms(tmp_path, "terms: []\n")

    glossary = load_format_terms(path)

    assert len(glossary) == 0
    assert glossary.source == path


@pytest.mark.parametrize(
    ("content", "code"),
    [
        ("other:\n  - survival analysis\n", "FORMAT-TERMS-MISSING"),
        ("terms: survival analysis\n", "FORMAT-TERMS-TYPE"),
        ("terms:\n  - 3\n", "FORMAT-TERMS-ENTRY"),
        ("terms:\n  - '  '\n", "FORMAT-TERMS-ENTRY"),
        ("terms:\n  - dataset\n  - Dataset\n", "FORMAT-TERMS-DUPLICATE"),
        ("terms:\n  - dataset\nunknown: true\n", "FORMAT-TERMS-KEY"),
        ("terms:\n  - [belum, valid\n", "CFG-YAML"),
    ],
)
def test_load_format_terms_rejects_invalid_mapping(
    tmp_path: Path,
    content: str,
    code: str,
) -> None:
    path = write_format_terms(tmp_path, content)

    with pytest.raises(GlossaryError) as error:
        load_format_terms(path)

    assert error.value.code == code


def test_find_format_terms_uses_format_directory(tmp_path: Path) -> None:
    path = write_format_terms(tmp_path, "terms:\n  - dataset\n")

    assert find_format_terms(SimpleNamespace(path=tmp_path)) == path


def test_find_format_terms_absent() -> None:
    assert find_format_terms(None) is None
    assert find_format_terms(object()) is None
    assert find_format_terms(SimpleNamespace(path=None)) is None


def test_find_format_terms_without_file(tmp_path: Path) -> None:
    assert find_format_terms(SimpleNamespace(path=tmp_path)) is None


def test_package_format_terms_file_matches_contract() -> None:
    format_spec = load_format("undip-msi")
    path = find_format_terms(format_spec)

    assert path == paths.format_dir("undip-msi") / "terms.yaml"
    assert path is not None
    glossary = load_format_terms(path)

    assert len(glossary) == len(PACKAGE_TERMS)
    assert {entry.term for entry in glossary} == PACKAGE_TERMS
    assert all(entry.italic for entry in glossary)


# ---------------------------------------------------------------------------
# Pencocokan aman di paragraf body
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Survival Analysis dipakai.", ["survival analysis"]),
        ("datasets dan baselines", []),
        ("(Survival Analysis, 2020) machine learning", ["machine learning"]),
        ("(Smith et al.) dan baseline", ["baseline"]),
        ("(lihat 2020) dan baseline", ["baseline"]),
        ("https://example.com/dataset dan baseline", ["baseline"]),
        ("www.example.com/dataset dan baseline", ["baseline"]),
        ("user@dataset.example dan baseline", ["baseline"]),
        ("(CIP) dan baseline", ["baseline"]),
        ("[1, 2] dan baseline", ["baseline"]),
        ("{{?dataset?}} dan baseline", ["baseline"]),
    ],
)
def test_match_prose_terms_protects_citation_url_abbreviation(
    tmp_path: Path,
    text: str,
    expected: list[str],
) -> None:
    glossary = format_glossary(
        tmp_path,
        ["survival analysis", "machine learning", "dataset", "baseline", "cip"],
    )

    matches = match_prose_terms(text, glossary)

    assert [match.entry.term for match in matches] == expected


def test_apply_terms_only_touches_prose_and_keeps_text(tmp_path: Path) -> None:
    glossary = format_glossary(
        tmp_path,
        ["survival analysis", "machine learning", "dataset", "baseline", "clean-in-place"],
    )
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    caption_style = add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    cover_style = add_style(document, "CoverTitle", WD_STYLE_TYPE.PARAGRAPH)
    toc_style = add_style(document, "TOCHeading", WD_STYLE_TYPE.PARAGRAPH)
    inline_style = add_style(document, "VerbatimChar", WD_STYLE_TYPE.CHARACTER)

    document.add_paragraph("Sistem memakai survival analysis untuk prediksi.")
    document.add_paragraph("Survival Analysis", style=heading_style)
    document.add_paragraph("Gambar 1. Survival Analysis", style=caption_style)
    document.add_paragraph("Survival Analysis", style=cover_style)
    document.add_paragraph("Survival Analysis", style=toc_style)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "survival analysis"
    document.add_paragraph("Menurut (Survival Analysis, 2020), machine learning dipakai.")
    document.add_paragraph("Rujukan https://example.com/dataset berisi baseline.")
    document.add_paragraph("Metode (CIP) dan clean-in-place serta baseline.")
    inline_paragraph = document.add_paragraph("Awal ")
    inline_run = inline_paragraph.add_run("machine learning")
    inline_run.style = inline_style
    inline_paragraph.add_run(" akhir.")
    source = tmp_path / "body.docx"
    document.save(source)
    package = DocumentPackage.load(source)
    before = all_texts(package)

    report = apply_terms(package, glossary)

    assert report.applied == 5
    assert foreign_term_spans(package) == [
        "survival analysis",
        "machine learning",
        "baseline",
        "clean-in-place",
        "baseline",
    ]
    assert all_texts(package) == before
    inline_paragraphs = [
        paragraph
        for paragraph in iter_paragraphs(package.xml("word/document.xml"))
        if paragraph_text(paragraph) == "Awal machine learning akhir."
    ]
    assert len(inline_paragraphs) == 1
    inline_runs = [
        (
            "".join(node.text or "" for node in run.findall(f"{W}t")),
            run_style(run),
        )
        for run in iter_runs(inline_paragraphs[0])
    ]
    assert inline_runs == [
        ("Awal ", None),
        ("machine learning", "VerbatimChar"),
        (" akhir.", None),
    ]
    assert verify_terms(package, glossary).violations == ()


def test_verify_terms_ignores_protected_and_non_body_occurrences(tmp_path: Path) -> None:
    glossary = format_glossary(tmp_path, ["survival analysis"])
    document = Document()
    heading_style = add_style(document, "Heading 1", WD_STYLE_TYPE.PARAGRAPH)
    caption_style = add_style(document, "Caption", WD_STYLE_TYPE.PARAGRAPH)
    document.add_paragraph("Survival Analysis", style=heading_style)
    document.add_paragraph("Gambar 1. Survival Analysis", style=caption_style)
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "survival analysis"
    document.add_paragraph("Lihat (Survival Analysis, 2020).")
    document.add_paragraph("Rujukan https://example.com/survival-analysis.")
    source = tmp_path / "proteksi.docx"
    document.save(source)
    package = DocumentPackage.load(source)

    report = verify_terms(package, glossary)

    assert report.violations == ()


def test_apply_terms_still_reports_plain_body_term(tmp_path: Path) -> None:
    glossary = format_glossary(tmp_path, ["survival analysis"])
    package = DocumentPackage.load(make_docx(tmp_path, ["Survival Analysis"]))

    report = verify_terms(package, glossary)

    assert report.violations
    assert "tanpa style IstilahAsing" in report.violations[0]
