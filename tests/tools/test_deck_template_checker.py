"""Tes checker spec dan template deck v2 tanpa pytest."""

import shutil
from pathlib import Path

from pptx import Presentation

from tools.quality import check_deck_template

TEMPLATE_DIR = (
    Path(__file__).resolve().parents[2] / "src" / "autooffice" / "deck" / "data" / "templates"
)
SPEC_PATH = TEMPLATE_DIR.parent / "template-spec.yaml"


def _copy_inputs(tmp_path: Path) -> tuple[Path, Path]:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    for name in ("template-indigo.pptx", "template-hitam.pptx", "templates.sha256"):
        shutil.copy2(TEMPLATE_DIR / name, template_dir / name)
    spec_path = tmp_path / "template-spec.yaml"
    shutil.copy2(SPEC_PATH, spec_path)
    return template_dir, spec_path


def test_checker_accepts_repository_templates() -> None:
    result = check_deck_template.check()

    assert result.passed is True
    assert result.problems == ()
    assert result.theme_count == 2
    assert result.layout_count == 16


def test_checker_cli_accepts_repository_templates(capsys) -> None:
    code = check_deck_template.main([])

    output = capsys.readouterr().out
    assert code == 0
    assert "template deck v2: OK" in output
    assert "Template diperiksa: 2" in output


def test_checker_rejects_changed_template(tmp_path: Path, capsys) -> None:
    template_dir, spec_path = _copy_inputs(tmp_path)
    changed = template_dir / "template-indigo.pptx"
    changed.write_bytes(changed.read_bytes() + b"\0")

    result = check_deck_template.check(template_dir, spec_path)
    code = check_deck_template.main(["--template-dir", str(template_dir), "--spec", str(spec_path)])

    assert result.passed is False
    assert any("berubah" in problem for problem in result.problems)
    assert code == 1
    assert "template deck v2: GAGAL" in capsys.readouterr().out


def test_checker_rejects_missing_placeholder(tmp_path: Path) -> None:
    template_dir, spec_path = _copy_inputs(tmp_path)
    target = template_dir / "template-indigo.pptx"
    presentation = Presentation(str(target))
    shape = next(item for item in presentation.slides[2].shapes if item.name == "ph_points")
    shape.name = "ph_points_lama"
    presentation.save(str(target))

    result = check_deck_template.check(template_dir, spec_path)

    assert result.passed is False
    assert any("kehilangan placeholder 'ph_points'" in problem for problem in result.problems)


def test_checker_rejects_spec_area_not_matching_template(tmp_path: Path) -> None:
    _template_dir, spec_path = _copy_inputs(tmp_path)
    text = spec_path.read_text(encoding="utf-8")
    text = text.replace(
        "    areas:\n"
        "      - {name: kicker, x: 0.9, y: 0.55, width: 11.53, height: 0.24}\n"
        "      - {name: title, x: 0.9, y: 0.78, width: 11.53, height: 1.02}\n"
        "      - {name: lead, x: 0.9, y: 1.8, width: 11.53, height: 0.15, anchor: bottom}\n"
        "      - {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.02, surface: card}\n"
        "      - {name: note, x: 0.9, y: 6.18, width: 11.53, height: 0.68, surface: note}",
        "    areas:\n"
        "      - {name: kicker, x: 0.9, y: 0.55, width: 11.53, height: 0.24}\n"
        "      - {name: lead, x: 0.9, y: 1.8, width: 11.53, height: 0.15, anchor: bottom}\n"
        "      - {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.02, surface: card}\n"
        "      - {name: note, x: 0.9, y: 6.18, width: 11.53, height: 0.68, surface: note}",
    )
    spec_path.write_text(text, encoding="utf-8")

    result = check_deck_template.check(spec_path=spec_path)

    assert result.passed is False
    assert any("placeholder asing 'ph_title'" in problem for problem in result.problems)
