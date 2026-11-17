"""Tes unit stage ``style_reference`` dan helper ``docx/styles.py``."""

import hashlib
import shutil
import zipfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from ruamel.yaml import YAML

from autooffice.docx.config import Format, load_format
from autooffice.docx.package import DocumentPackage
from autooffice.docx.package.styles import (
    StyleContractError,
    StyleError,
    apply_page_layout,
    build_style_patch,
    ensure_character_style,
    patch_style,
    verify_style_contract,
)
from autooffice.docx.package.xml import RPR_ORDER
from autooffice.docx.pipeline import ArtifactStore, Workspace
from autooffice.docx.stages.lists import verify_list_entry_style
from autooffice.docx.stages.style_reference import (
    BAKED_STYLE_IDS,
    TERM_STYLES,
    StyleReferenceStage,
    build_reference_docx,
    style_specs_for_format,
    verify_reference_docx,
)
from autooffice.docx.stages.toc import tab_position, verify_toc_styles

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_xml(docx_path: Path, member: str) -> ElementTree.Element:
    with zipfile.ZipFile(docx_path) as archive:
        return ElementTree.fromstring(archive.read(member))


def style_ids(styles_root: ElementTree.Element) -> list[str]:
    return [style.get(f"{W}styleId", "") for style in styles_root.findall(f"{W}style")]


def get_style(styles_root: ElementTree.Element, style_id: str) -> ElementTree.Element:
    for style in styles_root.findall(f"{W}style"):
        if style.get(f"{W}styleId") == style_id:
            return style
    raise AssertionError(f"style '{style_id}' tidak ditemukan")


def child(parent: ElementTree.Element, tag: str) -> ElementTree.Element:
    element = parent.find(f"{W}{tag}")
    assert element is not None, f"w:{tag} tidak ditemukan"
    return element


def val(parent: ElementTree.Element, tag: str) -> str:
    value = child(parent, tag).get(f"{W}val")
    assert value is not None, f"w:{tag} tidak punya w:val"
    return value


def on_off(parent: ElementTree.Element, tag: str) -> bool:
    element = parent.find(f"{W}{tag}")
    assert element is not None, f"w:{tag} tidak ditemukan"
    value = element.get(f"{W}val")
    return value is None or value.casefold() not in {"0", "false", "off"}


def assert_font(style: ElementTree.Element, family: str) -> None:
    rfonts = child(style.find(f"{W}rPr"), "rFonts")  # type: ignore[arg-type]
    assert rfonts.get(f"{W}ascii") == family
    assert rfonts.get(f"{W}hAnsi") == family
    assert rfonts.get(f"{W}cs") == family


def assert_size(style: ElementTree.Element, half_points: int) -> None:
    rpr = style.find(f"{W}rPr")
    assert rpr is not None
    assert int(val(rpr, "sz")) == half_points
    assert int(val(rpr, "szCs")) == half_points


def assert_spacing(
    style: ElementTree.Element,
    *,
    before: int,
    after: int,
    line: int,
) -> None:
    ppr = style.find(f"{W}pPr")
    assert ppr is not None
    spacing = child(ppr, "spacing")
    assert int(spacing.get(f"{W}before", "-1")) == before
    assert int(spacing.get(f"{W}after", "-1")) == after
    assert int(spacing.get(f"{W}line", "-1")) == line
    assert spacing.get(f"{W}lineRule") == "auto"


def assert_indent(style: ElementTree.Element, *, first_line: int) -> None:
    ppr = style.find(f"{W}pPr")
    assert ppr is not None
    ind = child(ppr, "ind")
    assert set(ind.attrib) == {f"{W}left", f"{W}right", f"{W}firstLine"}
    assert int(ind.get(f"{W}left", "-1")) == 0
    assert int(ind.get(f"{W}right", "-1")) == 0
    assert int(ind.get(f"{W}firstLine", "-1")) == first_line


@pytest.fixture(scope="module")
def undip_format() -> Format:
    return load_format("undip-msi")


def make_reference(tmp_path: Path, format_spec: Format) -> tuple[Path, Path]:
    source = Path(format_spec.assets.reference_docx)
    output = tmp_path / ".laporan-build" / "reference.docx"
    build_reference_docx(source, output, format_spec)
    return source, output


def mutated_source(
    tmp_path: Path,
    format_spec: Format,
    mutate: Callable[[ElementTree.Element], None],
) -> Path:
    package = DocumentPackage.load(Path(format_spec.assets.reference_docx))
    mutate(package.xml("word/styles.xml"))
    source = tmp_path / "source.docx"
    package.save(source)
    return source


def custom_body_format(
    tmp_path: Path,
    format_spec: Format,
    *,
    color: str,
    first_line_indent: str,
) -> Format:
    """Muat format dari format.yaml salinan dengan nilai body berbeda."""

    root = tmp_path / "data"
    target = root / "formats" / "undip-msi"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(format_spec.path, target)
    format_yaml = target / "format.yaml"
    yaml = YAML()
    data = yaml.load(format_yaml)
    data["font"]["body"]["color"] = color
    data["font"]["body"]["first_line_indent"] = first_line_indent
    with format_yaml.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(data, handle)
    return load_format("undip-msi", root=root)


def test_reference_source_unchanged(tmp_path: Path, undip_format: Format) -> None:
    source = Path(undip_format.assets.reference_docx)
    before = hashlib.sha256(source.read_bytes()).hexdigest()

    _, output = make_reference(tmp_path, undip_format)

    assert output != source
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before


def test_normal_tnr_12_spacing_15(tmp_path: Path, undip_format: Format) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    normal = get_style(styles, "Normal")
    assert_font(normal, "Times New Roman")
    assert_size(normal, 24)
    assert_spacing(normal, before=0, after=0, line=360)
    assert child(normal.find(f"{W}pPr"), "jc").get(f"{W}val") == "both"
    assert int(child(normal.find(f"{W}pPr"), "ind").get(f"{W}firstLine", "-1")) == 709


def test_heading_tnr_12_and_margin(tmp_path: Path, undip_format: Format) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    for style_id, alignment in (("Heading1", "center"), ("Heading2", "both")):
        heading = get_style(styles, style_id)
        assert_font(heading, "Times New Roman")
        assert_size(heading, 24)
        assert on_off(heading.find(f"{W}rPr"), "b") is True
        assert_spacing(heading, before=0, after=0, line=360)
        assert child(heading.find(f"{W}pPr"), "jc").get(f"{W}val") == alignment

    document = read_xml(output, "word/document.xml")
    page_margin = document.find(f".//{W}pgMar")
    assert page_margin is not None
    assert page_margin.get(f"{W}top") == "2268"
    assert page_margin.get(f"{W}right") == "1701"
    assert page_margin.get(f"{W}bottom") == "1701"
    assert page_margin.get(f"{W}left") == "2268"


def test_apply_page_layout_uses_canonical_map_and_landscape(
    undip_format: Format,
) -> None:
    package = DocumentPackage.load(Path(undip_format.assets.reference_docx))

    apply_page_layout(
        package,
        size="Letter",
        orientation="landscape",
        margins={"top": 2268, "right": 1701, "bottom": 1701, "left": 2268},
        header=720,
        footer=720,
        gutter=0,
    )

    page_sizes = package.xml("word/document.xml").findall(f".//{W}pgSz")
    assert page_sizes
    assert {element.get(f"{W}w") for element in page_sizes} == {"15840"}
    assert {element.get(f"{W}h") for element in page_sizes} == {"12240"}
    assert {element.get(f"{W}orient") for element in page_sizes} == {"landscape"}


@pytest.mark.parametrize(
    ("size", "orientation", "key"),
    [
        ("A5", "portrait", "page.size"),
        ("LETTER", "portrait", "page.size"),
        ("A4", "diagonal", "page.orientation"),
    ],
)
def test_apply_page_layout_rejects_invalid_input(
    undip_format: Format,
    size: str,
    orientation: str,
    key: str,
) -> None:
    package = DocumentPackage.load(Path(undip_format.assets.reference_docx))

    with pytest.raises(StyleError) as excinfo:
        apply_page_layout(
            package,
            size=size,
            orientation=orientation,
            margins={"top": 2268, "right": 1701, "bottom": 1701, "left": 2268},
            header=720,
            footer=720,
            gutter=0,
        )

    assert excinfo.value.code == "STYLE-PAGE"
    assert excinfo.value.key == key


def test_caption_10pt(tmp_path: Path, undip_format: Format) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    image = get_style(styles, "ImageCaption")
    assert_font(image, "Times New Roman")
    assert_size(image, 20)
    assert on_off(image.find(f"{W}rPr"), "b") is False
    assert on_off(image.find(f"{W}rPr"), "i") is False
    assert child(image.find(f"{W}pPr"), "jc").get(f"{W}val") == "center"
    assert_spacing(image, before=0, after=0, line=240)

    table = get_style(styles, "TableCaption")
    assert_font(table, "Times New Roman")
    assert_size(table, 20)
    assert child(table.find(f"{W}pPr"), "jc").get(f"{W}val") == "left"
    assert_spacing(table, before=0, after=0, line=240)
    assert table.find(f"{W}pPr/{W}keepNext") is not None


def test_abstract_10pt_spacing_10_and_indent(tmp_path: Path, undip_format: Format) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    body = get_style(styles, "AbstractBody")
    assert_font(body, "Times New Roman")
    assert_size(body, 20)
    assert_spacing(body, before=0, after=0, line=240)
    body_ppr = body.find(f"{W}pPr")
    assert body_ppr is not None
    assert child(body_ppr, "jc").get(f"{W}val") == "both"
    assert_indent(body, first_line=709)

    keywords = get_style(styles, "AbstractKeywords")
    assert_font(keywords, "Times New Roman")
    assert_size(keywords, 20)
    assert_spacing(keywords, before=0, after=0, line=240)
    keywords_ppr = keywords.find(f"{W}pPr")
    assert keywords_ppr is not None
    assert child(keywords_ppr, "jc").get(f"{W}val") == "both"
    assert_indent(keywords, first_line=0)


def test_custom_abstract_color_and_indent_come_from_reference(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    """Nilai warna/indent abstrak milik reference, bukan config body."""

    def change_abstract_properties(root: ElementTree.Element) -> None:
        body = get_style(root, "AbstractBody")
        body_rpr = body.find(f"{W}rPr")
        assert body_rpr is not None
        child(body_rpr, "color").set(f"{W}val", "112233")
        body_ppr = body.find(f"{W}pPr")
        assert body_ppr is not None
        child(body_ppr, "ind").set(f"{W}firstLine", "425")

        keywords = get_style(root, "AbstractKeywords")
        keywords_rpr = keywords.find(f"{W}rPr")
        assert keywords_rpr is not None
        child(keywords_rpr, "color").set(f"{W}val", "445566")
        keywords_ppr = keywords.find(f"{W}pPr")
        assert keywords_ppr is not None
        child(keywords_ppr, "ind").set(f"{W}firstLine", "284")

    source = mutated_source(tmp_path, undip_format, change_abstract_properties)
    custom_format = custom_body_format(
        tmp_path,
        undip_format,
        color="AABBCC",
        first_line_indent="1cm",
    )
    output = tmp_path / "derived-custom-abstract.docx"

    build_reference_docx(source, output, custom_format)
    verify_reference_docx(output, custom_format)

    styles = read_xml(output, "word/styles.xml")
    normal = get_style(styles, "Normal")
    normal_rpr = normal.find(f"{W}rPr")
    assert normal_rpr is not None
    assert child(normal_rpr, "color").get(f"{W}val") == "AABBCC"
    normal_ppr = normal.find(f"{W}pPr")
    assert normal_ppr is not None
    assert child(normal_ppr, "ind").get(f"{W}firstLine") == "567"

    body = get_style(styles, "AbstractBody")
    body_rpr = body.find(f"{W}rPr")
    assert body_rpr is not None
    assert child(body_rpr, "color").get(f"{W}val") == "112233"
    body_ppr = body.find(f"{W}pPr")
    assert body_ppr is not None
    assert child(body_ppr, "ind").get(f"{W}firstLine") == "425"

    keywords = get_style(styles, "AbstractKeywords")
    keywords_rpr = keywords.find(f"{W}rPr")
    assert keywords_rpr is not None
    assert child(keywords_rpr, "color").get(f"{W}val") == "445566"
    keywords_ppr = keywords.find(f"{W}pPr")
    assert keywords_ppr is not None
    assert child(keywords_ppr, "ind").get(f"{W}firstLine") == "284"


@pytest.mark.parametrize("property_tag", ["sz", "spacing", "jc"])
def test_baked_abstract_contract_rejects_mutated_contract_properties(
    tmp_path: Path,
    undip_format: Format,
    property_tag: str,
) -> None:
    """Kontrak style abstrak yang tersisa harus tetap memiliki gigi."""

    def mutate(root: ElementTree.Element) -> None:
        body = get_style(root, "AbstractBody")
        ppr = body.find(f"{W}pPr")
        assert ppr is not None
        rpr = body.find(f"{W}rPr")
        assert rpr is not None
        if property_tag == "sz":
            child(rpr, "sz").set(f"{W}val", "24")
        elif property_tag == "spacing":
            child(ppr, "spacing").set(f"{W}line", "360")
        else:
            child(ppr, "jc").set(f"{W}val", "left")

    source = mutated_source(tmp_path, undip_format, mutate)
    output = tmp_path / "derived-invalid-abstract.docx"

    with pytest.raises(StyleContractError, match="AbstractBody") as caught:
        build_reference_docx(source, output, undip_format)

    assert caught.value.code == "STYLE-CONTRACT"
    assert not output.exists()


def test_abstract_english_styles(tmp_path: Path, undip_format: Format) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    body_en = get_style(styles, "AbstractBodyEn")
    assert child(body_en, "name").get(f"{W}val") == "AbstractBodyEn"
    assert child(body_en, "basedOn").get(f"{W}val") == "AbstractBody"
    body_en_rpr = body_en.find(f"{W}rPr")
    assert body_en_rpr is not None
    assert on_off(body_en_rpr, "i") is True
    assert on_off(body_en_rpr, "iCs") is True
    assert child(body_en_rpr, "lang").get(f"{W}val") == "en-US"
    assert body_en.find(f"{W}pPr") is None

    keyword_text = get_style(styles, "AbstractKeywordText")
    assert child(keyword_text, "name").get(f"{W}val") == "AbstractKeywordText"
    assert keyword_text.get(f"{W}type") == "character"
    assert child(keyword_text, "basedOn").get(f"{W}val") == "DefaultParagraphFont"
    keyword_rpr = keyword_text.find(f"{W}rPr")
    assert keyword_rpr is not None
    assert on_off(keyword_rpr, "i") is True
    assert on_off(keyword_rpr, "iCs") is True


def test_abstract_english_italic_config_matches_baked_reference(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    disabled = replace(
        undip_format,
        abstract=replace(undip_format.abstract, english_italic=False),
    )

    def straighten(root: ElementTree.Element) -> None:
        rpr = get_style(root, "AbstractBodyEn").find(f"{W}rPr")
        assert rpr is not None
        for tag in ("i", "iCs"):
            element = rpr.find(f"{W}{tag}")
            assert element is not None
            element.set(f"{W}val", "0")

    source = mutated_source(tmp_path, undip_format, straighten)
    output = tmp_path / "derived.docx"

    build_reference_docx(source, output, disabled)
    styles = read_xml(output, "word/styles.xml")

    body_en = get_style(styles, "AbstractBodyEn")
    body_en_rpr = body_en.find(f"{W}rPr")
    assert body_en_rpr is not None
    assert on_off(body_en_rpr, "i") is False
    assert on_off(body_en_rpr, "iCs") is False
    assert child(body_en_rpr, "lang").get(f"{W}val") == "en-US"


def test_abstract_english_italic_mismatch_fails_closed(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    disabled = replace(
        undip_format,
        abstract=replace(undip_format.abstract, english_italic=False),
    )
    output = tmp_path / "derived.docx"

    with pytest.raises(StyleContractError, match="AbstractBodyEn") as caught:
        build_reference_docx(Path(disabled.assets.reference_docx), output, disabled)

    assert caught.value.code == "STYLE-CONTRACT"
    assert not output.exists()


def test_abstract_english_styles_are_baked_not_generated(undip_format: Format) -> None:
    base = style_ids(read_xml(Path(undip_format.assets.reference_docx), "word/styles.xml"))

    assert {"AbstractBodyEn", "AbstractKeywordText"} <= set(base)

    specs = style_specs_for_format(undip_format)
    assert "AbstractBodyEn" not in specs
    assert "AbstractKeywordText" not in specs


def test_all_cover_styles_centered_and_without_indent(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    _, output = make_reference(tmp_path, undip_format)
    styles = read_xml(output, "word/styles.xml")

    cover_styles = (
        "CoverTitle",
        "CoverSubtitle",
        "CoverCourse",
        "CoverLecturer",
        "CoverName",
        "CoverLine",
        "CoverInstitution",
        "CoverImage",
    )
    for style_id in cover_styles:
        style = get_style(styles, style_id)
        ppr = style.find(f"{W}pPr")
        assert ppr is not None, style_id
        assert child(ppr, "jc").get(f"{W}val") == "center", style_id
        assert_indent(style, first_line=0)

    title = get_style(styles, "CoverTitle")
    assert on_off(title.find(f"{W}rPr"), "b") is True


def test_required_styles_preserved_and_terms_added(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    source, output = make_reference(tmp_path, undip_format)
    base = style_ids(read_xml(source, "word/styles.xml"))
    derived = style_ids(read_xml(output, "word/styles.xml"))

    assert len(derived) == len(set(derived))
    assert set(base) <= set(derived)
    assert "IstilahAsing" in derived
    assert "IstilahReview" in derived
    assert {"AbstractBodyEn", "AbstractKeywordText"} <= set(derived)

    styles = read_xml(output, "word/styles.xml")
    foreign = get_style(styles, "IstilahAsing")
    assert foreign.get(f"{W}type") == "character"
    assert child(foreign.find(f"{W}rPr"), "i") is not None
    assert child(foreign.find(f"{W}rPr"), "lang").get(f"{W}val") == "en-US"


def test_all_baked_styles_preserved_in_derived(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    _, output = make_reference(tmp_path, undip_format)

    derived = set(style_ids(read_xml(output, "word/styles.xml")))

    assert derived >= BAKED_STYLE_IDS


def test_baked_toc_and_list_styles_match_derived_geometry(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    _, output = make_reference(tmp_path, undip_format)
    package = DocumentPackage.load(output)
    position = tab_position(package)

    verify_toc_styles(package, tab_pos=position)
    verify_list_entry_style(package, tab_pos=position)

    styles = read_xml(output, "word/styles.xml")
    for style_id in ("TOC1", "TOC2", "TOC3", "TableofFigures"):
        rpr = child(get_style(styles, style_id), "rPr")
        names = [item.tag.rsplit("}", 1)[-1] for item in rpr if isinstance(item.tag, str)]
        indices = [RPR_ORDER.index(name) for name in names]
        assert indices == sorted(indices), style_id


@pytest.mark.parametrize("style_id", sorted(BAKED_STYLE_IDS))
def test_build_reference_fails_when_baked_style_missing(
    tmp_path: Path,
    undip_format: Format,
    style_id: str,
) -> None:
    def remove_style(root: ElementTree.Element) -> None:
        root.remove(get_style(root, style_id))  # type: ignore[arg-type]

    source = mutated_source(tmp_path, undip_format, remove_style)
    output = tmp_path / "derived.docx"

    with pytest.raises(StyleError, match=style_id) as caught:
        build_reference_docx(source, output, undip_format)

    assert caught.value.code == "STYLE-MISSING"
    assert not output.exists()


@pytest.mark.parametrize("spec", TERM_STYLES, ids=lambda spec: spec.style_id)
def test_build_reference_verifies_term_style_values(
    tmp_path: Path,
    undip_format: Format,
    spec,
) -> None:
    def drop_first_rpr_child(root: ElementTree.Element) -> None:
        rpr = get_style(root, spec.style_id).find(f"{W}rPr")
        assert rpr is not None
        rpr.remove(rpr[0])

    source = mutated_source(tmp_path, undip_format, drop_first_rpr_child)
    output = tmp_path / "derived.docx"

    with pytest.raises(StyleContractError, match=spec.style_id) as caught:
        build_reference_docx(source, output, undip_format)

    assert caught.value.code == "STYLE-CONTRACT"


def test_reference_deterministic(tmp_path: Path, undip_format: Format) -> None:
    source = Path(undip_format.assets.reference_docx)
    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"

    build_reference_docx(source, first, undip_format)
    build_reference_docx(source, second, undip_format)

    assert first.read_bytes() == second.read_bytes()


def test_build_reference_rejects_overwriting_source(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    source = tmp_path / "reference.docx"
    source.write_bytes(Path(undip_format.assets.reference_docx).read_bytes())
    before = source.read_bytes()

    with pytest.raises(StyleError):
        build_reference_docx(source, source, undip_format)

    assert source.read_bytes() == before


def test_build_reference_fails_closed_when_paths_cannot_be_resolved(
    tmp_path: Path,
    undip_format: Format,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "reference.docx"
    source.write_bytes(Path(undip_format.assets.reference_docx).read_bytes())
    output = tmp_path / "derived.docx"
    original_resolve = Path.resolve

    def broken_resolve(self: Path, *args: object, **kwargs: object) -> Path:
        if self in {source, output}:
            raise OSError("akses path ditolak")
        return original_resolve(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "resolve", broken_resolve)

    with pytest.raises(StyleError) as caught:
        build_reference_docx(source, output, undip_format)

    assert caught.value.code == "STYLE-SOURCE-OVERWRITE"
    assert not output.exists()


def test_stage_style_reference_writes_to_workspace(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    source = Path(undip_format.assets.reference_docx)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    workspace = Workspace(root=tmp_path / ".laporan-build", keep=True)
    ctx = SimpleNamespace(
        format=undip_format,
        workspace=workspace,
        artifacts=ArtifactStore(),
        reference_docx=None,
    )

    result = StyleReferenceStage().run(ctx)

    assert result.status == "ok"
    assert result.changed is True
    assert ctx.reference_docx == workspace.path("reference.docx")
    assert ctx.reference_docx.is_file()
    assert result.artifacts == (ctx.reference_docx,)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before

    second = StyleReferenceStage().run(ctx)
    assert second.changed is False


def test_main_dev_cli_does_not_overwrite_source(tmp_path: Path) -> None:
    from autooffice.docx.stages.style_reference import main

    source = Path(load_format("undip-msi").assets.reference_docx)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "reference.docx"

    assert main(["--format", "undip-msi", "--out", str(output)]) == 0

    assert output.is_file()
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before


def test_build_style_patch_split_and_can_be_unpacked() -> None:
    ppr, rpr, ppr_drops, rpr_drops = build_style_patch(
        {
            "space_before": 0,
            "space_after": 0,
            "line_spacing": 360,
            "first_line_indent": 709,
            "alignment": "both",
            "keep_next": True,
            "outline_level": 0,
            "font_family": "Times New Roman",
            "font_size": 24,
            "bold": True,
            "color": "000000",
            "shading": "none",
        }
    )

    tags_ppr = {tag for tag, _ in ppr}
    tags_rpr = {tag for tag, _ in rpr}
    assert {"spacing", "ind", "jc", "keepNext", "outlineLvl"} <= tags_ppr
    assert {"rFonts", "b", "bCs", "sz", "szCs", "color"} <= tags_rpr
    assert ppr_drops == ("shd",)
    assert rpr_drops == ("shd",)


def test_docx_styles_patch_and_verify(
    tmp_path: Path,
    undip_format: Format,
) -> None:
    _, output = make_reference(tmp_path, undip_format)
    package = DocumentPackage.load(output)
    original = package.part("word/styles.xml")

    expected = style_specs_for_format(undip_format)
    verify_style_contract(package, expected)

    patch_style(
        package,
        "Normal",
        rpr=[("color", {"val": "112233"})],
    )
    assert package.part("word/styles.xml") != original

    added = ensure_character_style(
        package,
        "IstilahBaru",
        "Istilah Baru",
        rpr_xml="<w:i/>",
    )
    assert added is True
    assert (
        ensure_character_style(
            package,
            "IstilahBaru",
            "Istilah Baru",
            rpr_xml="<w:i/>",
        )
        is False
    )
