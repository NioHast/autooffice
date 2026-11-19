"""Tes sanitasi custom properties DOCX sebelum paket disimpan.

Nilai ``csl`` dan ``bibliography`` yang ditulis Pandoc dapat memuat path
absolut. Test di bawah memastikan nilai itu diganti basename sehingga byte DOCX
tidak bergantung pada lokasi checkout, sedangkan nama dan properti lain tetap.
"""

import json
import shutil
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest
from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.manifest import sha256_file
from autooffice.docx.package import (
    CUSTOM_PROPERTIES_CONTENT_TYPE,
    CUSTOM_PROPERTIES_PART,
    CUSTOM_PROPERTIES_RELATIONSHIP,
    DocumentPackage,
    apply_heading_numbering,
    apply_sections,
    verify_or_raise,
)

CP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
PROPERTY = f"{{{CP_NS}}}property"
LPWSTR = f"{{{VT_NS}}}lpwstr"
FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
PANDOC = shutil.which("pandoc")
FILTER = shutil.which("autooffice-pandoc-filter")


class _PackageAdapter:
    """Package port nyata untuk build integrasi tanpa CLI."""

    def __init__(self) -> None:
        self._package: DocumentPackage | None = None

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

    def verify(self) -> None:
        """Verifikasi package sebelum disimpan."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        verify_or_raise(self._package)

    def save(self, path: str | Path) -> None:
        """Simpan package lewat jalur save yang menyertakan sanitasi."""
        if self._package is None:
            raise RuntimeError("package belum dibuka")
        self._package.save(path)


def _package_with_custom(values: Mapping[str, str]) -> DocumentPackage:
    """Buat package reference dengan part custom properties terkontrol."""
    package = DocumentPackage.load(resolve_reference())
    root = etree.Element(f"{{{CP_NS}}}Properties", nsmap={None: CP_NS, "vt": VT_NS})
    for position, (name, value) in enumerate(values.items(), start=2):
        property_element = etree.SubElement(
            root,
            PROPERTY,
            fmtid=FMTID,
            pid=str(position),
            name=name,
        )
        etree.SubElement(property_element, LPWSTR).text = value
    package.set_xml(CUSTOM_PROPERTIES_PART, root)
    package.ensure_content_type(CUSTOM_PROPERTIES_PART, CUSTOM_PROPERTIES_CONTENT_TYPE)
    package.add_relationship("", CUSTOM_PROPERTIES_RELATIONSHIP, CUSTOM_PROPERTIES_PART)
    return package


def _custom_values(package: DocumentPackage) -> dict[str, str]:
    """Baca nama dan nilai string custom properties dari package."""
    root = package.xml(CUSTOM_PROPERTIES_PART)
    values: dict[str, str] = {}
    for property_element in root.findall(PROPERTY):
        name = property_element.get("name") or ""
        text = next((child.text or "" for child in property_element if child.tag == LPWSTR), "")
        values[name] = text
    return values


def test_save_sanitizes_absolute_custom_property_paths(tmp_path: Path) -> None:
    package = _package_with_custom(
        {
            "csl": r"C:\data\format\citation.csl",
            "bibliography": "D:/pustaka/references.bib",
            "custom-path": "/opt/data/lampiran.txt",
            "autooffice-roles": "cover,body",
            "relative": "assets/references.bib",
            "root-path": "/",
        }
    )
    destination = tmp_path / "Tugas.docx"

    package.save(destination)

    saved = DocumentPackage.load(destination)
    values = _custom_values(saved)
    assert values["csl"] == "citation.csl"
    assert values["bibliography"] == "references.bib"
    assert values["custom-path"] == "lampiran.txt"
    assert values["autooffice-roles"] == "cover,body"
    assert values["relative"] == "assets/references.bib"
    assert "root-path" not in values
    assert list(values) == ["csl", "bibliography", "custom-path", "autooffice-roles", "relative"]
    custom = saved.part_bytes(CUSTOM_PROPERTIES_PART).decode("utf-8")
    assert ":\\" not in custom
    assert "D:/" not in custom
    assert "/opt/" not in custom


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
    with zipfile.ZipFile(second.output) as archive:
        custom = archive.read(CUSTOM_PROPERTIES_PART).decode("utf-8")
    assert ":\\" not in custom
    for text in etree.fromstring(custom.encode("utf-8")).itertext():
        assert not PureWindowsPath(text).is_absolute()
        assert not PurePosixPath(text).is_absolute()
    manifest = json.loads(second.manifest.read_text(encoding="utf-8"))
    assert manifest["output"]["sha256"] == sha256_file(second.output)
