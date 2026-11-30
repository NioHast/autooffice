"""Tes validasi aset deck v2 bersama dan perilaku CLI check/build/dry-run."""

import struct
import zlib
from pathlib import Path

import pytest

from autooffice.cli.main import main
from autooffice.deck.assets import (
    AssetReference,
    deck_asset_references,
    format_missing_assets,
    missing_deck_assets,
)
from autooffice.deck.model.ir import BlockIR, DeckIR, SlideIR


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    """Bentuk satu chunk PNG lengkap dengan CRC."""
    checksum = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)


PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n"
    + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    + _png_chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff"))
    + _png_chunk(b"IEND", b"")
)

IMAGE_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Deck Aset
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: image-full
    kicker: KONTEKS
    title: Foto Kegiatan
    image1:
      source: assets/foto.png
      alt: Foto kegiatan tim
"""


def _deck(*blocks: BlockIR) -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Uji"},
        theme_name="indigo",
        slides=(
            SlideIR(
                slide_id="s04",
                layout="content",
                order=4,
                blocks=blocks,
            ),
        ),
    )


def _write_deck(root: Path, text: str, name: str = "deck.yaml") -> Path:
    source = root / name
    source.write_text(text, encoding="utf-8")
    return source


def test_deck_asset_references_reads_image_sources() -> None:
    deck = _deck(
        BlockIR(slot="image1", kind="image", payload={"source": "assets/hero.png"}),
        BlockIR(slot="chart1", kind="chart", payload={"source": "assets/abaikan.png"}),
        BlockIR(slot="title", kind="text", payload={"text": "Judul"}),
    )

    assert deck_asset_references(deck) == (
        AssetReference(
            relative_path="assets/hero.png",
            slide_id="s04",
            slot="image1",
            kind="image",
        ),
    )


def test_deck_asset_references_skip_non_string_sources() -> None:
    deck = _deck(
        BlockIR(slot="image1", kind="image", payload={"source": 7}),
        BlockIR(slot="image2", kind="image", payload={"source": ""}),
        BlockIR(slot="image3", kind="image", payload={}),
    )

    assert deck_asset_references(deck) == ()


@pytest.mark.parametrize(
    ("relative_path", "reason"),
    [
        ("../escape.png", "path aset keluar dari direktori deck"),
        ("/absolute.png", "path aset keluar dari direktori deck"),
    ],
)
def test_missing_deck_assets_rejects_paths_outside_deck(
    tmp_path: Path,
    relative_path: str,
    reason: str,
) -> None:
    deck = _deck(BlockIR(slot="image1", kind="image", payload={"source": relative_path}))

    missing = missing_deck_assets(deck, tmp_path)

    assert len(missing) == 1
    assert missing[0].reason == reason
    assert missing[0].reference.relative_path == relative_path


def test_missing_deck_assets_reports_unresolvable_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    deck = _deck(BlockIR(slot="image1", kind="image", payload={"source": "boom.png"}))
    real_resolve = Path.resolve

    def resolve(self: Path, *args: object, **kwargs: object) -> Path:
        if self.name == "boom.png":
            raise OSError("tidak dapat resolve")
        return real_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)

    missing = missing_deck_assets(deck, tmp_path)

    assert len(missing) == 1
    assert missing[0].reason == "path aset tidak dapat di-resolve"
    assert missing[0].absolute_path == (tmp_path / "boom.png").absolute()


def test_format_missing_assets_joins_findings(tmp_path: Path) -> None:
    deck = _deck(
        BlockIR(slot="image1", kind="image", payload={"source": "assets/a.png"}),
        BlockIR(slot="image2", kind="image", payload={"source": "assets/b.png"}),
    )

    message = format_missing_assets(missing_deck_assets(deck, tmp_path))

    assert "assets/a.png" in message
    assert "assets/b.png" in message
    assert message.count(";") == 1


def test_check_reports_missing_image_asset(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, IMAGE_DECK)

    assert main(["check", str(source)]) == 1

    error = capsys.readouterr().err
    assert error.startswith("[ERROR] DECK-INPUT: ")
    assert "slide 's01'" in error
    assert "image1" in error
    assert "assets/foto.png" in error
    assert str((tmp_path / "assets" / "foto.png").resolve()) in error


def test_check_accepts_present_image_asset(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "foto.png").write_bytes(PNG_1X1)
    source = _write_deck(tmp_path, IMAGE_DECK)

    assert main(["check", str(source)]) == 0
    assert "[OK]" in capsys.readouterr().out


def test_build_stops_before_output_when_asset_missing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, IMAGE_DECK)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "pptx", "--out", str(out)]) == 1

    error = capsys.readouterr().err
    assert "DECK-INPUT" in error
    assert "assets/foto.png" in error
    assert not out.exists()


def test_dry_run_reports_missing_asset_without_writing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, IMAGE_DECK)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "pptx", "--out", str(out), "--dry-run"]) == 1

    error = capsys.readouterr().err
    assert error.startswith("[ERROR] DECK-INPUT: ")
    assert "assets/foto.png" in error
    assert not out.exists()


def test_asset_error_message_same_for_check_dry_run_and_build(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _write_deck(tmp_path, IMAGE_DECK)
    out = tmp_path / "out"

    assert main(["check", str(source)]) == 1
    check_error = capsys.readouterr().err.strip()
    assert main(["build", str(source), "--target", "pptx", "--out", str(out), "--dry-run"]) == 1
    dry_run_error = capsys.readouterr().err.strip()
    assert main(["build", str(source), "--target", "pptx", "--out", str(out)]) == 1
    build_error = capsys.readouterr().err.strip()

    assert check_error.startswith("[ERROR] DECK-INPUT: ")
    assert check_error == dry_run_error == build_error
    assert not out.exists()
