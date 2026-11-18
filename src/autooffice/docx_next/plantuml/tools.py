"""Pencarian executable PlantUML/Java dan penyusunan perintah render.

PlantUML boleh berupa ``plantuml.jar``, skrip Python (untuk test), atau
executable langsung. Sumber diagram selalu dikirim lewat stdin dan PNG dibaca
dari stdout sehingga tidak ada berkas sementara dari PlantUML.
"""

import os
import shutil
import sys
from pathlib import Path

from .constants import (
    JAVA_ENV_VAR,
    JAVA_HOME_ENV_VAR,
    PLANTUML_ENV_VAR,
    PLANTUML_INSTALL_HINT,
)
from .errors import PlantUmlError
from .options import RenderOptions

__all__ = [
    "find_java",
    "find_plantuml",
    "missing_message",
    "plantuml_command",
    "tool_prefix",
]


def _find_candidate(value: str | Path) -> str | None:
    raw = str(value)
    candidate = Path(raw).expanduser()
    if candidate.is_file():
        return str(candidate)
    return shutil.which(raw)


def find_plantuml(explicit: str | Path | None = None) -> str | None:
    """Cari PlantUML dari path eksplisit, ``AUTOOFFICE_PLANTUML``, atau ``PATH``.

    Nilai environment boleh berupa ``plantuml.jar`` maupun executable
    ``plantuml``. Nilai kosong dianggap tidak diset sehingga pencarian jatuh ke
    ``PATH``. ``None`` berarti PlantUML tidak ditemukan.
    """

    if explicit is not None:
        return _find_candidate(explicit)
    configured = os.environ.get(PLANTUML_ENV_VAR)
    if configured:
        return _find_candidate(configured)
    return shutil.which("plantuml")


def missing_message(explicit: str | Path | None = None) -> str:
    """Pesan jelas saat PlantUML tidak ditemukan."""

    if explicit is not None:
        return f"PlantUML tidak ditemukan: {explicit}. {PLANTUML_INSTALL_HINT}"
    configured = os.environ.get(PLANTUML_ENV_VAR)
    if configured:
        return (
            f"PlantUML tidak ditemukan: {PLANTUML_ENV_VAR} menunjuk path yang "
            f"tidak dapat dijalankan: {configured!r}. {PLANTUML_INSTALL_HINT}"
        )
    return f"PlantUML tidak ditemukan di PATH. {PLANTUML_INSTALL_HINT}"


def find_java() -> str | None:
    """Cari executable ``java`` untuk menjalankan ``plantuml.jar``."""

    configured = os.environ.get(JAVA_ENV_VAR)
    if configured is not None and configured.strip():
        return _find_candidate(configured)
    home = os.environ.get(JAVA_HOME_ENV_VAR)
    if home:
        executable = "java.exe" if os.name == "nt" else "java"
        candidate = Path(home).expanduser() / "bin" / executable
        if candidate.is_file():
            return str(candidate)
    return shutil.which("java")


def tool_prefix(executable: str) -> list[str]:
    """Prefix perintah untuk jar, skrip Python, atau executable langsung."""

    suffix = Path(executable).suffix.lower()
    if suffix == ".jar":
        java = find_java()
        if java is None:
            raise PlantUmlError(
                "Java tidak ditemukan untuk menjalankan plantuml.jar; set "
                f"{JAVA_ENV_VAR} ke executable java, set {JAVA_HOME_ENV_VAR}, "
                "atau pastikan `java` ada di PATH.",
                code="PLANTUML-JAVA",
            )
        return [java, "-Djava.awt.headless=true", "-jar", executable]
    if suffix in {".py", ".pyw"}:
        return [sys.executable, executable]
    return [executable]


def plantuml_command(executable: str, options: RenderOptions) -> list[str]:
    """Susun command PlantUML yang membaca sumber dari stdin."""

    return [
        *tool_prefix(executable),
        "--png",
        "--charset",
        "UTF-8",
        "--disable-metadata",
        "--threads",
        "1",
        "--stop-on-error",
        "--no-error-image",
        "--pragma",
        "layout=smetana",
        *options.arguments(),
        "-secure",
        "-pipe",
    ]
