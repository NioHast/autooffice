"""Konfigurasi pytest bersama untuk suite AutoOffice."""

import shutil

import pytest


def pytest_sessionstart(session: pytest.Session) -> None:
    """Hentikan sesi bila prasyarat Pandoc tidak terpasang."""
    del session
    if shutil.which("pandoc") is None:
        pytest.exit(
            "Pandoc tidak ditemukan. Pasang Pandoc sesuai petunjuk di "
            "docs/user/quickstart.md sebelum menjalankan test.",
            returncode=1,
        )
