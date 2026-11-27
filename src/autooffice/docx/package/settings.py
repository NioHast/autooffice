"""Package pass pengaturan WordprocessingML.

Pass ini menambahkan ``w:updateFields w:val="true"`` ke ``word/settings.xml``
agar Word memperbarui field ``TOC``, ``SEQ``, dan ``PAGE`` saat dokumen dibuka.
Unsur disisipkan pada urutan schema CT_Settings, bukan ditempel di akhir
dokumen, dan part hanya diserialisasi ulang melalui :meth:`DocumentPackage.touch`.
Tidak ada COM atau aplikasi Word pada jalur build.
"""

from lxml import etree

from .docx import SETTINGS_PART, DocumentPackage, W
from .errors import SettingsError

__all__ = ["UPDATE_FIELDS_TAG", "apply_update_fields", "update_fields_enabled"]

UPDATE_FIELDS_TAG = "updateFields"
_TRUE_VALUES = frozenset({"true", "1", "on"})

# Unsur CT_Settings yang mengikuti w:updateFields; penyisipan menjaga urutan
# schema sehingga Word membaca pengaturan tanpa perbaikan otomatis.
_AFTER_UPDATE_FIELDS = frozenset(
    {
        "hdrShapeDefaults",
        "footnotePr",
        "endnotePr",
        "compat",
        "docVars",
        "rsids",
        "mathPr",
        "uiCompat97To2003",
        "attachedSchema",
        "themeFontLang",
        "clrSchemeMapping",
        "doNotIncludeSubdocsInStats",
        "doNotAutoCompressPictures",
        "forceUpgrade",
        "captions",
        "readModeInkLockDown",
        "smartTagType",
        "schemaLibrary",
        "shapeDefaults",
        "doNotEmbedSmartTags",
        "decimalSymbol",
        "listSeparator",
    }
)


def _settings_root(package: DocumentPackage) -> etree._Element:
    """Kembalikan akar ``w:settings`` atau tolak part yang tidak sesuai."""
    if not package.has_part(SETTINGS_PART):
        raise SettingsError(f"part {SETTINGS_PART} tidak ada")
    root = package.xml(SETTINGS_PART)
    if root.tag != W + "settings":
        raise SettingsError(f"part {SETTINGS_PART} bukan w:settings")
    return root


def _insert_position(root: etree._Element) -> int:
    """Indeks schema tempat ``w:updateFields`` harus berada."""
    for index, child in enumerate(root):
        if not isinstance(child.tag, str):
            continue
        local = etree.QName(child).localname
        if local in _AFTER_UPDATE_FIELDS:
            return index
    return len(root)


def apply_update_fields(package: DocumentPackage) -> None:
    """Pasang ``w:updateFields w:val="true"`` secara idempoten."""
    root = _settings_root(package)
    existing = root.findall(W + UPDATE_FIELDS_TAG)
    element = existing[0] if existing else etree.Element(W + UPDATE_FIELDS_TAG)
    for duplicate in existing[1:]:
        root.remove(duplicate)
    element.set(W + "val", "true")
    if not existing:
        root.insert(_insert_position(root), element)
    package.touch(SETTINGS_PART)


def update_fields_enabled(package: DocumentPackage) -> bool:
    """True bila settings meminta Word memperbarui field saat membuka."""
    if not package.has_part(SETTINGS_PART):
        return False
    root = package.xml(SETTINGS_PART)
    element = root.find(W + UPDATE_FIELDS_TAG)
    if element is None:
        return False
    return (element.get(W + "val") or "true").casefold() in _TRUE_VALUES
