"""Kontrak style wajib pada reference fixture format.

Fixture ``alien`` sengaja memakai geometri halaman, ukuran judul bab, dan
numbering berbeda dari ``undip-msi``. Keduanya tetap wajib mendefinisikan style
yang ditulis filter; reference yang kehilangan salah satu style harus ditolak
sebelum Pandoc dijalankan.
"""

import zipfile
from pathlib import Path

import pytest
from lxml import etree

from autooffice.docx.engine import pipeline
from autooffice.docx.errors import PipelineError
from autooffice.docx.reference_styles import REQUIRED_REFERENCE_STYLE_IDS

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ALIEN_REFERENCE = FIXTURES / "alien" / "reference.docx"
UNDIP_REFERENCE = FIXTURES / "undip-msi" / "reference.docx"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _tag(local_name: str) -> str:
    """Kembalikan nama tag WordprocessingML."""
    return f"{{{W}}}{local_name}"


def _styles(reference: Path) -> dict[str, etree._Element]:
    """Peta ``styleId`` ke elemen ``w:style`` dari satu reference."""
    with zipfile.ZipFile(reference) as archive:
        root = etree.fromstring(archive.read("word/styles.xml"))
    return {
        style.get(_tag("styleId")): style
        for style in root.findall(_tag("style"))
        if style.get(_tag("styleId")) is not None
    }


def _reference_with_style_type(
    source: Path,
    target: Path,
    style_id: str,
    style_type: str,
) -> None:
    """Salin reference sambil mengubah ``w:type`` satu style wajib."""
    with zipfile.ZipFile(source) as archive:
        parts = {
            info.filename: archive.read(info.filename)
            for info in archive.infolist()
            if not info.is_dir()
        }
    styles = etree.fromstring(parts["word/styles.xml"])
    for style in styles.findall(_tag("style")):
        if style.get(_tag("styleId")) == style_id:
            style.set(_tag("type"), style_type)
    parts["word/styles.xml"] = etree.tostring(
        styles,
        encoding="UTF-8",
        xml_declaration=True,
    )
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)


def _reference_without_style(source: Path, target: Path, style_id: str) -> None:
    """Salin reference sambil menghapus satu style wajib."""
    with zipfile.ZipFile(source) as archive:
        parts = {
            info.filename: archive.read(info.filename)
            for info in archive.infolist()
            if not info.is_dir()
        }
    styles = etree.fromstring(parts["word/styles.xml"])
    for style in list(styles.findall(_tag("style"))):
        if style.get(_tag("styleId")) == style_id:
            styles.remove(style)
    parts["word/styles.xml"] = etree.tostring(
        styles,
        encoding="UTF-8",
        xml_declaration=True,
    )
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)


class _UnusedPackage:
    """Package port yang tidak boleh dipakai bila preflight reference bekerja."""

    def open(self, path: str | Path) -> None:
        raise AssertionError(f"package dibuka: {path}")

    def save(self, path: str | Path, *, caption_labels: dict[str, str]) -> None:
        raise AssertionError(f"package disimpan: {path} ({caption_labels})")

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        raise AssertionError(f"section diterapkan: {roles}")

    def apply_heading_numbering(self, num_id: int) -> None:
        raise AssertionError(f"numbering diterapkan: {num_id}")

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        raise AssertionError("package diverifikasi")


def _unexpected_runner(command: tuple[str, ...], *, env: dict[str, str] | None = None) -> object:
    """Gagalkan tes bila Pandoc sempat dijalankan."""
    raise AssertionError(f"Pandoc dijalankan: {command} {env}")


@pytest.mark.parametrize(
    "reference",
    [ALIEN_REFERENCE, UNDIP_REFERENCE],
    ids=["alien", "undip-msi"],
)
def test_fixture_reference_defines_required_styles(reference: Path) -> None:
    styles = _styles(reference)

    assert set(REQUIRED_REFERENCE_STYLE_IDS) <= set(styles)


def test_alien_reference_stays_distinct_from_undip() -> None:
    alien = _styles(ALIEN_REFERENCE)
    heading = alien["Heading1"]
    assert heading.find(f"{_tag('rPr')}/{_tag('sz')}").get(_tag("val")) == "28"

    with zipfile.ZipFile(ALIEN_REFERENCE) as archive:
        document = etree.fromstring(archive.read("word/document.xml"))
    margin = next(document.iter(_tag("pgMar")))
    assert tuple(margin.get(_tag(side)) for side in ("top", "right", "bottom", "left")) == (
        "1134",
        "1134",
        "1134",
        "1134",
    )


@pytest.mark.parametrize("style_id", REQUIRED_REFERENCE_STYLE_IDS)
def test_reference_without_required_style_fails_package_verify(
    tmp_path: Path,
    style_id: str,
) -> None:
    reference = tmp_path / "reference.docx"
    _reference_without_style(ALIEN_REFERENCE, reference, style_id)
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n# Bab\n\nTeks.\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineError) as error:
        pipeline.build_document(
            source,
            tmp_path / "out.docx",
            _UnusedPackage(),
            pipeline.PipelineOptions(
                reference=reference,
                runner=_unexpected_runner,
                pandoc_version="3.13",
            ),
        )

    assert error.value.code == "PACKAGE-VERIFY"
    assert "style wajib" in error.value.message
    assert style_id in error.value.message
    assert "Gunakan reference bawaan" in error.value.message
    assert "tools/reference/build.py" in error.value.message


def test_reference_with_wrong_style_type_fails_package_verify(tmp_path: Path) -> None:
    reference = tmp_path / "reference.docx"
    _reference_with_style_type(ALIEN_REFERENCE, reference, "TableLayout", "paragraph")
    source = tmp_path / "document.md"
    source.write_text(
        "---\ntoc: false\ncaptions:\n  enabled: false\n---\n\n# Bab\n\nTeks.\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineError) as error:
        pipeline.build_document(
            source,
            tmp_path / "out.docx",
            _UnusedPackage(),
            pipeline.PipelineOptions(
                reference=reference,
                runner=_unexpected_runner,
                pandoc_version="3.13",
            ),
        )

    assert error.value.code == "PACKAGE-VERIFY"
    assert "tipe salah" in error.value.message
    assert "TableLayout" in error.value.message
    assert "jalankan" in error.value.message
