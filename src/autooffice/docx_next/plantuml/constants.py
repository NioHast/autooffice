"""Konstanta render PlantUML untuk engine DOCX generasi baru."""

IMAGE_DIR = "gambar"
HASH_LENGTH = 12
DEFAULT_TIMEOUT = 180
MAX_OUTPUT_BYTES = 32 * 1024 * 1024
MAX_ERROR_BYTES = 64 * 1024
CACHE_FORMAT = 1
CACHE_METADATA_SUFFIX = ".json"
MAX_CACHE_METADATA_BYTES = 1_000_000

# Nilai tetap agar timestamp DOCX dan artefak render tidak bergantung jam mesin.
SOURCE_DATE_EPOCH = "1577836800"

PLANTUML_ENV_VAR = "AUTOOFFICE_PLANTUML"
JAVA_ENV_VAR = "AUTOOFFICE_JAVA"
JAVA_HOME_ENV_VAR = "JAVA_HOME"

MATERIALIZED_NAME = "document.md"

PLANTUML_INSTALL_HINT = (
    "Unduh PlantUML dari https://plantuml.com/download atau pasang paket "
    f"PlantUML, lalu set {PLANTUML_ENV_VAR} ke path plantuml.jar/executable "
    "atau pastikan `plantuml` ada di PATH. Bila memakai jar, sediakan Java "
    f"lewat {JAVA_ENV_VAR}, {JAVA_HOME_ENV_VAR}, atau PATH."
)

__all__ = [
    "CACHE_FORMAT",
    "CACHE_METADATA_SUFFIX",
    "DEFAULT_TIMEOUT",
    "HASH_LENGTH",
    "IMAGE_DIR",
    "JAVA_ENV_VAR",
    "JAVA_HOME_ENV_VAR",
    "MATERIALIZED_NAME",
    "MAX_CACHE_METADATA_BYTES",
    "MAX_ERROR_BYTES",
    "MAX_OUTPUT_BYTES",
    "PLANTUML_ENV_VAR",
    "PLANTUML_INSTALL_HINT",
    "SOURCE_DATE_EPOCH",
]
