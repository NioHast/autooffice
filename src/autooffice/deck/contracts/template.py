"""Kontrak template deck v2: layout area, placeholder, dan kedua tema.

Kasus memeriksa spec template sebagai sumber kontrak sekaligus dua berkas PPTX
yang dikirim bersama paket. Pemeriksaan warna aksen judul memastikan template
tidak hanya memiliki placeholder yang benar, tetapi juga memakai token tema.
"""

import shutil
import tempfile
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

from pptx import Presentation
from ruamel.yaml import YAML

from autooffice.deck.config.schema import layout_rules, min_one_groups
from autooffice.deck.contracts import Case, Contract, Invariant, expect_deck_error
from autooffice.deck.errors import DECK_TEMPLATE, DeckError
from autooffice.deck.template.contract import (
    LAYOUT_NAMES,
    THEME_NAMES,
    assert_template,
    check_template,
)
from autooffice.deck.template.spec import SLOT_KINDS, SpecError, default_spec, parse_spec
from autooffice.design.theme import resolve_theme

SPEC_RESOURCE = "data/template-spec.yaml"
TEMPLATE_RESOURCE = "data/templates"


def _resources() -> Traversable:
    """Akar package data deck v2."""
    return resources.files("autooffice.deck")


def _spec_text() -> str:
    """Teks spec template dari package data."""
    return _resources().joinpath(SPEC_RESOURCE).read_text(encoding="utf-8")


def _spec_mapping(text: str) -> dict[str, object]:
    """Baca spec sebagai mapping untuk mutasi kasus kontrak."""
    loader = YAML(typ="safe", pure=True)
    loaded = loader.load(text)
    if not isinstance(loaded, dict):
        raise AssertionError("spec template bukan mapping")
    return loaded


def _spec_has_contract_layouts() -> bool:
    """Spec memuat seluruh layout sesuai urutan kontrak."""
    spec = default_spec()
    return tuple(layout.layout_id for layout in spec.layouts) == LAYOUT_NAMES


def _spec_has_required_areas() -> bool:
    """Setiap layout memuat area wajib dan kelompok minimal satu."""
    spec = default_spec()
    rules = layout_rules(spec)
    groups = min_one_groups(spec)
    for layout in spec.layouts:
        names = {area.name for area in layout.areas}
        required = {rule.name for rule in rules[layout.layout_id] if rule.required}
        if not required.issubset(names):
            return False
        for group in groups[layout.layout_id]:
            if not names.intersection(group):
                return False
    return True


def _templates_pass_contract() -> bool:
    """Kedua template memenuhi kontrak template tanpa pelanggaran."""
    return all(check_template(theme).ok for theme in THEME_NAMES)


def _title_uses_ink() -> bool:
    """Setiap judul template memakai warna ink tema masing-masing."""
    for theme in THEME_NAMES:
        ink = resolve_theme(theme).colors.ink.lstrip("#").upper()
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
            if str(run.font.color.rgb) != ink:
                return False
    return True


def _write_spec(directory: str, text: str) -> Path:
    """Tulis spec sementara dan kembalikan path."""
    path = Path(directory) / "spec.yaml"
    path.write_text(text, encoding="utf-8")
    return path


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


def _unknown_slot_kind_is_rejected() -> None:
    """Spec dengan kind slot asing ditolak dengan pesan loader."""
    with tempfile.TemporaryDirectory() as directory:
        text = _spec_text().replace("title: {type: text,", "title: {type: gambar,")
        spec_path = _write_spec(directory, text)
        expect_deck_error(
            lambda: check_template("indigo", spec_path=spec_path),
            DECK_TEMPLATE,
            path="slots.title.type",
            message="tidak dikenal",
        )


def _overlapping_area_is_rejected() -> None:
    """Spec dengan dua area bertumpuk ditolak kontrak."""
    with tempfile.TemporaryDirectory() as directory:
        text = _spec_text().replace(
            "- {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.23, surface: card}",
            "- {name: points, x: 0.9, y: 0.78, width: 11.53, height: 4.23, surface: card}",
        )
        spec_path = _write_spec(directory, text)
        expect_deck_error(
            lambda: check_template("indigo", spec_path=spec_path),
            DECK_TEMPLATE,
            path="layouts.content.areas[2].name",
            message="bertumpuk",
        )


def _code_and_quote_kinds_are_accepted() -> bool:
    """Loader menerima slot baru berjenis code dan quote."""
    mapping = _spec_mapping(_spec_text())
    slots = mapping["slots"]
    if not isinstance(slots, dict):
        return False
    body = slots["body"]
    if not isinstance(body, dict):
        return False
    for kind in ("code", "quote"):
        body["type"] = kind
        try:
            parse_spec(mapping)
        except SpecError:
            return False
    return {"code", "quote"}.issubset(SLOT_KINDS)


def _layout_catalog_has_eighteen_layouts() -> bool:
    """Katalog kontrak memuat 18 layout unik."""
    return len(LAYOUT_NAMES) == 18


CONTRACT = Contract(
    lane="deck-v2",
    shared_lane=True,
    scope=(
        "src/autooffice/deck/data/template-spec.yaml",
        "src/autooffice/deck/data/templates/*.pptx",
        "src/autooffice/deck/template/contract.py",
        "src/autooffice/deck/template/spec.py",
        "tests/deck/test_template_contract.py",
    ),
    implemented=True,
    invariants=(
        Invariant("layout_catalog", _layout_catalog_has_eighteen_layouts),
        Invariant("two_themes", lambda: THEME_NAMES == ("indigo", "hitam")),
    ),
    error_codes=(DECK_TEMPLATE,),
    budget_ms=5000,
    cases=(
        Case("DECK-TEMPLATE-01: spec memuat seluruh layout", _spec_has_contract_layouts, True),
        Case(
            "DECK-TEMPLATE-02: area wajib ada di spec",
            _spec_has_required_areas,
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
            "DECK-TEMPLATE-05: judul memakai ink kedua tema",
            _title_uses_ink,
            True,
        ),
        Case(
            "DECK-TEMPLATE-06: kind slot asing ditolak",
            _unknown_slot_kind_is_rejected,
            DeckError,
            DECK_TEMPLATE,
        ),
        Case(
            "DECK-TEMPLATE-07: area bertumpuk ditolak",
            _overlapping_area_is_rejected,
            DeckError,
            DECK_TEMPLATE,
        ),
        Case(
            "DECK-TEMPLATE-08: kind code dan quote diterima",
            _code_and_quote_kinds_are_accepted,
            True,
        ),
    ),
)
