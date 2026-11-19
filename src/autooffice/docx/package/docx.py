"""Model paket DOCX berbasis ZIP dan ``lxml``.

``DocumentPackage`` menyimpan setiap part sebagai byte asli. Part hanya
diserialisasi ulang setelah pemanggil memutasi pohon XML-nya lewat
:meth:`DocumentPackage.xml` lalu :meth:`DocumentPackage.touch`, atau lewat
:meth:`DocumentPackage.set_xml`. Part lain dipertahankan byte-identik.

ZIP ditulis deterministik: ``[Content_Types].xml`` selalu menjadi entri
pertama, entri lain diurutkan menurut nama, timestamp tetap 1980-01-01,
kompresi deflate, dan atribut ``ZipInfo`` tetap. Simpan memakai berkas
sementara di direktori tujuan lalu ``os.replace``; kegagalan tidak menyentuh
berkas tujuan lama.

Modul ini tidak menulis format visual. Semua mutasi WordprocessingML berada di
``sections.py``, ``fields.py``, dan ``footnotes.py``; verifikasi berada di
``verify.py``.
"""

import contextlib
import io
import os
import posixpath
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from .custom import sanitize_custom_properties
from .errors import (
    PackageError,
    PackageOpenError,
    PackageSaveError,
    PackageVerifyError,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"
CT = f"{{{CT_NS}}}"
REL = f"{{{REL_NS}}}"

CONTENT_TYPES_PART = "[Content_Types].xml"
PACKAGE_RELS_PART = "_rels/.rels"
DOCUMENT_PART = "word/document.xml"
DOCUMENT_RELS_PART = "word/_rels/document.xml.rels"
STYLES_PART = "word/styles.xml"
FOOTNOTES_PART = "word/footnotes.xml"

OFFICE_DOCUMENT_RELATIONSHIP = f"{R_NS}/officeDocument"
STYLES_RELATIONSHIP = f"{R_NS}/styles"
FOOTER_RELATIONSHIP = f"{R_NS}/footer"
FOOTNOTES_RELATIONSHIP = f"{R_NS}/footnotes"

DOCUMENT_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
STYLES_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"
FOOTER_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"
FOOTNOTES_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
)

ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)
_EXTERNAL_ATTRIBUTE = 0o600 << 16
_COMPRESSION_LEVEL = 9


@dataclass(frozen=True)
class Relationship:
    """Satu relationship OPC milik sebuah part."""

    id: str
    type: str
    target: str
    mode: str | None = None


@dataclass
class _Part:
    """Byte asli satu part beserta pohon XML yang sudah diparse."""

    name: str
    data: bytes
    element: etree._Element | None = None
    dirty: bool = False


def parse_xml(data: bytes, part_name: str) -> etree._Element:
    """Parse XML part tanpa resolusi entitas atau jaringan.

    ``lxml`` melempar ``XMLSyntaxError`` untuk byte rusak; error itu dibungkus
    menjadi :class:`PackageOpenError` dengan nama part agar kegagalan menunjuk
    sumbernya.
    """

    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        return etree.fromstring(data, parser=parser)
    except etree.XMLSyntaxError as error:
        raise PackageOpenError(f"part {part_name} bukan XML valid: {error}") from error


def serialize_xml(root: etree._Element) -> bytes:
    """Serialisasi pohon XML sebagai deklarasi UTF-8 standalone."""

    result = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    if not isinstance(result, bytes):
        raise PackageError(f"serialisasi XML mengembalikan {type(result).__name__}")
    return result


def _rels_path(part_name: str) -> str:
    """Path part relationship untuk satu part, termasuk akar paket."""

    if not part_name:
        return PACKAGE_RELS_PART
    directory, _, filename = part_name.rpartition("/")
    prefix = f"{directory}/" if directory else ""
    return f"{prefix}_rels/{filename}.rels"


def _source_of_rels(rels_name: str) -> str:
    """Part sumber yang memiliki sebuah part ``*.rels``."""

    directory, filename = posixpath.split(rels_name)
    if filename == ".rels":
        return ""
    parent = posixpath.dirname(directory)
    return posixpath.join(parent, filename.removesuffix(".rels"))


def _validate_part_name(name: str) -> None:
    """Tolak nama part absolut, bertanda balik, atau keluar dari paket."""

    segments = name.split("/")
    if (
        not name
        or "\\" in name
        or name.startswith("/")
        or any(segment in {"", ".", ".."} for segment in segments)
    ):
        raise PackageOpenError(f"nama part tidak valid: {name!r}")


class DocumentPackage:
    """Paket DOCX di memori dengan operasi part, relationship, dan simpan atomik."""

    def __init__(self, parts: dict[str, _Part], *, source: str | None = None) -> None:
        self._parts = parts
        self.source = source

    @classmethod
    def load(cls, path: str | Path) -> DocumentPackage:
        """Baca DOCX dari disk; ``PackageOpenError`` bila bukan ZIP valid."""

        source = Path(path)
        try:
            data = source.read_bytes()
        except OSError as error:
            raise PackageOpenError(f"berkas tidak dapat dibaca: {source}: {error}") from error
        return cls.from_bytes(data, source=str(source))

    @classmethod
    def from_bytes(cls, data: bytes, *, source: str | None = None) -> DocumentPackage:
        """Baca DOCX dari byte di memori.

        Seluruh entri ZIP dibaca sekali. Entri ganda, nama part tidak aman, dan
        arsip yang bukan ZIP ditolak sebelum paket dipakai.
        """

        label = source or "<memori>"
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = [info.filename for info in archive.infolist()]
                if len(names) != len(set(names)):
                    raise PackageOpenError(f"entri ZIP ganda di {label}")
                parts: dict[str, _Part] = {}
                for name in names:
                    _validate_part_name(name)
                    parts[name] = _Part(name=name, data=archive.read(name))
        except PackageOpenError:
            raise
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError) as error:
            raise PackageOpenError(f"{label} bukan DOCX/ZIP valid: {error}") from error
        package = cls(parts, source=source)
        for required in (CONTENT_TYPES_PART, DOCUMENT_PART):
            if not package.has_part(required):
                raise PackageOpenError(f"{label} tidak memiliki part {required}")
        return package

    @property
    def part_names(self) -> tuple[str, ...]:
        """Nama seluruh part dalam urutan deterministik."""

        return tuple(sorted(self._parts))

    def has_part(self, name: str) -> bool:
        """True bila part ada di paket."""

        return name in self._parts

    def part_bytes(self, name: str) -> bytes:
        """Byte efektif satu part, termasuk mutasi yang belum disimpan."""

        part = self._require_part(name)
        if part.dirty and part.element is not None:
            return serialize_xml(part.element)
        return part.data

    def xml(self, name: str) -> etree._Element:
        """Pohon XML part; hasil parse di-cache sampai paket disimpan.

        Pemanggil yang memutasi pohon wajib memanggil :meth:`touch` agar byte
        part ditulis ulang saat simpan.
        """

        part = self._require_part(name)
        if part.element is None:
            part.element = parse_xml(part.data, name)
        return part.element

    def set_xml(self, name: str, root: etree._Element) -> None:
        """Ganti pohon XML part; part baru dibuat bila belum ada."""

        if not isinstance(root, etree._Element):
            raise PackageError(f"part {name} bukan elemen XML")
        previous = self._parts.get(name)
        data = previous.data if previous is not None else b""
        self._parts[name] = _Part(name=name, data=data, element=root, dirty=True)

    def touch(self, name: str) -> None:
        """Tandai part yang pohon XML-nya sudah dimutasi agar ditulis ulang."""

        part = self._require_part(name)
        if part.element is None:
            raise PackageError(f"part {name} belum diparse sebelum touch")
        part.dirty = True

    def relationships(self, part_name: str) -> tuple[Relationship, ...]:
        """Relationship milik part; tuple kosong bila part tidak punya rels."""

        rels_name = _rels_path(part_name)
        if not self.has_part(rels_name):
            return ()
        root = self.xml(rels_name)
        return tuple(
            Relationship(
                id=element.get("Id") or "",
                type=element.get("Type") or "",
                target=element.get("Target") or "",
                mode=element.get("TargetMode"),
            )
            for element in root.findall(REL + "Relationship")
        )

    def relationship(self, part_name: str, relationship_id: str) -> Relationship | None:
        """Cari satu relationship menurut ``Id``; ``None`` bila tidak ada."""

        for relationship in self.relationships(part_name):
            if relationship.id == relationship_id:
                return relationship
        return None

    def resolve_relationship(self, part_name: str, relationship_id: str) -> str | None:
        """Path part target internal untuk sebuah relationship, atau ``None``."""

        relationship = self.relationship(part_name, relationship_id)
        if relationship is None or relationship.mode == "External":
            return None
        target = relationship.target
        if target.startswith("/"):
            return posixpath.normpath(target.lstrip("/"))
        return posixpath.normpath(posixpath.join(posixpath.dirname(part_name), target))

    def add_relationship(
        self,
        part_name: str,
        relationship_type: str,
        target: str,
        *,
        external: bool = False,
    ) -> str:
        """Tambahkan relationship baru dan kembalikan ``Id`` unik.

        ``Id`` memakai pola ``rId<N>`` dengan nomor terkecil yang belum dipakai
        sehingga hasil deterministik. target eksternal ditandai
        ``TargetMode="External"``.
        """

        rels_name = _rels_path(part_name)
        if self.has_part(rels_name):
            root = self.xml(rels_name)
        else:
            root = etree.Element(REL + "Relationships", nsmap={None: REL_NS})
            self.set_xml(rels_name, root)
        used = {element.get("Id") for element in root.findall(REL + "Relationship")}
        number = 1
        while f"rId{number}" in used:
            number += 1
        relationship_id = f"rId{number}"
        attributes = {
            "Id": relationship_id,
            "Type": relationship_type,
            "Target": target,
        }
        if external:
            attributes["TargetMode"] = "External"
        etree.SubElement(root, REL + "Relationship", **attributes)
        self.touch(rels_name)
        return relationship_id

    def content_type(self, part_name: str) -> str | None:
        """Content type efektif sebuah part berdasarkan override atau default."""

        root = self.xml(CONTENT_TYPES_PART)
        target = f"/{part_name}"
        for override in root.findall(CT + "Override"):
            if override.get("PartName") == target:
                value = override.get("ContentType")
                return value if isinstance(value, str) else None
        extension = part_name.rsplit(".", 1)[-1].lower() if "." in part_name else ""
        for default in root.findall(CT + "Default"):
            if (default.get("Extension") or "").lower() == extension:
                value = default.get("ContentType")
                return value if isinstance(value, str) else None
        return None

    def ensure_content_type(self, part_name: str, content_type: str) -> None:
        """Pastikan part punya ``Override`` content type yang diminta."""

        root = self.xml(CONTENT_TYPES_PART)
        target = f"/{part_name}"
        for override in root.findall(CT + "Override"):
            if override.get("PartName") == target:
                if override.get("ContentType") != content_type:
                    override.set("ContentType", content_type)
                    self.touch(CONTENT_TYPES_PART)
                return
        etree.SubElement(
            root,
            CT + "Override",
            PartName=target,
            ContentType=content_type,
        )
        self.touch(CONTENT_TYPES_PART)

    def to_bytes(self) -> bytes:
        """Bangun arsip ZIP deterministik setelah pemeriksaan integritas OPC."""

        self._check_integrity()
        names = self.part_names
        ordered = [CONTENT_TYPES_PART]
        ordered.extend(name for name in names if name != CONTENT_TYPES_PART)
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", allowZip64=True) as archive:
            for name in ordered:
                info = zipfile.ZipInfo(name, date_time=ZIP_EPOCH)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 0
                info.external_attr = _EXTERNAL_ATTRIBUTE
                info.internal_attr = 0
                archive.writestr(
                    info,
                    self.part_bytes(name),
                    compresslevel=_COMPRESSION_LEVEL,
                )
        return stream.getvalue()

    def save(self, path: str | Path, *, verify: bool = True) -> None:
        """Simpan paket secara atomik ke ``path``.

        Nilai string langsung di custom properties (``vt:lpstr`` dan
        ``vt:lpwstr``), termasuk properti milik pengguna, dinormalisasi lebih
        dulu: nilai yang berupa path absolut diganti basename agar byte DOCX
        tidak bergantung pada lokasi checkout. Nilai di dalam ``vt:vector``
        tidak disentuh. Bila ``verify`` benar, ``verify.verify_package``
        dijalankan sebelum berkas sementara dibuat. Kegagalan verifikasi,
        penulisan, atau ``os.replace`` tidak mengubah berkas tujuan yang sudah
        ada dan tidak meninggalkan berkas sementara.
        """

        sanitize_custom_properties(self)
        if verify:
            from .verify import verify_package

            problems = verify_package(self)
            if problems:
                details = "; ".join(
                    f"{problem.code} {problem.part}: {problem.message}" for problem in problems
                )
                raise PackageVerifyError(f"{len(problems)} pelanggaran: {details}")
        data = self.to_bytes()
        destination = Path(path)
        temporary: str | None = None
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(
                prefix=f".{destination.name}.",
                suffix=".tmp",
                dir=destination.parent,
            )
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
            temporary = None
        except OSError as error:
            raise PackageSaveError(f"gagal menyimpan {destination}: {error}") from error
        finally:
            if temporary is not None:
                with contextlib.suppress(OSError):
                    os.unlink(temporary)

    def _require_part(self, name: str) -> _Part:
        """Kembalikan part atau lempar ``PackageError``."""

        part = self._parts.get(name)
        if part is None:
            raise PackageError(f"part tidak ditemukan: {name}")
        return part

    def _check_integrity(self) -> None:
        """Periksa content type, relationship, dan well-formedness part XML."""

        for required in (CONTENT_TYPES_PART, PACKAGE_RELS_PART, DOCUMENT_PART):
            if not self.has_part(required):
                raise PackageSaveError(f"part wajib tidak ada: {required}")
        for name in self.part_names:
            if name == CONTENT_TYPES_PART:
                continue
            if self.content_type(name) is None:
                raise PackageSaveError(f"content type tidak ditemukan untuk {name}")
            if name.endswith((".xml", ".rels")):
                self.xml(name)
        for name in self.part_names:
            if name.endswith(".rels"):
                self._check_relationships(name)
        self._check_content_type_elements()

    def _check_relationships(self, rels_name: str) -> None:
        """Pastikan ``Id`` unik dan setiap target internal menunjuk part nyata."""

        source = _source_of_rels(rels_name)
        seen: set[str] = set()
        for relationship in self.relationships(source):
            if not relationship.id:
                raise PackageSaveError(f"relationship tanpa Id di {rels_name}")
            if relationship.id in seen:
                raise PackageSaveError(f"relationship Id ganda di {rels_name}: {relationship.id}")
            seen.add(relationship.id)
            if relationship.mode == "External":
                continue
            target = posixpath.normpath(
                relationship.target.lstrip("/")
                if relationship.target.startswith("/")
                else posixpath.join(posixpath.dirname(source), relationship.target)
            )
            if not self.has_part(target):
                raise PackageSaveError(
                    f"relationship {relationship.id} di {rels_name} menunjuk part hilang: {target}"
                )

    def _check_content_type_elements(self) -> None:
        """Tolak ``Override`` ganda atau atribut content type yang kosong."""

        root = self.xml(CONTENT_TYPES_PART)
        overrides: set[str] = set()
        for override in root.findall(CT + "Override"):
            name = override.get("PartName") or ""
            content_type = override.get("ContentType") or ""
            if not name or not content_type:
                raise PackageSaveError("Override content type tanpa PartName/ContentType")
            if name in overrides:
                raise PackageSaveError(f"Override content type ganda: {name}")
            overrides.add(name)
            if not self.has_part(name.lstrip("/")):
                raise PackageSaveError(f"Override content type menunjuk part hilang: {name}")
