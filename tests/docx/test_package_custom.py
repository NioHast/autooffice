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
    sanitize_custom_properties,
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


def _package_with_custom_root(root: etree._Element) -> DocumentPackage:
    """Buat package reference dengan part custom properties dari root XML."""
    package = DocumentPackage.load(resolve_reference())
    package.set_xml(CUSTOM_PROPERTIES_PART, root)
    package.ensure_content_type(CUSTOM_PROPERTIES_PART, CUSTOM_PROPERTIES_CONTENT_TYPE)
    package.add_relationship("", CUSTOM_PROPERTIES_RELATIONSHIP, CUSTOM_PROPERTIES_PART)
    return package


def _package_with_custom(values: Mapping[str, str]) -> DocumentPackage:
    """Buat package reference dengan part custom properties terkontrol."""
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
    return _package_with_custom_root(root)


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
    values = {
        "csl": r"C:\data\format\citation.csl",
        "bibliography": "D:/pustaka/references.bib",
        "root-relative": r"\data\lampiran.txt",
        "custom-path": "/opt/data/lampiran.txt",
        "autooffice-roles": "cover,body",
        "relative": "assets/references.bib",
        "url": "https://example.com/citation.csl",
        "file-uri": "file:///C:/data/citation.csl",
        "unc": "//host/share/references.bib",
        "drive-relative": "C:foo",
        "label": "Undip MSI",
        "root-path": "/",
    }
    package = _package_with_custom(values)
    destination = tmp_path / "Tugas.docx"

    package.save(destination)

    saved = DocumentPackage.load(destination)
    saved_values = _custom_values(saved)
    assert saved_values["csl"] == "citation.csl"
    assert saved_values["bibliography"] == "references.bib"
    assert saved_values["root-relative"] == "lampiran.txt"
    assert saved_values["custom-path"] == "lampiran.txt"
    assert saved_values["autooffice-roles"] == "cover,body"
    assert saved_values["relative"] == "assets/references.bib"
    assert saved_values["url"] == values["url"]
    assert saved_values["file-uri"] == values["file-uri"]
    assert saved_values["unc"] == values["unc"]
    assert saved_values["drive-relative"] == values["drive-relative"]
    assert saved_values["label"] == values["label"]
    assert "root-path" not in saved_values
    expected_names = [name for name in values if name != "root-path"]
    assert list(saved_values) == expected_names
    root = saved.xml(CUSTOM_PROPERTIES_PART)
    properties = root.findall(PROPERTY)
    assert [item.get("name") for item in properties] == expected_names
    assert [item.get("pid") for item in properties] == [
        str(position) for position in range(2, len(expected_names) + 2)
    ]
    assert {item.get("fmtid") for item in properties} == {FMTID}
    custom = saved.part_bytes(CUSTOM_PROPERTIES_PART).decode("utf-8")
    assert ":\\" not in custom
    assert "D:/" not in custom
    assert "/opt/" not in custom


@pytest.mark.parametrize("value", ["C:\\", "C:/"])
def test_drive_root_properties_are_removed(tmp_path: Path, value: str) -> None:
    package = _package_with_custom({"csl": value, "keep": "Undip MSI"})
    destination = tmp_path / "Tugas.docx"

    package.save(destination)

    values = _custom_values(DocumentPackage.load(destination))
    assert "csl" not in values
    assert values["keep"] == "Undip MSI"


def test_sanitize_skips_none_text_without_touching_part(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = etree.fromstring(
        (
            f'<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}">'
            f'<property fmtid="{FMTID}" pid="2" name="empty"><vt:lpwstr/></property>'
            "</Properties>"
        ).encode()
    )
    package = _package_with_custom_root(root)
    child = package.xml(CUSTOM_PROPERTIES_PART).find(f".//{LPWSTR}")
    assert child is not None
    assert child.text is None
    touches: list[str] = []
    before = package.part_bytes(CUSTOM_PROPERTIES_PART)
    monkeypatch.setattr(package, "touch", lambda name: touches.append(name))

    assert sanitize_custom_properties(package) is False
    assert touches == []
    assert package.part_bytes(CUSTOM_PROPERTIES_PART) == before


def test_sanitize_is_idempotent(tmp_path: Path) -> None:
    package = _package_with_custom({"csl": r"C:\data\citation.csl"})
    destination = tmp_path / "Tugas.docx"
    package.save(destination)

    saved = DocumentPackage.load(destination)
    before = saved.part_bytes(CUSTOM_PROPERTIES_PART)
    assert sanitize_custom_properties(saved) is False
    assert saved.part_bytes(CUSTOM_PROPERTIES_PART) == before


def test_custom_part_is_identical_for_different_absolute_roots(tmp_path: Path) -> None:
    first = _package_with_custom({"csl": r"C:\root-pertama\citation.csl"})
    second = _package_with_custom({"csl": r"D:\root-kedua\citation.csl"})
    first_path = tmp_path / "first.docx"
    second_path = tmp_path / "second.docx"

    first.save(first_path)
    second.save(second_path)

    assert first_path.read_bytes() == second_path.read_bytes()


def test_sanitize_leaves_vector_values_untouched() -> None:
    package = DocumentPackage.load(resolve_reference())
    root = etree.Element(f"{{{CP_NS}}}Properties", nsmap={None: CP_NS, "vt": VT_NS})
    property_element = etree.SubElement(
        root,
        PROPERTY,
        fmtid=FMTID,
        pid="2",
        name="vector-path",
    )
    vector = etree.SubElement(
        property_element,
        f"{{{VT_NS}}}vector",
        size="1",
        baseType="lpwstr",
    )
    etree.SubElement(vector, LPWSTR).text = r"C:\data\citation.csl"
    package.set_xml(CUSTOM_PROPERTIES_PART, root)
    package.ensure_content_type(CUSTOM_PROPERTIES_PART, CUSTOM_PROPERTIES_CONTENT_TYPE)
    package.add_relationship("", CUSTOM_PROPERTIES_RELATIONSHIP, CUSTOM_PROPERTIES_PART)
    before = package.part_bytes(CUSTOM_PROPERTIES_PART)

    assert sanitize_custom_properties(package) is False
    assert package.part_bytes(CUSTOM_PROPERTIES_PART) == before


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
