"""Konfigurasi pytest bersama untuk suite AutoOffice."""

import os
import sys
from pathlib import Path

import pytest

REQUIRE_PANDOC_ENV_VAR = "AUTOOFFICE_REQUIRE_PANDOC"
REQUIRE_PANDOC_VALUES = frozenset({"1", "true", "yes"})

# Cakupan test bermarker ``requires_pandoc`` agar ringkasan skip tidak sekadar
# angka: pembaca tahu bagian mana yang tidak berjalan tanpa Pandoc.
_PANDOC_SKIP_SCOPE = {
    "test_pipeline_determinism.py": "hash baseline dan caption end-to-end",
    "test_pipeline_sections.py": "section DOCX end-to-end",
    "test_pipeline_metadata.py": "metadata dan daftar isi end-to-end",
    "test_filter_tables.py": "filter tabel lewat Pandoc",
    "test_filter_equations.py": "filter persamaan lewat Pandoc",
}

_PANDOC_SKIPS: list[str] = []


def _require_pandoc() -> bool:
    """True bila environment mewajibkan test Pandoc berjalan."""
    value = os.environ.get(REQUIRE_PANDOC_ENV_VAR, "").strip().casefold()
    return value in REQUIRE_PANDOC_VALUES


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Ubah skip Pandoc menjadi kegagalan saat mode ketat aktif."""
    del call
    outcome = yield
    report = outcome.get_result()
    if not report.skipped or item.get_closest_marker("requires_pandoc") is None:
        return
    _PANDOC_SKIPS.append(item.nodeid.split("::", 1)[0])
    if not _require_pandoc():
        return
    report.outcome = "failed"
    report.longrepr = (
        f"{item.nodeid} di-skip karena Pandoc/filter tidak terpasang, "
        f"tetapi {REQUIRE_PANDOC_ENV_VAR}=1 mewajibkan test ini berjalan"
    )


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Cetak ringkasan skip Pandoc ke stderr setelah sesi selesai."""
    del terminalreporter, exitstatus, config
    if not _PANDOC_SKIPS:
        return
    counts: dict[str, int] = {}
    for path in _PANDOC_SKIPS:
        counts[path] = counts.get(path, 0) + 1
    lines = [f"Ringkasan skip Pandoc: {len(_PANDOC_SKIPS)} test di {len(counts)} file."]
    for path in sorted(counts):
        scope = _PANDOC_SKIP_SCOPE.get(Path(path).name, "test DOCX yang membutuhkan Pandoc")
        lines.append(f"  - {path}: {counts[path]} test ({scope})")
    lines.append(
        f"Set {REQUIRE_PANDOC_ENV_VAR}=1 untuk menggagalkan skip ini alih-alih melewatinya."
    )
    print("\n".join(lines), file=sys.stderr)
