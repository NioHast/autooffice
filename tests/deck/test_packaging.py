"""Tes spec dan template deck lewat package data, bukan path repo."""

from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

import pytest
from pptx import Presentation

from autooffice.deck.template.contract import THEME_NAMES, check_template

pytestmark = pytest.mark.packaging


def _data_dir() -> Traversable:
    return resources.files("autooffice.deck").joinpath("data")


def test_template_spec_is_readable_from_package_data() -> None:
    spec = _data_dir().joinpath("template-spec.yaml")

    text = spec.read_text(encoding="utf-8")

    assert "version: 2" in text
    assert "layouts:" in text
    assert "areas:" in text
    assert "slots:" in text


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_template_presentation_opens_from_package_data(theme: str) -> None:
    template = _data_dir().joinpath("templates", f"template-{theme}.pptx")

    with template.open("rb") as stream:
        presentation = Presentation(stream)

    assert len(presentation.slides) == 16


@pytest.mark.parametrize("theme", THEME_NAMES)
def test_check_template_ignores_working_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    theme: str,
) -> None:
    monkeypatch.chdir(tmp_path)

    report = check_template(theme)

    assert report.ok
    assert report.theme == theme
