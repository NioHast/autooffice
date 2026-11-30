#!/usr/bin/env python3
"""Pemeriksa spec dan kedua template PPTX deck v2 tanpa pytest.

Checker memverifikasi bahwa spec memuat seluruh layout grid/frame area, manifest hash
cocok dengan byte template, kedua template memenuhi kontrak placeholder dan
rect area, serta setiap judul memakai warna ink temanya. Dua berkas template
dan manifest diperiksa langsung dari package data.

Pemakaian:
    python tools/quality/check_deck_template.py
    python tools/quality/check_deck_template.py --template-dir PATH --spec PATH

Kode keluar 0 bila bersih dan 1 bila ada pelanggaran. Skrip tidak mengakses
jaringan dan hanya membaca berkas.
"""

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

from pptx import Presentation
from pptx.presentation import Presentation as PresentationType

from autooffice.deck.template.contract import (
    LAYOUT_NAMES,
    THEME_NAMES,
    check_template,
)
from autooffice.deck.template.spec import (
    CARD_TEXT_ROLES_BY_LAYOUT,
    Spec,
    SpecError,
    list_placeholder_names,
    load_spec,
    toc_group_placeholder_names,
)
from autooffice.design.theme import resolve_theme

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "src" / "autooffice" / "deck" / "data"
TEMPLATE_DIR = DATA_DIR / "templates"
SPEC_PATH = DATA_DIR / "template-spec.yaml"
HASH_FILE = "templates.sha256"


@dataclass(frozen=True)
class Result:
    """Ringkasan pemeriksaan template dan spec."""

    theme_count: int = 0
    layout_count: int = 0
    problems: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        """True bila tidak ada pelanggaran."""
        return not self.problems


def _default_paths() -> tuple[Path, Path]:
    """Path template dan spec di dalam repo."""
    return TEMPLATE_DIR, SPEC_PATH


def _load_spec(path: Path) -> tuple[Spec | None, str | None]:
    """Baca spec dan kembalikan payload atau pesan error."""
    try:
        return load_spec(path), None
    except SpecError as error:
        return None, f"spec tidak valid: {error}"


def _expected_placeholders(spec: Spec, layout_id: str) -> tuple[str, ...]:
    """Daftar placeholder satu layout dari area dan kind slot."""
    result: list[str] = []
    for area in spec.layout(layout_id).areas:
        slot = spec.slots[area.name]
        if slot.kind == "metric":
            result.extend((f"ph_{area.name}_value", f"ph_{area.name}_label"))
        elif slot.kind == "matrix":
            result.extend((f"ph_{area.name}_heading", f"ph_{area.name}_text"))
        elif slot.kind == "card":
            roles = CARD_TEXT_ROLES_BY_LAYOUT[layout_id]
            result.extend(f"ph_{area.name}_{role}" for role in roles)
        elif slot.kind == "toc_group":
            result.extend(toc_group_placeholder_names(area.name))
        elif slot.kind == "list_items":
            result.extend(list_placeholder_names())
        else:
            result.append(f"ph_{area.name}")
    return tuple(result)


def _spec_problems(spec: Spec) -> list[str]:
    """Periksa jumlah dan urutan layout yang diturunkan dari spec."""
    problems: list[str] = []
    if len(spec.layouts) != len(LAYOUT_NAMES):
        problems.append(
            f"spec.layouts memuat {len(spec.layouts)} layout, wajib {len(LAYOUT_NAMES)}"
        )
    names = tuple(layout.layout_id for layout in spec.layouts)
    if names != LAYOUT_NAMES:
        problems.append(
            f"spec.layouts wajib memuat {len(LAYOUT_NAMES)} layout sesuai urutan kontrak"
        )
    return problems


def _manifest_problems(template_dir: Path) -> list[str]:
    """Periksa manifest hash dan kecocokan byte kedua template."""
    path = template_dir / HASH_FILE
    expected = {f"template-{theme}.pptx" for theme in THEME_NAMES}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        return [f"{HASH_FILE} tidak dapat dibaca: {error}"]
    entries: dict[str, str] = {}
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        fields = stripped.split()
        if len(fields) != 2:
            problems.append(f"{HASH_FILE}:{number} wajib memuat hash dan nama berkas")
            continue
        digest, name = fields
        name = name.removeprefix("*")
        if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
            problems.append(f"{HASH_FILE}:{number} memuat hash SHA-256 tidak valid")
            continue
        if name in entries:
            problems.append(f"{HASH_FILE}:{number} menduplikasi berkas {name}")
            continue
        entries[name] = digest
    for name in sorted(expected - set(entries)):
        problems.append(f"{HASH_FILE} tidak memuat {name}")
    for name in sorted(set(entries) - expected):
        problems.append(f"{HASH_FILE} memuat berkas tak dikenal {name}")
    for name in sorted(expected & set(entries)):
        try:
            data = (template_dir / name).read_bytes()
        except OSError as error:
            problems.append(f"{name} tidak dapat dibaca: {error}")
            continue
        actual = hashlib.sha256(data).hexdigest()
        if actual != entries[name]:
            problems.append(f"{name} berubah: hash {actual} != {entries[name]}")
    return problems


def _presentation(template_dir: Path, theme: str) -> PresentationType | None:
    """Buka satu template atau kembalikan None bila gagal."""
    try:
        return Presentation(str(template_dir / f"template-{theme}.pptx"))
    except Exception:  # noqa: BLE001
        return None


def _placeholder_problems(
    presentation: PresentationType,
    theme: str,
    spec: Spec,
) -> list[str]:
    """Pastikan setiap slide memuat tepat placeholder area layout-nya."""
    problems: list[str] = []
    layouts = tuple(layout.layout_id for layout in spec.layouts)
    for index, slide in enumerate(presentation.slides):
        if index >= len(layouts):
            problems.append(f"template-{theme}.pptx memiliki slide berlebih")
            break
        expected = set(_expected_placeholders(spec, layouts[index]))
        names = {shape.name for shape in slide.shapes if shape.name.startswith("ph_")}
        for name in sorted(expected - names):
            problems.append(f"template-{theme}.pptx slide {index} kehilangan placeholder {name!r}")
        for name in sorted(names - expected):
            problems.append(
                f"template-{theme}.pptx slide {index} memuat placeholder asing {name!r}"
            )
    return problems


def _title_color_problems(presentation: PresentationType, theme: str) -> list[str]:
    """Pastikan setiap judul memakai warna ink tema, bukan aksen."""
    ink = resolve_theme(theme).colors.ink.lstrip("#").upper()
    problems: list[str] = []
    for index, slide in enumerate(presentation.slides):
        title = next((shape for shape in slide.shapes if shape.name == "ph_title"), None)
        if title is None:
            problems.append(f"template-{theme}.pptx slide {index} tidak memiliki ph_title")
            continue
        runs = title.text_frame.paragraphs[0].runs
        if not runs:
            problems.append(f"template-{theme}.pptx slide {index} judul tanpa run teks")
            continue
        actual = str(runs[0].font.color.rgb)
        if actual != ink:
            problems.append(
                f"template-{theme}.pptx slide {index} judul berwarna {actual}, diharapkan ink {ink}"
            )
    return problems


def _theme_problems(
    theme: str,
    template_dir: Path,
    spec_path: Path,
    spec: Spec,
) -> list[str]:
    """Periksa satu template terhadap spec, placeholder, dan aksen judul."""
    problems: list[str] = []
    try:
        report = check_template(
            theme,
            path=template_dir / f"template-{theme}.pptx",
            spec_path=spec_path,
        )
    except Exception as error:  # noqa: BLE001
        return [f"template-{theme}.pptx tidak dapat diperiksa: {error}"]
    problems.extend(f"template-{theme}.pptx: {item}" for item in report.violations)
    if tuple(report.layouts) != LAYOUT_NAMES:
        problems.append(f"template-{theme}.pptx tidak memakai {len(LAYOUT_NAMES)} layout kontrak")
    presentation = _presentation(template_dir, theme)
    if presentation is None:
        return [*problems, f"template-{theme}.pptx tidak dapat dibuka"]
    if len(presentation.slides) != len(LAYOUT_NAMES):
        problems.append(
            f"template-{theme}.pptx memuat {len(presentation.slides)} slide, "
            f"diharapkan {len(LAYOUT_NAMES)}"
        )
    problems.extend(_placeholder_problems(presentation, theme, spec))
    problems.extend(_title_color_problems(presentation, theme))
    return problems


def check(
    template_dir: Path | None = None,
    spec_path: Path | None = None,
) -> Result:
    """Periksa spec, manifest, dan kedua template; kembalikan temuan."""
    default_templates, default_spec = _default_paths()
    templates = template_dir or default_templates
    spec_file = spec_path or default_spec
    spec, error = _load_spec(spec_file)
    if spec is None:
        return Result(problems=(error or "spec tidak dapat dibaca",))
    problems = _spec_problems(spec)
    problems.extend(_manifest_problems(templates))
    for theme in THEME_NAMES:
        problems.extend(_theme_problems(theme, templates, spec_file, spec))
    return Result(
        theme_count=len(THEME_NAMES),
        layout_count=len(LAYOUT_NAMES),
        problems=tuple(problems),
    )


def main(argv: list[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0 atau 1."""
    parser = argparse.ArgumentParser(
        prog="check_deck_template.py",
        description="Periksa spec dan kedua template PPTX deck v2.",
    )
    parser.add_argument("--template-dir", type=Path, default=None, help="direktori template")
    parser.add_argument("--spec", type=Path, default=None, help="path spec template")
    args = parser.parse_args(argv)
    result = check(args.template_dir, args.spec)
    status = "OK" if result.passed else "GAGAL"
    print(f"template deck v2: {status}")
    print(f"Template diperiksa: {result.theme_count}")
    print(f"Layout diperiksa: {result.layout_count}")
    print(f"Pelanggaran: {len(result.problems)}")
    for problem in sorted(result.problems):
        print(f"- {problem}")
    return 0 if result.passed else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
