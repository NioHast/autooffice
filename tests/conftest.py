"""Konfigurasi pytest bersama untuk suite AutoOffice."""

import re
import shutil
import subprocess

import pytest

from autooffice.cli.doctor import MIN_PANDOC_VERSION

_VERSION_LINE = re.compile(r"^pandoc(?:\.exe)?\s+(?P<version>\d+(?:\.\d+)*)", re.IGNORECASE)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Hentikan sesi bila Pandoc tidak ada atau lebih rendah dari versi minimum."""
    del session
    minimum = ".".join(str(part) for part in MIN_PANDOC_VERSION)
    command = shutil.which("pandoc")
    if command is None:
        pytest.exit(
            f"Pandoc tidak ditemukan; versi minimum {minimum}. Pasang Pandoc sesuai "
            "petunjuk di docs/user/quickstart.md sebelum menjalankan test.",
            returncode=1,
        )
    release = _pandoc_release(command)
    if release is None:
        pytest.exit(
            f"Versi Pandoc tidak terbaca dari `pandoc --version`; versi minimum "
            f"{minimum}. Pasang Pandoc sesuai petunjuk di docs/user/quickstart.md "
            "sebelum menjalankan test.",
            returncode=1,
        )
    if release < MIN_PANDOC_VERSION:
        current = ".".join(str(part) for part in release)
        pytest.exit(
            f"Pandoc {current} lebih rendah dari versi minimum {minimum}. Pasang "
            "Pandoc terbaru sesuai petunjuk di docs/user/quickstart.md sebelum "
            "menjalankan test.",
            returncode=1,
        )


def _pandoc_release(command: str) -> tuple[int, ...] | None:
    """Ambil versi Pandoc dari baris pertama keluaran ``--version``."""
    try:
        completed = subprocess.run(
            [command, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except OSError, subprocess.SubprocessError:
        return None
    lines = (completed.stdout or completed.stderr or "").strip().splitlines()
    if not lines:
        return None
    match = _VERSION_LINE.match(lines[0].strip())
    if match is None:
        return None
    return tuple(int(part) for part in match.group("version").split("."))
