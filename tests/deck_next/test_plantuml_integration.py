"""Tes integrasi PlantUML nyata untuk deck v2."""

import io
import os
from pathlib import Path

import pytest
from PIL import Image

from autooffice.deck_next.media.plantuml import (
    JAVA_ENV_VAR,
    MAX_PNG_BYTES,
    PLANTUML_ENV_VAR,
    PNG_SIGNATURE,
    render_plantuml,
)

JAVA = os.environ.get(JAVA_ENV_VAR)
PLANTUML = os.environ.get(PLANTUML_ENV_VAR)
AVAILABLE = (
    bool(JAVA and PLANTUML) and Path(JAVA or "").is_file() and Path(PLANTUML or "").is_file()
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not AVAILABLE,
        reason="AUTOOFFICE_PLANTUML/AUTOOFFICE_JAVA tidak tersedia",
    ),
]


def test_real_plantuml_render_is_byte_identical(tmp_path: Path) -> None:
    source = tmp_path / "diagram.puml"
    source.write_text("@startuml\nAlice -> Bob: halo\n@enduml\n", encoding="utf-8")
    cache = tmp_path / "cache"

    first = render_plantuml(source, cache)
    second = render_plantuml(source, cache)

    assert first == second
    assert first.startswith(PNG_SIGNATURE)
    assert 100 < len(first) < MAX_PNG_BYTES
    image = Image.open(io.BytesIO(first))
    image.load()
    assert image.width > 0
    assert image.height > 0
    assert len(list(cache.iterdir())) == 1
