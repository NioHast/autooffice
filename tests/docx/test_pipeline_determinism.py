"""Tes determinisme aset sitasi dan output DOCX lintas lokasi checkout."""

import json
import os
import shutil
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest
from lxml import etree
from PIL import Image

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.assets import (
    CitationAssets,
    resolve_citation_assets,
    stage_citation_assets,
)
from autooffice.docx.engine.manifest import sha256_file
from autooffice.docx.errors import PipelineError
from autooffice.docx.package import (
    DocumentPackage,
    apply_heading_numbering,
    apply_sections,
    verify_or_raise,
)
from autooffice.docx.plantuml.tools import find_java, find_plantuml

CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REPO_ROOT = Path(__file__).resolve().parents[2]
PANDOC = shutil.which("pandoc")
FILTER = shutil.which("autooffice-pandoc-filter")


def _plantuml_available() -> bool:
    """True bila PlantUML dan Java (untuk jar) tersedia."""
    executable = find_plantuml()
    if executable is None:
        return False
    if Path(executable).suffix.lower() == ".jar":
        return find_java() is not None
    return True


class _PackageAdapter:
    """Package port nyata untuk build integrasi tanpa CLI."""

    def __init__(self) -> None:
        self._package: DocumentPackage | None = None
        self._caption_labels: Mapping[str, str] | None = None

    def open(self, path: str | Path) -> None:
        """Buka DOCX mentah hasil Pandoc."""
        self._package = DocumentPackage.load(path)

    def apply_heading_numbering(self, num_id: int) -> None:
        """Pasang numbering heading pada package."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        apply_heading_numbering(self._package, num_id)

    def apply_sections(self, roles: Sequence[str]) -> None:
        """Terapkan peran section pada package."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        apply_sections(self._package, tuple(roles))

    def verify(self, *, caption_labels: Mapping[str, str] | None = None) -> None:
        """Verifikasi package sebelum disimpan."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        self._caption_labels = caption_labels
        verify_or_raise(self._package, caption_labels=caption_labels)

    def save(self, path: str | Path) -> None:
        """Simpan package final."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        self._package.save(path, caption_labels=self._caption_labels)


def _prepare_source(root: Path) -> Path:
    """Salin dokumen dan aset ke root sementara yang berbeda."""
    source_dir = root / "naskah"
    format_dir = root / "format"
    source_dir.mkdir(parents=True)
    format_dir.mkdir()
    reference = resolve_reference()
    shutil.copy2(reference, format_dir / "reference.docx")
    shutil.copy2(reference.parent / "citation.csl", source_dir / "citation.csl")
    (source_dir / "references.bib").write_text(
        "@book{contoh, author={Penulis}, title={Buku}, year={2020}}\n",
        encoding="utf-8",
    )
    source = source_dir / "document.md"
    source.write_text(
        "---\n"
        'title: "Uji determinisme"\n'
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: references.bib\n"
        "csl: citation.csl\n"
        "---\n\n"
        "# Bab\n\n"
        "Kutipan [@contoh] dan isi bab.\n",
        encoding="utf-8",
    )
    return source


def _bibliography_count(path: Path) -> int:
    """Hitung paragraf berstyle Bibliography pada DOCX."""
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    return sum(
        1 for style in root.iter(f"{{{W}}}pStyle") if style.get(f"{{{W}}}val") == "Bibliography"
    )


def _document_text(path: Path) -> str:
    """Gabungkan seluruh teks ``word/document.xml``."""
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    return "".join(root.itertext())


def _field_instructions(path: Path) -> list[str]:
    """Instruksi field pada ``word/document.xml``."""
    with zipfile.ZipFile(path) as archive:
        root = etree.fromstring(archive.read("word/document.xml"))
    return [element.text or "" for element in root.iter(f"{{{W}}}instrText")]


def _media_blobs(path: Path) -> list[bytes]:
    """Byte seluruh media di dalam DOCX."""
    with zipfile.ZipFile(path) as archive:
        return [archive.read(name) for name in archive.namelist() if name.startswith("word/media/")]


def _build(source: Path, output: Path) -> pipeline.PipelineResult:
    """Bangun DOCX dengan package port nyata."""
    return pipeline.build_document(
        source,
        output,
        _PackageAdapter(),
        pipeline.PipelineOptions(reference=resolve_reference(), pandoc_version="3.13"),
    )


def test_stage_citation_assets_uses_fixed_names(tmp_path: Path) -> None:
    csl = tmp_path / "sumber" / "gaya.csl"
    bibliography = tmp_path / "sumber" / "pustaka.bib"
    csl.parent.mkdir()
    csl.write_text("<style/>", encoding="utf-8")
    bibliography.write_text("@book{contoh, title={Buku}}\n", encoding="utf-8")
    workspace = tmp_path / "Tugas.build"

    staged = stage_citation_assets(
        CitationAssets(csl=csl, bibliography=bibliography),
        workspace,
    )

    assert staged.csl == workspace / "citation.csl"
    assert staged.bibliography == workspace / "references.bib"
    assert staged.csl.read_bytes() == csl.read_bytes()
    assert staged.bibliography.read_bytes() == bibliography.read_bytes()


def test_stage_citation_assets_leaves_urls(tmp_path: Path) -> None:
    csl_url = "https://example.com/styles/citation.csl"
    bibliography_url = "https://example.com/data/references.bib"

    staged = stage_citation_assets(
        CitationAssets(csl=csl_url, bibliography=bibliography_url),
        tmp_path / "Tugas.build",
    )

    assert staged.csl == csl_url
    assert staged.bibliography == bibliography_url
    assert list((tmp_path / "Tugas.build").iterdir()) == []


def test_stage_citation_assets_wraps_workspace_error(tmp_path: Path) -> None:
    csl = tmp_path / "citation.csl"
    bibliography = tmp_path / "references.bib"
    csl.write_text("<style/>", encoding="utf-8")
    bibliography.write_text("@book{contoh}\n", encoding="utf-8")
    blocked = tmp_path / "blocked"
    blocked.write_text("bukan direktori", encoding="utf-8")

    with pytest.raises(PipelineError) as error:
        stage_citation_assets(
            CitationAssets(csl=csl, bibliography=bibliography),
            blocked,
        )

    assert error.value.code == "PIPELINE-ASSET"
    assert "workspace" in str(error.value)


@pytest.mark.parametrize("option", ["csl", "bibliography"])
@pytest.mark.parametrize("value", [r"C:\x\y.csl", "/x/y.csl", "file:///C:/x/y.csl"])
def test_build_pandoc_command_rejects_absolute_citation_paths(
    tmp_path: Path,
    option: str,
    value: str,
) -> None:
    with pytest.raises(ValueError, match="path absolut"):
        pipeline.build_pandoc_command(
            tmp_path / "document.md",
            tmp_path / "out.docx",
            tmp_path / "reference.docx",
            **{option: value},
        )


def test_build_pandoc_command_uses_staged_citation_names(tmp_path: Path) -> None:
    workspace = tmp_path / "Tugas.build"
    command = pipeline.build_pandoc_command(
        workspace / "Tugas.materialized.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl="citation.csl",
        bibliography="references.bib",
        resource_paths=(workspace,),
    )

    assert "--csl=citation.csl" in command
    assert "--bibliography=references.bib" in command
    resource_argument = next(item for item in command if item.startswith("--resource-path="))
    entries = resource_argument.split("=", 1)[1].split(os.pathsep)
    assert entries[0] == str(workspace)


def test_build_pandoc_command_keeps_citation_urls(tmp_path: Path) -> None:
    csl_url = "https://example.com/styles/citation.csl"
    bibliography_url = "https://example.com/data/references.bib"
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        csl=csl_url,
        bibliography=bibliography_url,
    )

    assert f"--csl={csl_url}" in command
    assert f"--bibliography={bibliography_url}" in command


def test_resolve_citation_assets_keeps_urls(tmp_path: Path) -> None:
    csl_url = "https://example.com/styles/citation.csl"
    bibliography_url = "https://example.com/data/references.bib"

    assets = resolve_citation_assets(
        {"csl": csl_url, "bibliography": bibliography_url},
        tmp_path / "document.md",
        tmp_path / "reference.docx",
    )

    assert assets.csl == csl_url
    assert assets.bibliography == bibliography_url


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_build_is_identical_from_two_different_roots(tmp_path: Path) -> None:
    first_root = tmp_path / "root-pertama"
    second_root = tmp_path / "root-kedua-dengan-nama-lebih-panjang"
    results = []
    for root in (first_root, second_root):
        source = _prepare_source(root)
        results.append(
            pipeline.build_document(
                source,
                root / "out" / "Tugas.docx",
                _PackageAdapter(),
                pipeline.PipelineOptions(
                    reference=root / "format" / "reference.docx",
                    pandoc_version="3.13",
                ),
            )
        )

    first, second = results
    assert sha256_file(first.output) == sha256_file(second.output)
    with zipfile.ZipFile(first.intermediate) as intermediate_archive:
        intermediate_custom = intermediate_archive.read(CUSTOM_PROPERTIES_PART)
    with zipfile.ZipFile(second.output) as final_archive:
        final_custom = final_archive.read(CUSTOM_PROPERTIES_PART)
    assert final_custom == intermediate_custom
    custom = final_custom.decode("utf-8")
    assert "<vt:lpwstr></vt:lpwstr>" in custom
    assert "<vt:lpwstr/>" not in custom
    assert "<vt:lpwstr>citation.csl</vt:lpwstr>" in custom
    assert ":\\" not in custom
    assert _bibliography_count(first.output) > 0
    manifest = json.loads(second.manifest.read_text(encoding="utf-8"))
    assert manifest["output"]["sha256"] == sha256_file(second.output)


def _prepare_citeproc_source(root: Path, assets_dir: Path) -> Path:
    """Buat dokumen dengan dua entri bibliografi dan aset di luar dokumen."""
    assets_dir.mkdir(parents=True)
    shutil.copy2(resolve_reference().parent / "citation.csl", assets_dir / "citation.csl")
    (assets_dir / "references.bib").write_text(
        "@book{satu, author={Penulis, Satu and Penulis, Dua and Penulis, Tiga}, "
        "title={Buku Satu}, year={2020}}\n"
        "@book{dua, author={Penulis, Empat}, title={Buku Dua}, year={2021}}\n",
        encoding="utf-8",
    )
    source = root / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        f'bibliography: "{(assets_dir / "references.bib").as_posix()}"\n'
        f'csl: "{(assets_dir / "citation.csl").as_posix()}"\n'
        "---\n\n"
        "# Bab\n\n"
        "Kutipan pertama [@satu] dan kedua [@dua].\n",
        encoding="utf-8",
    )
    return source


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_staged_csl_drives_citeproc_without_plantuml(tmp_path: Path) -> None:
    assets_dir = tmp_path.parent / f"{tmp_path.name}-aset-luar"
    source = _prepare_citeproc_source(tmp_path, assets_dir)
    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _PackageAdapter(),
        pipeline.PipelineOptions(
            reference=resolve_reference(),
            pandoc_version="3.13",
            keep=True,
        ),
    )

    with zipfile.ZipFile(result.intermediate) as intermediate_archive:
        intermediate_custom = intermediate_archive.read(CUSTOM_PROPERTIES_PART)
    with zipfile.ZipFile(result.output) as final_archive:
        final_custom = final_archive.read(CUSTOM_PROPERTIES_PART)
    custom = final_custom.decode("utf-8")

    assert final_custom == intermediate_custom
    assert "<vt:lpwstr>citation.csl</vt:lpwstr>" in custom
    for value in etree.fromstring(final_custom).itertext():
        if value.strip():
            assert not PureWindowsPath(value).is_absolute()
            assert not PurePosixPath(value).is_absolute()
            assert ":\\" not in value
    assert _bibliography_count(result.output) == 2
    assert "dkk." in _document_text(result.output)


def _prepare_format_only_bibliography(root: Path) -> tuple[Path, Path]:
    """Buat dokumen yang hanya menemukan bibliografi di direktori format."""
    format_dir = root / "format"
    source_dir = root / "naskah"
    format_dir.mkdir(parents=True)
    source_dir.mkdir()
    reference = resolve_reference()
    shutil.copy2(reference, format_dir / "reference.docx")
    shutil.copy2(reference.parent / "citation.csl", format_dir / "citation.csl")
    (format_dir / "references.bib").write_text(
        "@book{format, author={Penulis, Format}, title={Buku Dari Format}, year={2020}}\n",
        encoding="utf-8",
    )
    source = source_dir / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "---\n\n"
        "# Bab\n\n"
        "Kutipan [@format] dan isi bab.\n",
        encoding="utf-8",
    )
    return source, format_dir / "reference.docx"


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_format_only_bibliography_renders_citations(tmp_path: Path) -> None:
    source, reference = _prepare_format_only_bibliography(tmp_path)

    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _PackageAdapter(),
        pipeline.PipelineOptions(reference=reference, pandoc_version="3.13"),
    )

    assert "--citeproc" in result.command
    assert "--bibliography=references.bib" in result.command
    assert _bibliography_count(result.output) == 1
    text = _document_text(result.output)
    assert "Buku Dari Format" in text
    assert "[@format]" not in text


def _prepare_sibling_bibliography(root: Path) -> Path:
    """Buat dokumen dengan bibliografi di samping ``document.md``."""
    source_dir = root / "naskah"
    source_dir.mkdir(parents=True)
    shutil.copy2(resolve_reference().parent / "citation.csl", source_dir / "citation.csl")
    (source_dir / "references.bib").write_text(
        "@book{saudara, author={Penulis, Sibling}, title={Buku Sibling}, year={2021}}\n",
        encoding="utf-8",
    )
    source = source_dir / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "---\n\n"
        "# Bab\n\n"
        "Kutipan [@saudara] dan isi bab.\n",
        encoding="utf-8",
    )
    return source


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_sibling_bibliography_renders_citations_without_front_matter_key(
    tmp_path: Path,
) -> None:
    source = _prepare_sibling_bibliography(tmp_path)

    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _PackageAdapter(),
        pipeline.PipelineOptions(reference=resolve_reference(), pandoc_version="3.13"),
    )

    assert "--citeproc" in result.command
    assert _bibliography_count(result.output) == 1
    text = _document_text(result.output)
    assert "Buku Sibling" in text
    assert "[@saudara]" not in text


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_staging_uses_referenced_csl_not_name_decoy(tmp_path: Path) -> None:
    assets_dir = tmp_path.parent / f"{tmp_path.name}-aset-luar"
    source = _prepare_citeproc_source(tmp_path, assets_dir)
    csl = (resolve_reference().parent / "citation.csl").read_text(encoding="utf-8")
    (tmp_path / "citation.csl").write_text(
        csl.replace('<term name="et-al">dkk.</term>', '<term name="et-al">DECOY-ETAL.</term>'),
        encoding="utf-8",
    )

    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _PackageAdapter(),
        pipeline.PipelineOptions(
            reference=resolve_reference(),
            pandoc_version="3.13",
        ),
    )

    text = _document_text(result.output)
    assert "dkk." in text
    assert "DECOY-ETAL." not in text
    assert _bibliography_count(result.output) == 2


def _prepare_collision_source(root: Path) -> Path:
    """Buat dokumen dengan bibliography asli dan decoy bernama sama."""
    gaya = root / "gaya"
    pustaka = root / "pustaka"
    gaya.mkdir(parents=True)
    pustaka.mkdir()
    shutil.copy2(resolve_reference().parent / "citation.csl", gaya / "citation.csl")
    (pustaka / "references.bib").write_text(
        "@book{contoh, author={Penulis, Satu and Penulis, Dua and Penulis, Tiga}, "
        "title={Judul Dari Pustaka}, year={2020}}\n",
        encoding="utf-8",
    )
    (gaya / "references.bib").write_text(
        "@book{contoh, author={Penulis, Satu and Penulis, Dua and Penulis, Tiga}, "
        "title={Judul Dari Gaya}, year={2020}}\n",
        encoding="utf-8",
    )
    source = root / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: pustaka/references.bib\n"
        "csl: gaya/citation.csl\n"
        "---\n\n"
        "# Bab\n\n"
        "Kutipan [@contoh].\n",
        encoding="utf-8",
    )
    return source


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_bibliography_uses_staged_asset_not_decoy(tmp_path: Path) -> None:
    root = tmp_path / "collision"
    root.mkdir()
    source = _prepare_collision_source(root)

    result = _build(source, root / "out" / "Tugas.docx")

    text = _document_text(result.output)
    assert "Judul Dari Pustaka" in text
    assert "Judul Dari Gaya" not in text
    assert "dkk." in text
    assert _bibliography_count(result.output) == 1


def _prepare_image_source(root: Path) -> tuple[Path, Path, Path]:
    """Buat dokumen dengan gambar asli dan decoy bernama sama."""
    gaya = root / "gaya"
    source_image_dir = root / "gambar"
    decoy_image_dir = gaya / "gambar"
    gaya.mkdir(parents=True)
    source_image_dir.mkdir()
    decoy_image_dir.mkdir()
    shutil.copy2(resolve_reference().parent / "citation.csl", gaya / "citation.csl")
    (root / "references.bib").write_text(
        "@book{contoh, author={Penulis}, title={Buku}, year={2020}}\n",
        encoding="utf-8",
    )
    source_image = source_image_dir / "logo.png"
    decoy_image = decoy_image_dir / "logo.png"
    Image.new("RGB", (2, 2), (255, 0, 0)).save(source_image)
    Image.new("RGB", (2, 2), (0, 0, 255)).save(decoy_image)
    source = root / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "bibliography: references.bib\n"
        "csl: gaya/citation.csl\n"
        "---\n\n"
        "# Bab\n\n"
        "![Logo](gambar/logo.png){width=1cm}\n",
        encoding="utf-8",
    )
    return source, source_image, decoy_image


@pytest.mark.integration
@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_citation_assets_do_not_shadow_document_images(tmp_path: Path) -> None:
    root = tmp_path / "shadow"
    root.mkdir()
    source, source_image, decoy_image = _prepare_image_source(root)

    result = _build(source, root / "out" / "Tugas.docx")

    media = _media_blobs(result.output)
    assert source_image.read_bytes() in media
    assert decoy_image.read_bytes() not in media


@pytest.mark.integration
@pytest.mark.skipif(
    PANDOC is None or FILTER is None or not _plantuml_available(),
    reason="Pandoc/filter/PlantUML tidak terpasang",
)
def test_examples_have_expected_bibliography_entries(tmp_path: Path) -> None:
    expected = {
        "thesis-single": 5,
        "proposal-single": 5,
        "assignment-single": 2,
    }
    for name, count in expected.items():
        source = REPO_ROOT / "examples" / name / "document.md"
        result = pipeline.build_document(
            source,
            tmp_path / name / "Tugas.docx",
            _PackageAdapter(),
            pipeline.PipelineOptions(
                reference=resolve_reference(),
                pandoc_version="3.13",
                plantuml_cache_dir=tmp_path / "plantuml-cache",
            ),
        )
        assert _bibliography_count(result.output) == count


def _math_source(tmp_path: Path, body: str) -> Path:
    """Tulis dokumen dengan label tabel/gambar tetapi tanpa label persamaan."""
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Uji Matematika"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  table: {label: Tabel}\n"
        "  figure: {label: Gambar}\n"
        "---\n\n"
        "# Bab\n\n"
        f"{body}\n",
        encoding="utf-8",
    )
    return source


@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_inline_math_does_not_require_equation_label(tmp_path: Path) -> None:
    source = _math_source(tmp_path, "Nilai $x$ di prosa.")

    result = _build(source, tmp_path / "out" / "Tugas.docx")

    assert result.output.is_file()


@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_display_math_without_equation_label_is_rejected(tmp_path: Path) -> None:
    source = _math_source(tmp_path, "$$x^2$$")

    with pytest.raises(PipelineError, match="CAPTION-CONFIG"):
        _build(source, tmp_path / "out" / "Tugas.docx")


@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
@pytest.mark.parametrize(
    "body",
    ["> $$x$$", ": Rumus\n\n| Rumus |\n| --- |\n| $$x$$ |"],
)
def test_display_math_outside_top_level_is_not_numbered(
    tmp_path: Path,
    body: str,
) -> None:
    source = _math_source(tmp_path, body)

    result = _build(source, tmp_path / "out" / "Tugas.docx")

    assert "SEQ Persamaan" not in _field_instructions(result.output)


@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
@pytest.mark.parametrize("caption", [": Tabel 1.1 Manual", ": Gambar:2.1 Data"])
def test_disabled_captions_reject_manual_prefix(
    tmp_path: Path,
    caption: str,
) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Uji Caption Manual"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "  table: {label: Tabel}\n"
        "  figure: {label: Gambar}\n"
        "---\n\n"
        "# Bab\n\n"
        f"{caption}\n\n"
        "| Kolom | Nilai |\n"
        "| --- | --- |\n"
        "| A | 1 |\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineError, match="PACKAGE-VERIFY"):
        _build(source, tmp_path / "out" / "Tugas.docx")


@pytest.mark.skipif(PANDOC is None or FILTER is None, reason="Pandoc/filter tidak terpasang")
def test_disabled_captions_allow_ordinary_numbered_title(tmp_path: Path) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Uji Judul Biasa"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "  table: {label: Tabel}\n"
        "  figure: {label: Gambar}\n"
        "---\n\n"
        "# Bab\n\n"
        ": Siklus 2.1 Tahapan\n\n"
        "| Kolom | Nilai |\n"
        "| --- | --- |\n"
        "| A | 1 |\n",
        encoding="utf-8",
    )

    result = _build(source, tmp_path / "out" / "Tugas.docx")

    assert result.output.is_file()


BASE_EXAMPLE_HASHES = {
    "thesis-single": "1c77c90cf984b14bc730f3c488efad4020eda38f08a9e78ab5aff26749abb4b1",
    "proposal-single": "9393d302dfbfe65b29b8703abad3a5b9cb6fdc354f176b15e78dbbeda6699bd9",
    "assignment-single": "0ba36b7033666341a59cb06b1f461853da6ff810ec46fe8cf7d9f871f775fc1c",
}


@pytest.mark.integration
@pytest.mark.skipif(
    PANDOC is None or FILTER is None or not _plantuml_available(),
    reason="Pandoc/filter/PlantUML tidak terpasang",
)
def test_examples_build_twice_with_baseline_hashes(tmp_path: Path) -> None:
    """Tiga contoh dibangun dua kali identik dan cocok dengan baseline byte."""
    for name, expected in BASE_EXAMPLE_HASHES.items():
        source = REPO_ROOT / "examples" / name / "document.md"
        blobs: list[bytes] = []
        for run in (1, 2):
            output = tmp_path / name / f"run-{run}" / "Tugas.docx"
            result = pipeline.build_document(
                source,
                output,
                _PackageAdapter(),
                pipeline.PipelineOptions(
                    reference=resolve_reference(),
                    pandoc_version="3.13",
                    plantuml_cache_dir=tmp_path / "plantuml-cache",
                ),
            )
            blobs.append(result.output.read_bytes())
            assert sha256_file(result.output) == expected
        assert blobs[0] == blobs[1]
