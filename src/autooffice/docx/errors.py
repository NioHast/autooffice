"""Hierarki error mesin DOCX generasi baru.

Semua kegagalan engine ``docx`` membawa kode stabil yang dapat dipakai
pemanggil untuk membedakan jenis kesalahan tanpa membaca teks pesan. Modul ini
tidak mewarisi error pipeline lama dan tidak melakukan I/O.
"""

from collections.abc import Iterator

__all__ = [
    "ERROR_CODES",
    "ConfigError",
    "DocxNextError",
    "FilterError",
    "PipelineError",
    "iter_error_codes",
]


class DocxNextError(Exception):
    """Error dasar engine DOCX generasi baru dengan kode dan pesan stabil."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


class ConfigError(DocxNextError):
    """Kesalahan konfigurasi front matter atau aset format."""


class FilterError(DocxNextError):
    """Kesalahan input, node, atau output filter Pandoc."""


class PipelineError(DocxNextError):
    """Kesalahan urutan build, pemanggilan Pandoc, atau package pass."""


ERROR_CODES: dict[str, str] = {
    "BIBLIOGRAPHY-TITLE": "Judul daftar pustaka wajib diisi saat dokumen memuat sitasi.",
    "CAPTION-CONFIG": "Konfigurasi caption tidak lengkap atau label wajibnya belum diisi.",
    "CAPTION-NODE": "Node caption, tabel, atau gambar tidak memiliki struktur yang diwajibkan.",
    "CAPTION-NUMBER": "Caption muncul sebelum Heading 1 sehingga nomornya tidak dapat ditentukan.",
    "CAPTION-TEXT-PREFIX": "Teks caption tidak memakai prefix label yang sesuai.",
    "CFG-BODY-ORDER": "Urutan heading body tidak valid karena Heading 2/3 mendahului Heading 1.",
    "CONFIG-REFERENCE": "Berkas reference.docx untuk format yang dipilih tidak ditemukan.",
    "CONFIG-TYPE": "Nilai front matter atau konfigurasi memiliki tipe yang tidak diharapkan.",
    "CONFIG-UNKNOWN-KEY": "Front matter atau konfigurasi memuat kunci yang tidak dikenal.",
    "CONFIG-YAML": "Front matter YAML tidak dapat diparse.",
    "DOCUMENT-FRONT-MATTER": "Front matter dokumen tidak ditutup dengan '---' atau '...'.",
    "DOCUMENT-INPUT": "Berkas dokumen tidak ditemukan, bukan UTF-8, atau tidak dapat dibaca.",
    "EQUATION-CHAPTER": "Nomor bab untuk persamaan tidak dapat ditentukan.",
    "EQUATION-NODE": "Node Math tidak memiliki struktur atau tipe tampilan yang valid.",
    "EQUATION-TAB": "Persamaan tidak memiliki tab perataan yang diwajibkan.",
    "FILTER-INPUT": "Input filter Pandoc tidak valid atau tidak dapat dibaca.",
    "FILTER-NODE": "Node dokumen dari Pandoc tidak sesuai kontrak filter.",
    "FILTER-OUTPUT": "Filter gagal menulis output atau output tidak valid.",
    "LIST-CATEGORY": "Kategori daftar tidak dikenal.",
    "LIST-TITLE": "Judul daftar wajib diisi untuk kategori daftar yang aktif.",
    "MANIFEST-HASH-MISMATCH": "Hash manifest tidak cocok dengan berkas output.",
    "MANIFEST-INPUT": "Berkas input manifest tidak ditemukan atau tidak dapat dibaca.",
    "MANIFEST-SCHEMA": "Struktur atau nilai manifest tidak sesuai schema.",
    "MANIFEST-WRITE": "Manifest gagal ditulis atau dipindahkan ke lokasi final.",
    "PACKAGE": "Kesalahan umum lapisan package DOCX tanpa kode khusus.",
    "PACKAGE-ABSOLUTE-PATH": "Paket DOCX memuat path absolut yang tidak diizinkan.",
    "PACKAGE-FIELD": "Struktur field DOCX tidak lengkap atau instruksinya kosong.",
    "PACKAGE-FOOTER": "Part atau relationship footer tidak dapat dipakai.",
    "PACKAGE-FOOTNOTE": "Part footnote tidak ada atau referensinya menggantung.",
    "PACKAGE-NUMBERING": "Definisi numbering heading tidak lengkap atau gagal dipasang.",
    "PACKAGE-OPEN": "Berkas DOCX bukan ZIP valid atau part wajibnya tidak dapat dibaca.",
    "PACKAGE-SAVE": "Paket DOCX gagal ditulis secara atomik atau gagal diverifikasi.",
    "PACKAGE-SETTINGS": "Part settings DOCX tidak ada atau w:updateFields gagal dipasang.",
    "PACKAGE-SECTPR": "Struktur w:sectPr tidak lengkap atau peran section tidak dikenal.",
    "PACKAGE-VERIFY": "Verifikasi paket DOCX menemukan pelanggaran.",
    "PIPELINE-ASSET": "Aset pipeline tidak ditemukan, di luar direktori, atau tidak dapat dibaca.",
    "PIPELINE-COMMIT": "Commit output DOCX atau manifest gagal dan rollback diperlukan.",
    "PIPELINE-METADATA": "Metadata dokumen gagal dibaca atau diterapkan.",
    "PIPELINE-OUTPUT": "Output DOCX tidak terbentuk di lokasi sementara.",
    "PIPELINE-PANDOC": "Pandoc tidak dapat dijalankan atau gagal menyelesaikan konversi.",
    "PIPELINE-REFERENCE": "reference.docx tidak dapat dibaca atau kehilangan properti section.",
    "PIPELINE-ROLES": "Rencana peran section tidak sesuai dengan jumlah section DOCX.",
    "PLANTUML-CACHE": "Cache gambar PlantUML gagal dibaca, ditulis, atau dipindahkan.",
    "PLANTUML-EXEC": "Proses PlantUML gagal dijalankan.",
    "PLANTUML-FAILED": "PlantUML selesai tanpa menghasilkan diagram yang valid.",
    "PLANTUML-INPUT": "Sumber atau token PlantUML tidak valid.",
    "PLANTUML-JAVA": "Java yang dibutuhkan PlantUML tidak tersedia atau gagal dijalankan.",
    "PLANTUML-MISSING": "Berkas atau alat PlantUML yang dibutuhkan tidak ditemukan.",
    "PLANTUML-NO-DIAGRAM": "Sumber PlantUML tidak memuat diagram yang dapat dirender.",
    "PLANTUML-OUTPUT": "Gambar hasil PlantUML gagal ditulis atau tidak valid.",
    "PLANTUML-SYNTAX": "PlantUML melaporkan kesalahan sintaks pada sumber diagram.",
    "PLANTUML-TIMEOUT": "Render PlantUML melewati batas waktu.",
    "REF-BUILD": "Build reference.docx gagal.",
    "REF-DRIFT": "Reference.docx menyimpang dari baseline yang diharapkan.",
    "REF-INPUT": "Berkas input reference.docx tidak ditemukan atau tidak dapat dibaca.",
    "REF-VERIFY": "Verifikasi reference.docx gagal.",
    "TERMS-DUPLICATE": "Glosarium memuat istilah duplikat.",
    "TERMS-GLOSSARY": "Glosarium tidak ditemukan, bukan UTF-8, atau memuat entri kosong.",
    "TOC-FIELD": "Field TOC tidak valid atau muncul lebih dari sekali.",
    "TOC-MARKER-MISSING": "Marker daftar isi yang diwajibkan tidak ditemukan.",
    "TOC-MARKER-UNEXPECTED": "Marker daftar isi muncul di posisi yang tidak diharapkan.",
    "TOC-TITLE": "Judul daftar isi wajib diisi dan tidak boleh kosong.",
    "VAL-CAPTION": "Caption tabel atau alt text gambar tidak valid.",
}


def iter_error_codes() -> Iterator[tuple[str, str]]:
    """Iterasi pasangan kode error DOCX dan artinya."""
    yield from ERROR_CODES.items()
