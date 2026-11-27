"""Kesalahan domain lapisan package DOCX.

Setiap exception membawa kode error stabil pada atribut ``code`` sehingga
pemanggil tidak perlu mem-parsing teks pesan. Kode mengikuti kontrak package:
``PACKAGE-OPEN``, ``PACKAGE-SECTPR``, ``PACKAGE-FOOTER``, ``PACKAGE-FIELD``,
``PACKAGE-FOOTNOTE``, ``PACKAGE-NUMBERING``, ``PACKAGE-SETTINGS``,
``PACKAGE-SAVE``, dan ``PACKAGE-VERIFY``.

Modul ini tidak membaca berkas, tidak menulis berkas, dan tidak memakai
``lxml``; seluruh isi hanya definisi exception.
"""


class PackageError(Exception):
    """Kesalahan dasar lapisan package DOCX.

    ``code`` dapat ditimpa lewat argumen kata kunci untuk kasus yang tidak
    punya subclass khusus. Pesan selalu berawalan kode agar log build dapat
    dipindai tanpa membuka objek exception.
    """

    default_code = "PACKAGE"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        self.code = code or self.default_code
        super().__init__(f"{self.code}: {message}")


class PackageOpenError(PackageError):
    """DOCX bukan ZIP valid atau part wajib tidak dapat dibaca."""

    default_code = "PACKAGE-OPEN"


class SectionError(PackageError):
    """Struktur ``w:sectPr`` tidak lengkap atau peran section tidak dikenal."""

    default_code = "PACKAGE-SECTPR"


class FooterError(PackageError):
    """Part footer atau relationship footer tidak dapat dipakai."""

    default_code = "PACKAGE-FOOTER"


class FieldError(PackageError):
    """Instruksi field kosong atau struktur field tidak lengkap."""

    default_code = "PACKAGE-FIELD"


class FootnoteError(PackageError):
    """Part footnote tidak ada atau referensi footnote menggantung."""

    default_code = "PACKAGE-FOOTNOTE"


class NumberingError(PackageError):
    """Definisi numbering heading tidak lengkap atau tidak dapat dipasang."""

    default_code = "PACKAGE-NUMBERING"


class SettingsError(PackageError):
    """Part settings tidak ada atau ``w:updateFields`` tidak dapat dipasang."""

    default_code = "PACKAGE-SETTINGS"


class PackageSaveError(PackageError):
    """Paket gagal ditulis secara atomik atau gagal diverifikasi sebelum tulis."""

    default_code = "PACKAGE-SAVE"


class PackageVerifyError(PackageError):
    """Verifikasi read-only menemukan pelanggaran pada paket."""

    default_code = "PACKAGE-VERIFY"
