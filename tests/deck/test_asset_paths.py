"""Tes normalisasi path aset deck lintas platform."""

import textwrap
from pathlib import Path

import pytest
from PIL import Image

import autooffice.deck.render.build as build_module
from autooffice.deck import load_deck
from autooffice.deck.assets import missing_deck_assets
from autooffice.deck.errors import DECK_INPUT, DECK_SCHEMA, DeckError
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR
from autooffice.deck.render.build import build_deck
from autooffice.deck.slides.build_slides import SlidesClients, SlidesOptions, build_slides


def _deck_text(source: str) -> str:
    """Deck image-full dengan satu sumber aset yang dikutip literal."""
    return textwrap.dedent(
        f"""\
        schema: autooffice.deck/v2
        meta:
          title: Deck Aset
          author: Penulis
        theme:
          name: indigo
        slides:
          - id: s01
            layout: image-full
            kicker: KONTEKS
            title: Gambar
            image1: {{source: '{source}', alt: Foto}}
        """
    )


def _write_deck(root: Path, source: str) -> Path:
    """Tulis deck dan aset nyata untuk satu bentuk path sumber."""
    assets = root / "assets"
    assets.mkdir(parents=True)
    Image.new("RGB", (64, 64), "white").save(assets / "foto.png", format="PNG")
    deck = root / "deck.yaml"
    deck.write_text(_deck_text(source), encoding="utf-8")
    return deck


def _sources(deck_path: Path) -> list[object]:
    """Kumpulkan payload source dari IR hasil load."""
    deck = load_deck(deck_path)
    return [
        block.payload.get("source")
        for slide in deck.slides
        for block in slide.blocks
        if "source" in block.payload
    ]


@pytest.mark.parametrize("source", ["assets/foto.png", r"assets\foto.png"])
def test_schema_normalizes_asset_source_to_forward_slash(
    tmp_path: Path,
    source: str,
) -> None:
    deck_path = _write_deck(tmp_path, source)

    assert _sources(deck_path) == ["assets/foto.png"]


def test_backslash_and_slash_sources_produce_same_reference(tmp_path: Path) -> None:
    slash = _write_deck(tmp_path / "slash", "assets/foto.png")
    backslash = _write_deck(tmp_path / "backslash", r"assets\foto.png")

    assert _sources(slash) == _sources(backslash) == ["assets/foto.png"]


@pytest.mark.parametrize("source", ["assets/foto.png", r"assets\foto.png"])
def test_build_and_check_find_real_asset_in_both_separator_forms(
    tmp_path: Path,
    source: str,
) -> None:
    deck_path = _write_deck(tmp_path, source)
    output = tmp_path / "out" / "deck.pptx"

    result = build_deck(deck_path, output)

    assert result.warnings == ()
    assert output.is_file()
    assert missing_deck_assets(load_deck(deck_path), deck_path.parent) == ()


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (r"..\foto.png", "'..'"),
        (r".\..\x.png", "'..'"),
        ("../foto.png", "'..'"),
        (r"C:\foto.png", "path relatif"),
        ("C:/foto.png", "path relatif"),
        (r"\\server\share\x.png", "path relatif"),
        (r"\foto.png", "path relatif"),
        ("/foto.png", "path relatif"),
        ("//[x]/foto.png", "path relatif"),
        ("//server/share/x.png", "path relatif"),
        ("http://[x/foto.png", "path relatif"),
    ],
)
def test_asset_source_rejects_traversal_and_absolute_paths(
    tmp_path: Path,
    source: str,
    message: str,
) -> None:
    deck_path = _write_deck(tmp_path, source)

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].image1.source"
    assert message in caught.value.message


class _UnusedClient:
    """Client yang tidak boleh dipanggil saat validasi aset sudah gagal."""


def test_build_deck_rejects_missing_asset_before_creating_output(tmp_path: Path) -> None:
    deck_path = _write_deck(tmp_path, "assets/hilang.png")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(deck_path, output)

    error = caught.value
    assert error.code == DECK_INPUT
    assert error.path == str(deck_path)
    assert "slide 's01', block 'image1' (image)" in error.message
    assert "aset tidak ditemukan" in error.message
    assert "assets/hilang.png" in error.message
    assert not output.parent.exists()


def test_build_slides_rejects_missing_asset_without_creating_workspace(tmp_path: Path) -> None:
    deck_path = _write_deck(tmp_path, "assets/hilang.png")
    output = tmp_path / "out"
    clients = SlidesClients(
        drive=_UnusedClient(),
        slides=_UnusedClient(),
        sheets=_UnusedClient(),
    )

    with pytest.raises(DeckError) as caught:
        build_slides(deck_path, output, SlidesOptions(clients=clients))

    assert caught.value.code == DECK_INPUT
    assert "slide 's01', block 'image1' (image)" in caught.value.message
    assert not output.exists()
    assert not (tmp_path / ".autooffice").exists()


@pytest.mark.parametrize("escape", [r"\0", r"\x01", r"\x1f", r"\x7f"])
def test_asset_source_rejects_control_characters(tmp_path: Path, escape: str) -> None:
    deck_path = tmp_path / "deck.yaml"
    deck_path.write_text(
        _deck_text("assets/foto.png").replace(
            "'assets/foto.png'",
            f'"assets/foto{escape}.png"',
        ),
        encoding="utf-8",
    )

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].image1.source"
    assert "karakter kontrol" in caught.value.message


def _deck_with_source(source: str) -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck", "author": "Penulis"},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s01",
                layout="content",
                order=0,
                blocks=(
                    BlockIR(
                        slot="image1",
                        kind="image",
                        payload={"source": source, "alt": "Foto"},
                    ),
                ),
            ),
        ),
    )


def test_missing_deck_assets_wraps_resolve_value_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_resolve = Path.resolve

    def resolve_with_value_error(self: Path, *args: object, **kwargs: object) -> Path:
        if self.name == "foto.png":
            raise ValueError("embedded null byte")
        return original_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve_with_value_error)
    missing = missing_deck_assets(_deck_with_source("assets/foto.png"), tmp_path)

    assert len(missing) == 1
    assert missing[0].reason == "path aset tidak dapat di-resolve"


def test_image_source_rejects_traversal_and_missing(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="keluar dari folder deck"):
        build_module._image_source(tmp_path, "../outside.png")
    with pytest.raises(DeckError, match="tidak ditemukan"):
        build_module._image_source(tmp_path, "missing.png")


def test_diagram_slot_source_is_normalized_to_image(tmp_path: Path) -> None:
    deck_path = tmp_path / "deck.yaml"
    deck_path.write_text(
        r"""schema: autooffice.deck/v2
meta:
  title: Deck Diagram
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: diagram
    kicker: KONTEKS
    title: Diagram
    diagram1: {source: 'assets\alur.png', alt: Diagram alur}
""",
        encoding="utf-8",
    )

    assert _sources(deck_path) == ["assets/alur.png"]


def test_build_deck_rejects_corrupt_image_before_creating_output(tmp_path: Path) -> None:
    deck_path = _write_deck(tmp_path, "assets/rusak.png")
    (tmp_path / "assets" / "rusak.png").write_bytes(b"bukan png")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(deck_path, output)

    error = caught.value
    assert error.code == DECK_INPUT
    assert error.path == str(deck_path)
    assert "slide 's01', block 'image1' (image)" in error.message
    assert "signature PNG tidak valid" in error.message
    assert "assets/rusak.png" in error.message
    assert not output.parent.exists()


def test_build_deck_rejects_image_outside_deck_before_creating_output(tmp_path: Path) -> None:
    root = tmp_path / "deck"
    root.mkdir()
    deck_path = _write_deck(root, "assets/foto.png")
    outside = tmp_path / "luar.png"
    Image.new("RGB", (64, 64), "white").save(outside, format="PNG")
    link = root / "assets" / "foto.png"
    link.unlink()
    try:
        link.symlink_to(outside)
    except OSError as error:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink tidak tersedia: {error}")
    output = tmp_path / "out" / "deck.pptx"

    with pytest.raises(DeckError) as caught:
        build_deck(deck_path, output)

    error = caught.value
    assert error.code == DECK_INPUT
    assert error.path == str(deck_path)
    assert "slide 's01', block 'image1' (image)" in error.message
    assert "path aset keluar dari direktori deck" in error.message
    assert not output.parent.exists()
