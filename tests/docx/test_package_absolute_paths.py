"""Tes verifikasi package menolak path absolut di metadata DOCX."""

import io
import zipfile
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.package import (
    DOCUMENT_PART,
    DocumentPackage,
    PackageVerifyError,
    verify_or_raise,
    verify_package,
)

CUSTOM_PROPERTIES_PART = "docProps/custom.xml"
CORE_PROPERTIES_PART = "docProps/core.xml"
CP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
DC_NS = "http://purl.org/dc/elements/1.1/"
CP_PACKAGE_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
ABSOLUTE_PATH_CODE = "PACKAGE-ABSOLUTE-PATH"


def _package_with_custom_value(value: str) -> DocumentPackage:
    """Buat package reference dengan satu properti custom bernilai path."""
    package = DocumentPackage.load(resolve_reference())
    root = etree.fromstring(
        (
            f'<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}">'
            f'<property fmtid="{FMTID}" pid="2" name="csl">'
            f"<vt:lpwstr>{value}</vt:lpwstr></property></Properties>"
        ).encode()
    )
    package.set_xml(CUSTOM_PROPERTIES_PART, root)
    return package


def _package_with_core_value(value: str) -> DocumentPackage:
    """Buat package reference dengan judul core bernilai path."""
    package = DocumentPackage.load(resolve_reference())
    root = etree.fromstring(
        (
            f'<cp:coreProperties xmlns:cp="{CP_PACKAGE_NS}" xmlns:dc="{DC_NS}">'
            f"<dc:title>{value}</dc:title></cp:coreProperties>"
        ).encode()
    )
    package.set_xml(CORE_PROPERTIES_PART, root)
    return package


def _reference_with_raw_custom(payload: bytes) -> DocumentPackage:
    """Ganti part custom reference dengan byte mentah tanpa menandai dirty."""
    source = resolve_reference().read_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as archive, zipfile.ZipFile(buffer, "w") as target:
        for info in archive.infolist():
            data = (
                payload if info.filename == CUSTOM_PROPERTIES_PART else archive.read(info.filename)
            )
            target.writestr(info, data)
    return DocumentPackage.from_bytes(buffer.getvalue(), source="<custom-raw>")


def _relative_custom_payload() -> bytes:
    """Custom XML Pandoc dengan nilai relatif dan elemen kosong asli."""
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}">'
        f'<property fmtid="{FMTID}" pid="2" name="bibliography">'
        "<vt:lpwstr></vt:lpwstr></property>"
        f'<property fmtid="{FMTID}" pid="3" name="csl">'
        "<vt:lpwstr>citation.csl</vt:lpwstr></property>"
        "</Properties>"
    ).encode()


def _absolute_custom_payload(value: str) -> bytes:
    """Custom XML dengan satu nilai path absolut."""
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}">'
        f'<property fmtid="{FMTID}" pid="2" name="csl">'
        f"<vt:lpwstr>{value}</vt:lpwstr></property>"
        "</Properties>"
    ).encode()


def _insert_paragraph(package: DocumentPackage) -> None:
    """Mutasi part lain agar save menulis ulang dokumen."""
    document = package.xml(DOCUMENT_PART)
    body = document.find(f"{{{W_NS}}}body")
    assert body is not None
    body.insert(0, etree.Element(f"{{{W_NS}}}p"))
    package.touch(DOCUMENT_PART)


@pytest.mark.parametrize(
    "value",
    [
        r"C:\x\y.csl",
        r"\\server\share\y.csl",
        r"\Users\name\y.csl",
        r"\alpha",
        "/home/user/y.csl",
        "//host/share/references.bib",
        "file:///C:/x/y.csl",
        "file:///home/user/y.csl",
    ],
)
def test_verify_rejects_absolute_custom_property(value: str) -> None:
    package = _package_with_custom_value(value)

    violations = verify_package(package, caption_labels={})

    assert len(violations) == 1
    assert violations[0].code == ABSOLUTE_PATH_CODE
    assert violations[0].part == CUSTOM_PROPERTIES_PART
    assert "csl" in violations[0].message
    assert value in violations[0].message


def test_verify_rejects_absolute_value_inside_nested_vector() -> None:
    package = DocumentPackage.load(resolve_reference())
    root = etree.fromstring(
        (
            f'<Properties xmlns="{CP_NS}" xmlns:vt="{VT_NS}">'
            f'<property fmtid="{FMTID}" pid="2" name="vector-path">'
            f'<vt:vector size="1" baseType="variant">'
            "<vt:variant>"
            r"<vt:lpwstr>C:\x\y.csl</vt:lpwstr>"
            "</vt:variant></vt:vector></property></Properties>"
        ).encode()
    )
    package.set_xml(CUSTOM_PROPERTIES_PART, root)

    violations = verify_package(package, caption_labels={})

    assert len(violations) == 1
    assert violations[0].code == ABSOLUTE_PATH_CODE
    assert "vector-path" in violations[0].message


def test_save_preserves_relative_custom_part_byte_identically(tmp_path: Path) -> None:
    payload = _relative_custom_payload()
    package = _reference_with_raw_custom(payload)
    _insert_paragraph(package)
    destination = tmp_path / "Tugas.docx"

    package.save(destination, caption_labels={})

    saved = DocumentPackage.load(destination)
    assert saved.part_bytes(CUSTOM_PROPERTIES_PART) == payload
    assert b"<vt:lpwstr></vt:lpwstr>" in payload
    assert b"<vt:lpwstr/>" not in payload


def test_save_with_absolute_custom_path_fails_verification(tmp_path: Path) -> None:
    package = _reference_with_raw_custom(_absolute_custom_payload(r"C:\x\y.csl"))
    destination = tmp_path / "Tugas.docx"

    with pytest.raises(PackageVerifyError) as error:
        package.save(destination, caption_labels={})

    assert error.value.code == ABSOLUTE_PATH_CODE
    assert not destination.exists()


def test_verify_rejects_absolute_core_property() -> None:
    package = _package_with_core_value(r"C:\x\title.docx")

    violations = verify_package(package, caption_labels={})

    assert len(violations) == 1
    assert violations[0].code == ABSOLUTE_PATH_CODE
    assert violations[0].part == CORE_PROPERTIES_PART
    assert "title" in violations[0].message


@pytest.mark.parametrize(
    "value",
    [
        "citation.csl",
        "assets/references.bib",
        "https://example.com/dokumen",
        "Undip MSI",
        "dan/atau",
        "2020/2021",
    ],
)
def test_verify_allows_non_absolute_metadata(value: str) -> None:
    package = _package_with_custom_value(value)

    assert verify_package(package, caption_labels={}) == ()


def test_verify_allows_url_in_core_metadata() -> None:
    package = _package_with_core_value("https://example.com/dokumen")

    assert verify_package(package, caption_labels={}) == ()


def test_verify_or_raise_uses_absolute_path_code() -> None:
    package = _package_with_custom_value(r"C:\x\y.csl")

    with pytest.raises(PackageVerifyError) as error:
        verify_or_raise(package, caption_labels={})

    assert error.value.code == ABSOLUTE_PATH_CODE
