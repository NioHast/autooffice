"""Registry kode error domain CLI AutoOffice."""

from collections.abc import Iterator

__all__ = ["ERROR_CODES", "iter_error_codes"]


ERROR_CODES: dict[str, str] = {
    "CLI-ARGS": "Argumen CLI tidak valid.",
    "CLI-COMMAND": "Perintah CLI tidak dikenal.",
    "CLI-DOCX": "Build DOCX melalui CLI gagal.",
    "CLI-ERROR": "Kegagalan CLI yang tidak memiliki kode domain khusus.",
    "CLI-GOOGLE": "Kredensial atau akses Google melalui CLI gagal.",
    "CLI-INPUT-MISSING": "Berkas input CLI tidak ditemukan.",
    "CLI-INPUT-NAME": "Nama berkas input tidak aman atau tidak valid.",
    "CLI-INPUT-TYPE": "Jenis input tidak dapat ditentukan atau tidak didukung.",
    "CLI-IO": "Operasi berkas atau IO melalui CLI gagal.",
    "CLI-OUT-CREATE": "Direktori output gagal dibuat.",
    "CLI-OUT-NOT-DIR": "Path output ada tetapi bukan direktori.",
    "CLI-OUTPUT": "Penulisan output melalui CLI gagal.",
    "CLI-REPORT-NAME": "report_name tidak aman atau tidak valid.",
    "CLI-STATE-PATH": "Path state .autooffice tidak aman atau keluar dari direktori deck.",
    "CLI-SYNC-MODE": "Mode sinkronisasi tidak dikenal atau tidak didukung.",
    "CLI-SYNC-TARGET": "Mode sinkronisasi tidak cocok dengan target yang dipilih.",
    "CLI-TARGET-EMPTY": "Nilai target kosong.",
    "CLI-TARGET-INVALID": "Target tidak dikenal atau tidak cocok dengan jenis input.",
    "CLI-TARGET-MISSING": "Target wajib dipilih atau tidak dapat ditentukan dari input.",
    "CLI-THEME": "Nama theme tidak dikenal.",
    "CLI-THEME-TARGET": "Theme hanya berlaku untuk target deck.",
}


def iter_error_codes() -> Iterator[tuple[str, str]]:
    """Iterasi pasangan kode error CLI dan artinya."""
    yield from ERROR_CODES.items()
