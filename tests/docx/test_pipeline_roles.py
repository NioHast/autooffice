"""Tes rencana peran section, metadata pipeline, dan numbering heading package."""

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree

from autooffice.docx.engine import pipeline
from autooffice.docx.errors import PipelineError
from autooffice.docx.package import (
    DOCUMENT_PART,
    DocumentPackage,
    SectionError,
    apply_sections,
    iter_sections,
)
from autooffice.docx.package.docx import W

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"


class _FakePackage:
    """Package port yang mencatat peran tanpa membaca atau menulis DOCX nyata."""

    def __init__(self) -> None:
        self.roles: tuple[str, ...] = ()
        self.heading_num_id: int | None = None
        self.saved: Path | None = None

    def open(self, path: str | Path) -> None:
        """Abaikan DOCX mentah dari Pandoc palsu."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Catat rencana peran yang diterima package."""
        self.roles = tuple(roles)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Catat ``numId`` numbering heading yang diminta."""
        self.heading_num_id = num_id

    def verify(self) -> None:
        """Abaikan verifikasi package pada test alur."""

    def save(self, path: str | Path) -> None:
        """Tulis byte sintetis agar manifest punya tujuan nyata."""
        self.saved = Path(path)
        self.saved.write_bytes(b"docx")


class _FakeRunner:
    """Pemanggil Pandoc palsu yang mencatat argv pipeline."""

    def __init__(self) -> None:
        self.command: tuple[str, ...] = ()

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan kembalikan proses sukses."""
        self.command = command
        return SimpleNamespace(returncode=0, stdout="", stderr="")


class _MismatchPackage(_FakePackage):
    """Package port yang menolak rencana peran seperti section count nyata."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Lempar ``SectionError`` dengan jumlah section sebenarnya."""
        raise SectionError("jumlah peran 2 tidak sama dengan jumlah section 3")


def _source(tmp_path: Path, body: str, *, heading_numbering: str | None = None) -> Path:
    """Tulis ``document.md`` minimal yang lolos validasi front matter."""
    extra = "" if heading_numbering is None else f"heading_numbering: {heading_numbering}\n"
    path = tmp_path / "document.md"
    path.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\nstructure: thesis\n"
        + extra
        + "---\n\n"
        + body,
        encoding="utf-8",
    )
    return path


def _twelve_section_markdown() -> str:
    """Markdown dengan 12 section: cover, 2 front, 8 body, dan 1 back."""
    lines = [
        "<!-- section: cover -->",
        "<!-- section-break -->",
        "<!-- section: front -->",
        "# Lembar Pengesahan",
        "# Kata Pengantar",
        "<!-- section: body -->",
        *[f"# Bab {number}" for number in range(1, 9)],
        "<!-- section: back -->",
        "# Lampiran",
    ]
    return "\n\n".join(lines) + "\n"


def _clear_body(package: DocumentPackage) -> etree._Element:
    """Sisakan ``w:body`` dengan satu ``w:sectPr`` akhir."""
    body = package.xml(DOCUMENT_PART).find(W + "body")
    assert body is not None
    final = body.find(W + "sectPr")
    assert final is not None
    for child in list(body):
        if child is not final:
            body.remove(child)
    return body


def _break_paragraph(template: etree._Element) -> etree._Element:
    """Bangun paragraf berisi salinan ``w:sectPr`` sebagai batas section."""
    paragraph = etree.Element(W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    properties.append(copy.deepcopy(template))
    return paragraph


def _heading_paragraph(level: int, text: str) -> etree._Element:
    """Bangun paragraf heading dengan style ``HeadingN`` dan teks tetap."""
    paragraph = etree.Element(W + "p")
    properties = etree.SubElement(paragraph, W + "pPr")
    style = etree.SubElement(properties, W + "pStyle")
    style.set(W + "val", f"Heading{level}")
    run = etree.SubElement(paragraph, W + "r")
    content = etree.SubElement(run, W + "t")
    content.text = text
    return paragraph


def _numbering(paragraph: etree._Element) -> tuple[str, str] | None:
    """Ambil ``(numId, val)`` langsung dari ``w:pPr`` paragraf."""
    ppr = paragraph.find(W + "pPr")
    if ppr is None:
        return None
    num_pr = ppr.find(W + "numPr")
    if num_pr is None:
        return None
    num_id = num_pr.find(W + "numId")
    if num_id is None:
        return None
    return num_id.tag, num_id.get(W + "val") or ""


def test_twelve_section_plan_has_one_role_per_section() -> None:
    roles = pipeline.roles_from_markdown(_twelve_section_markdown())

    assert len(roles) == 12
    assert roles == (
        "cover",
        "front",
        "front",
        *("body",) * 8,
        "back",
    )


def test_document_without_markers_uses_body_for_every_section() -> None:
    markdown = "# Satu\n\n# Dua\n\n# Tiga\n"

    assert pipeline.roles_from_markdown(markdown) == ("body", "body", "body")


def test_marker_inside_code_fence_is_ignored() -> None:
    markdown = "```markdown\n<!-- section: front -->\n# Bukan heading\n```\n\n# Bab\n"

    assert pipeline.roles_from_markdown(markdown) == ("body",)


def test_generated_bibliography_inherits_trailing_role() -> None:
    markdown = "<!-- section: body -->\n# Bab\n\n<!-- section: back -->\n# Lampiran\n"

    roles = pipeline.roles_from_markdown(markdown, generated_sections=1)

    assert roles == ("body", "back", "back")


def test_pipeline_sends_role_metadata_and_applies_plan(
    tmp_path: Path,
) -> None:
    package = _FakePackage()
    runner = _FakeRunner()
    source = _source(
        tmp_path,
        "<!-- section: front -->\n# Lembar\n\n<!-- section: body -->\n# Pendahuluan\n",
    )

    result = pipeline.build_document(
        source,
        tmp_path / "Hasil.docx",
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    assert "--metadata=autooffice-roles=front,body" in result.command
    assert "--metadata=autooffice-numbering-body=BAB_ROMAN" in result.command
    assert package.heading_num_id == 1
    assert package.roles == ("front", "body")
    assert result.intermediate.name == "Hasil.pandoc.docx"


def test_pipeline_maps_arabic_dotted_to_metadata_and_num_id(
    tmp_path: Path,
) -> None:
    package = _FakePackage()
    runner = _FakeRunner()
    source = _source(
        tmp_path,
        "# Pendahuluan\n",
        heading_numbering="arabic_dotted",
    )

    pipeline.build_document(
        source,
        tmp_path / "Hasil.docx",
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    assert "--metadata=autooffice-numbering-body=ARABIC_DOTTED" in runner.command
    assert package.heading_num_id == 2


def test_section_count_mismatch_is_pipeline_roles(tmp_path: Path) -> None:
    package = _MismatchPackage()
    runner = _FakeRunner()
    source = _source(tmp_path, "# Satu\n\n# Dua\n")

    with pytest.raises(PipelineError, match="PIPELINE-ROLES") as error:
        pipeline.build_document(
            source,
            tmp_path / "Hasil.docx",
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert "3" in error.value.message
    assert "2" in error.value.message
    assert package.saved is None


def test_front_and_back_headings_are_unnumbered() -> None:
    package = DocumentPackage.load(REFERENCE)
    body = _clear_body(package)
    final = body.find(W + "sectPr")
    assert final is not None
    preface = _heading_paragraph(1, "Kata Pengantar")
    appendix = _heading_paragraph(1, "Lampiran")
    sub_appendix = _heading_paragraph(2, "Berkas Contoh")
    subsub_appendix = _heading_paragraph(3, "Rincian")
    body_heading = _heading_paragraph(1, "Pendahuluan")
    for element in (
        preface,
        _break_paragraph(final),
        appendix,
        sub_appendix,
        subsub_appendix,
        _break_paragraph(final),
        body_heading,
    ):
        body.insert(body.index(final), element)
    package.touch(DOCUMENT_PART)

    apply_sections(package, ("front", "back", "body"))

    assert [section.index for section in iter_sections(package)] == [0, 1, 2]
    for paragraph in (preface, appendix, sub_appendix, subsub_appendix):
        assert _numbering(paragraph) == (W + "numId", "0")
    assert _numbering(body_heading) is None
    assert "".join(appendix.itertext()) == "Lampiran"


def test_heading_numbering_role_pass_is_idempotent() -> None:
    package = DocumentPackage.load(REFERENCE)
    body = _clear_body(package)
    final = body.find(W + "sectPr")
    assert final is not None
    heading = _heading_paragraph(1, "Lampiran")
    body.insert(body.index(final), _break_paragraph(final))
    body.insert(body.index(final), heading)
    package.touch(DOCUMENT_PART)

    apply_sections(package, ("front", "back"))
    first = package.to_bytes()
    apply_sections(package, ("front", "back"))

    assert _numbering(heading) == (W + "numId", "0")
    assert package.to_bytes() == first
