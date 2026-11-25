"""Kontrak template deck v2: 16 layout, placeholder wajib, dan kedua tema.

Kasus memeriksa spec template sebagai sumber kontrak sekaligus dua berkas PPTX
yang dikirim bersama paket. Pemeriksaan warna aksen judul memastikan template
tidak hanya memiliki placeholder yang benar, tetapi juga memakai token tema.
"""

import shutil
import tempfile
from collections.abc import Mapping
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

from pptx import Presentation
from ruamel.yaml import YAML

from autooffice.deck_next.config.schema import LAYOUT_RULES, MIN_ONE_OF
from autooffice.deck_next.contracts import Case, Contract, Invariant, expect_deck_error
from autooffice.deck_next.errors import DECK_TEMPLATE, DeckError
from autooffice.deck_next.template.contract import (
    LAYOUT_NAMES,
    THEME_NAMES,
    assert_template,
    check_template,
)
from autooffice.design.theme import resolve_theme

SPEC_RESOURCE = "data/template-spec.yaml"
TEMPLATE_RESOURCE = "data/templates"


def _resources() -> Traversable:
    """Akar package data deck v2."""
    return resources.files("autooffice.deck_next")


def _spec() -> dict[str, object]:
    """Baca spec template dari package data sebagai mapping."""
    path = _resources().joinpath(SPEC_RESOURCE)
    loader = YAML(typ="safe", pure=True)
    loaded = loader.load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise AssertionError("spec template bukan mapping")
    return loaded


def _layout_slot_ids(spec: Mapping[str, object], layout: str) -> tuple[str, ...]:
    """Kumpulkan ID slot satu layout sesuai urutan row."""
    layouts = spec.get("layouts")
    if not isinstance(layouts, Mapping):
        raise AssertionError("spec.layouts bukan mapping")
    raw_layout = layouts.get(layout)
    if not isinstance(raw_layout, Mapping):
        raise AssertionError(f"layout {layout!r} tidak ada di spec")
    rows = raw_layout.get("rows")
    if not isinstance(rows, list):
        raise AssertionError(f"layouts.{layout}.rows bukan array")
    slot_ids: list[str] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise AssertionError(f"layouts.{layout}.rows memuat row bukan mapping")
        slots = row.get("slots")
        if not isinstance(slots, list):
            raise AssertionError(f"layouts.{layout}.rows memuat slots bukan array")
        slot_ids.extend(str(item) for item in slots)
    return tuple(slot_ids)


def _required_slots(layout: str) -> tuple[str, ...]:
    """Nama slot wajib satu layout; quadran matrix dipecah heading dan text."""
    names: list[str] = []
    for rule in LAYOUT_RULES[layout]:
        if not rule.required:
            continue
        if rule.kind == "matrix":
            names.extend((f"{rule.name}_heading", f"{rule.name}_text"))
        else:
            names.append(rule.name)
    return tuple(names)


def _spec_has_sixteen_layouts() -> bool:
    """Spec memuat tepat 16 layout sesuai urutan kontrak."""
    layouts = _spec().get("layouts")
    return isinstance(layouts, Mapping) and tuple(layouts) == LAYOUT_NAMES


def _spec_has_required_slots() -> bool:
    """Setiap layout memuat slot wajib dan minimal satu slot pilihan."""
    spec = _spec()
    for layout in LAYOUT_NAMES:
        slot_ids = set(_layout_slot_ids(spec, layout))
        if not set(_required_slots(layout)).issubset(slot_ids):
            return False
        group = MIN_ONE_OF.get(layout)
        if group is not None and not slot_ids.intersection(group):
            return False
    return True


def _templates_pass_contract() -> bool:
    """Kedua template memenuhi kontrak template tanpa pelanggaran."""
    return all(check_template(theme).ok for theme in THEME_NAMES)


def _title_uses_accent() -> bool:
    """Setiap judul template memakai warna aksen tema masing-masing."""
    for theme in THEME_NAMES:
        accent = resolve_theme(theme).colors.accent.lstrip("#").upper()
        resource = _resources().joinpath(TEMPLATE_RESOURCE, f"template-{theme}.pptx")
        with resources.as_file(resource) as path:
            presentation = Presentation(str(path))
        for slide in presentation.slides:
            title = next(
                (shape for shape in slide.shapes if shape.name == "ph_title"),
                None,
            )
            if title is None:
                return False
            run = title.text_frame.paragraphs[0].runs[0]
            if str(run.font.color.rgb) != accent:
                return False
    return True


def _foreign_placeholder_is_rejected() -> None:
    """Placeholder asing pada salinan template ditolak kontrak."""
    with tempfile.TemporaryDirectory() as directory:
        source = _resources().joinpath(TEMPLATE_RESOURCE, "template-indigo.pptx")
        target = Path(directory) / "template-indigo.pptx"
        with resources.as_file(source) as path:
            shutil.copy2(path, target)
        presentation = Presentation(str(target))
        slide = presentation.slides[2]
        shape = next(item for item in slide.shapes if item.name == "ph_title")
        shape.name = "ph_asing"
        presentation.save(str(target))
        expect_deck_error(
            lambda: assert_template("indigo", path=target),
            DECK_TEMPLATE,
            path="templates.indigo",
            message="placeholder asing",
        )


def _unknown_slot_type_is_rejected() -> None:
    """Spec dengan tipe slot asing ditolak dengan path field yang tepat."""
    with tempfile.TemporaryDirectory() as directory:
        spec_path = Path(directory) / "spec.yaml"
        spec_path.write_text(
            "slots:\n  title: {type: gambar}\nlayouts: {}\n",
            encoding="utf-8",
        )
        expect_deck_error(
            lambda: check_template("indigo", spec_path=spec_path),
            DECK_TEMPLATE,
            path="slots.title.type",
            message="tidak dikenal",
        )


CONTRACT = Contract(
    lane="deck-v2",
    shared_lane=True,
    scope=(
        "src/autooffice/deck_next/data/template-spec.yaml",
        "src/autooffice/deck_next/data/templates/*.pptx",
        "src/autooffice/deck_next/template/contract.py",
        "tests/deck_next/test_template_contract.py",
    ),
    implemented=True,
    invariants=(
        Invariant("sixteen_layouts", lambda: len(LAYOUT_NAMES) == 16),
        Invariant("two_themes", lambda: THEME_NAMES == ("indigo", "hitam")),
    ),
    error_codes=(DECK_TEMPLATE,),
    budget_ms=5000,
    cases=(
        Case("DECK-TEMPLATE-01: spec memuat 16 layout", _spec_has_sixteen_layouts, True),
        Case(
            "DECK-TEMPLATE-02: placeholder wajib ada di spec",
            _spec_has_required_slots,
            True,
        ),
        Case(
            "DECK-TEMPLATE-03: kedua template lulus kontrak",
            _templates_pass_contract,
            True,
        ),
        Case(
            "DECK-TEMPLATE-04: shape asing ditolak",
            _foreign_placeholder_is_rejected,
            DeckError,
            DECK_TEMPLATE,
        ),
        Case(
            "DECK-TEMPLATE-05: judul memakai aksen kedua tema",
            _title_uses_accent,
            True,
        ),
        Case(
            "DECK-TEMPLATE-06: tipe slot asing ditolak",
            _unknown_slot_type_is_rejected,
            DeckError,
            DECK_TEMPLATE,
        ),
    ),
)
