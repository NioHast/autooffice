#!/usr/bin/env python3
"""Pemeriksa spec dan kedua template PPTX deck v2 tanpa pytest.

Checker memverifikasi bahwa spec memuat 16 layout dengan slot wajib, manifest
hash cocok dengan byte template, kedua template memenuhi kontrak placeholder,
dan setiap judul memakai warna aksen temanya. Dua berkas template dan manifest
diperiksa langsung dari package data.

Pemakaian:
    python tools/quality/check_deck_template.py
    python tools/quality/check_deck_template.py --template-dir PATH --spec PATH

Kode keluar 0 bila bersih dan 1 bila ada pelanggaran. Skrip tidak mengakses
jaringan dan hanya membaca berkas.
"""

import argparse
import hashlib
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pptx import Presentation
from pptx.presentation import Presentation as PresentationType
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from autooffice.deck_next.config.schema import LAYOUT_RULES, MIN_ONE_OF
from autooffice.deck_next.template.contract import (
    LAYOUT_NAMES,
    THEME_NAMES,
    check_template,
)
from autooffice.design.theme import resolve_theme

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "src" / "autooffice" / "deck_next" / "data"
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


def _load_spec(path: Path) -> tuple[dict[str, object] | None, str | None]:
    """Baca spec YAML dan kembalikan payload atau pesan error."""
    loader = YAML(typ="safe", pure=True)
    loader.allow_duplicate_keys = False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        return None, f"spec tidak dapat dibaca: {path}: {error}"
    try:
        loaded = loader.load(text)
    except YAMLError as error:
        return None, f"spec bukan YAML valid: {path}: {error}"
    if not isinstance(loaded, dict):
        return None, f"spec bukan mapping: {path}"
    return loaded, None


def _layout_slot_ids(raw_layout: object, layout: str) -> tuple[str, ...]:
    """Kumpulkan ID slot satu layout dari row spec."""
    if not isinstance(raw_layout, Mapping):
        raise ValueError(f"layouts.{layout} wajib mapping")
    rows = raw_layout.get("rows")
    if not isinstance(rows, list):
        raise ValueError(f"layouts.{layout}.rows wajib array")
    slot_ids: list[str] = []
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f"layouts.{layout}.rows[{index}] wajib mapping")
        slots = row.get("slots")
        if not isinstance(slots, list):
            raise ValueError(f"layouts.{layout}.rows[{index}].slots wajib array")
        slot_ids.extend(str(item) for item in slots)
    return tuple(slot_ids)


def _required_slot_types(layout: str) -> dict[str, str]:
    """Tipe slot wajib satu layout; quadran matrix dipecah heading dan text."""
    result: dict[str, str] = {}
    for rule in LAYOUT_RULES[layout]:
        if not rule.required:
            continue
        if rule.kind == "matrix":
            result[f"{rule.name}_heading"] = "text"
            result[f"{rule.name}_text"] = "text"
        elif rule.kind in {"point", "step"}:
            result[rule.name] = "text"
        else:
            result[rule.name] = rule.kind
    return result


def _spec_problems(spec: Mapping[str, object]) -> list[str]:
    """Periksa layout, slot wajib, tipe slot, dan grup minimal satu."""
    problems: list[str] = []
    raw_layouts = spec.get("layouts")
    raw_slots = spec.get("slots")
    if not isinstance(raw_layouts, Mapping):
        return ["spec.layouts wajib mapping"]
    if tuple(raw_layouts) != LAYOUT_NAMES:
        problems.append("spec.layouts wajib memuat 16 layout sesuai urutan kontrak")
    if not isinstance(raw_slots, Mapping):
        return [*problems, "spec.slots wajib mapping"]
    for layout in LAYOUT_NAMES:
        try:
            slot_ids = _layout_slot_ids(raw_layouts.get(layout), layout)
        except ValueError as error:
            problems.append(str(error))
            continue
        if len(slot_ids) != len(set(slot_ids)):
            problems.append(f"layouts.{layout} menempatkan slot duplikat")
        for slot_id, expected in _required_slot_types(layout).items():
            if slot_id not in slot_ids:
                problems.append(f"layouts.{layout} kehilangan slot wajib {slot_id!r}")
                continue
            raw_slot = raw_slots.get(slot_id)
            actual = raw_slot.get("type") if isinstance(raw_slot, Mapping) else None
            if actual != expected:
                problems.append(
                    f"slots.{slot_id}.type {actual!r} tidak sesuai kontrak {expected!r}"
                )
        group = MIN_ONE_OF.get(layout)
        if group is not None and not set(slot_ids).intersection(group):
            problems.append(f"layouts.{layout} wajib memuat minimal satu dari {group}")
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
) -> list[str]:
    """Pastikan placeholder wajib setiap layout ada pada template."""
    problems: list[str] = []
    for index, slide in enumerate(presentation.slides):
        if index >= len(LAYOUT_NAMES):
            problems.append(f"template-{theme}.pptx memiliki slide berlebih")
            break
        names = {shape.name for shape in slide.shapes}
        for slot_id, kind in _required_slot_types(LAYOUT_NAMES[index]).items():
            if kind == "metric":
                expected = (f"ph_{slot_id}_value", f"ph_{slot_id}_label")
            else:
                expected = (f"ph_{slot_id}",)
            for name in expected:
                if name not in names:
                    problems.append(
                        f"template-{theme}.pptx slide {index} kehilangan placeholder {name!r}"
                    )
        group = MIN_ONE_OF.get(LAYOUT_NAMES[index])
        if group is not None:
            candidates = {
                name
                for slot_id in group
                for name in (f"ph_{slot_id}_value", f"ph_{slot_id}", f"ph_{slot_id}_label")
            }
            if not names.intersection(candidates):
                problems.append(
                    f"template-{theme}.pptx slide {index} kehilangan grup placeholder {group}"
                )
    return problems


def _title_accent_problems(presentation: PresentationType, theme: str) -> list[str]:
    """Pastikan setiap judul memakai warna aksen tema."""
    accent = resolve_theme(theme).colors.accent.lstrip("#").upper()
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
        if actual != accent:
            problems.append(
                f"template-{theme}.pptx slide {index} judul berwarna {actual}, "
                f"diharapkan aksen {accent}"
            )
    return problems


def _theme_problems(theme: str, template_dir: Path, spec_path: Path) -> list[str]:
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
        problems.append(f"template-{theme}.pptx tidak memakai 16 layout kontrak")
    presentation = _presentation(template_dir, theme)
    if presentation is None:
        return [*problems, f"template-{theme}.pptx tidak dapat dibuka"]
    if len(presentation.slides) != len(LAYOUT_NAMES):
        problems.append(
            f"template-{theme}.pptx memuat {len(presentation.slides)} slide, "
            f"diharapkan {len(LAYOUT_NAMES)}"
        )
    problems.extend(_placeholder_problems(presentation, theme))
    problems.extend(_title_accent_problems(presentation, theme))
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
        problems.extend(_theme_problems(theme, templates, spec_file))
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
