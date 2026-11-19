"""Tes verifikasi package menolak path absolut di metadata DOCX."""

import pytest
from lxml import etree

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.package import (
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


@pytest.mark.parametrize("value", [r"C:\x\y.csl", r"\\server\share\y.csl", "/home/user/y.csl"])
def test_verify_rejects_absolute_custom_property(value: str) -> None:
    package = _package_with_custom_value(value)

    violations = verify_package(package)

    assert len(violations) == 1
    assert violations[0].code == ABSOLUTE_PATH_CODE
    assert violations[0].part == CUSTOM_PROPERTIES_PART
    assert "csl" in violations[0].message
    assert value in violations[0].message


def test_verify_rejects_absolute_core_property() -> None:
    package = _package_with_core_value(r"C:\x\title.docx")

    violations = verify_package(package)

    assert len(violations) == 1
    assert violations[0].code == ABSOLUTE_PATH_CODE
    assert violations[0].part == CORE_PROPERTIES_PART
    assert "title" in violations[0].message


def test_verify_allows_relative_and_url_metadata() -> None:
    package = _package_with_custom_value("citation.csl")
    package.set_xml(
        CORE_PROPERTIES_PART,
        etree.fromstring(
            (
                f'<cp:coreProperties xmlns:cp="{CP_PACKAGE_NS}" xmlns:dc="{DC_NS}">'
                "<dc:title>https://example.com/dokumen</dc:title>"
                "</cp:coreProperties>"
            ).encode()
        ),
    )

    assert verify_package(package) == ()


def test_verify_or_raise_uses_absolute_path_code() -> None:
    package = _package_with_custom_value(r"C:\x\y.csl")

    with pytest.raises(PackageVerifyError, match=ABSOLUTE_PATH_CODE):
        verify_or_raise(package)
