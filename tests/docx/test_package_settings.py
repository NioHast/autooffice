"""Tes package pass ``w:updateFields`` pada ``word/settings.xml``."""

import io
import zipfile
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.package import (
    SETTINGS_PART,
    DocumentPackage,
    apply_update_fields,
    update_fields_enabled,
)
from autooffice.docx.package.docx import CT_NS, R_NS, W_NS, W
from autooffice.docx.package.errors import SettingsError

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "src/autooffice/docx/data/formats/undip-msi/reference.docx"
DOCUMENT_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
SETTINGS_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"
)


def _package(settings: str | None) -> DocumentPackage:
    """Bangun DOCX minimal dengan settings opsional."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Types xmlns="{CT_NS}">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/word/document.xml" ContentType="{DOCUMENT_CONTENT_TYPE}"/>'
        + (
            f'<Override PartName="/{SETTINGS_PART}" ContentType="{SETTINGS_CONTENT_TYPE}"/>'
            if settings is not None
            else ""
        )
        + "</Types>"
    ).encode()
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}"><w:body/></w:document>'
    ).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", document)
        if settings is not None:
            archive.writestr(SETTINGS_PART, settings.encode())
    return DocumentPackage.from_bytes(buffer.getvalue(), source="<settings-test>")


def _settings(children: str = "") -> str:
    """Bangun part settings dengan isi tambahan."""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:settings xmlns:w="{W_NS}">{children}</w:settings>'
    )


def test_update_fields_is_inserted_before_footnote_pr() -> None:
    package = _package(_settings("<w:footnotePr/>"))

    apply_update_fields(package)

    root = package.xml(SETTINGS_PART)
    names = [etree.QName(child).localname for child in root]
    assert names == ["updateFields", "footnotePr"]
    element = root.find(W + "updateFields")
    assert element is not None
    assert element.get(W + "val") == "true"
    assert update_fields_enabled(package) is True


def test_update_fields_overwrites_false_and_is_idempotent() -> None:
    package = _package(_settings('<w:updateFields w:val="false"/><w:footnotePr/>'))

    apply_update_fields(package)
    first = package.part_bytes(SETTINGS_PART)
    apply_update_fields(package)

    assert package.part_bytes(SETTINGS_PART) == first
    assert update_fields_enabled(package) is True


def test_update_fields_removes_duplicate_elements() -> None:
    package = _package(_settings('<w:updateFields w:val="false"/><w:updateFields w:val="true"/>'))

    apply_update_fields(package)

    root = package.xml(SETTINGS_PART)
    elements = root.findall(W + "updateFields")
    assert len(elements) == 1
    assert elements[0].get(W + "val") == "true"


def test_reference_settings_are_preserved_and_enabled() -> None:
    package = DocumentPackage.load(REFERENCE)

    apply_update_fields(package)

    assert update_fields_enabled(package) is True
    assert package.part_bytes(SETTINGS_PART) != DocumentPackage.load(REFERENCE).part_bytes(
        SETTINGS_PART
    )


def test_missing_settings_part_is_rejected() -> None:
    package = _package(None)

    with pytest.raises(SettingsError, match="PACKAGE-SETTINGS") as error:
        apply_update_fields(package)

    assert error.value.code == "PACKAGE-SETTINGS"


def test_wrong_settings_root_is_rejected() -> None:
    package = _package(f'<root xmlns:w="{W_NS}"/>')

    with pytest.raises(SettingsError, match="PACKAGE-SETTINGS"):
        apply_update_fields(package)
