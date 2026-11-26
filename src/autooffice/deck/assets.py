"""Deteksi dan validasi aset gambar/diagram deck v2.

IR deck v2 menyimpan sumber aset di ``BlockIR.payload["source"]`` untuk block
``image`` dan ``diagram``. Modul ini dipakai engine dan CLI agar validasi aset
memakai satu implementasi dan satu pesan error.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .errors import DECK_INPUT, DeckError
from .model.ir import DeckIR

_ASSET_KINDS = frozenset({"image", "diagram"})


@dataclass(frozen=True, slots=True)
class AssetReference:
    """Satu referensi aset relatif yang ditemukan pada block deck."""

    relative_path: str
    slide_id: str
    slot: str
    kind: str


@dataclass(frozen=True, slots=True)
class MissingAsset:
    """Satu aset deck yang tidak ada atau keluar dari direktori deck."""

    reference: AssetReference
    absolute_path: Path
    reason: str

    def format(self) -> str:
        """Format temuan aset dengan slide, slot, path relatif, dan absolut."""
        reference = self.reference
        return (
            f"slide '{reference.slide_id}', block '{reference.slot}' "
            f"({reference.kind}): {self.reason}: {reference.relative_path} "
            f"(resolved: {self.absolute_path})"
        )


def deck_asset_references(deck: DeckIR) -> tuple[AssetReference, ...]:
    """Kumpulkan referensi gambar dan diagram dalam urutan slide dan block."""
    references: list[AssetReference] = []
    for slide in deck.slides:
        for block in slide.blocks:
            if block.kind not in _ASSET_KINDS:
                continue
            source = block.payload.get("source")
            if not isinstance(source, str) or not source:
                continue
            references.append(
                AssetReference(
                    relative_path=source,
                    slide_id=slide.slide_id,
                    slot=block.slot,
                    kind=block.kind,
                )
            )
    return tuple(references)


def missing_deck_assets(deck: DeckIR, deck_root: Path) -> tuple[MissingAsset, ...]:
    """Validasi keberadaan setiap aset relatif terhadap direktori deck.

    Path yang tidak dapat di-resolve, hasil resolve di luar direktori deck, dan
    berkas yang tidak ada dilaporkan sebagai temuan. Symlink yang keluar dari
    direktori deck ikut tertangkap karena path di-resolve lebih dulu.
    """
    root = deck_root.resolve()
    missing: list[MissingAsset] = []
    for reference in deck_asset_references(deck):
        candidate = root / reference.relative_path
        try:
            resolved = candidate.resolve()
        except OSError, RuntimeError, ValueError:
            missing.append(
                MissingAsset(
                    reference=reference,
                    absolute_path=candidate.absolute(),
                    reason="path aset tidak dapat di-resolve",
                )
            )
            continue
        if not resolved.is_relative_to(root):
            missing.append(
                MissingAsset(
                    reference=reference,
                    absolute_path=resolved,
                    reason="path aset keluar dari direktori deck",
                )
            )
            continue
        if not resolved.is_file():
            missing.append(
                MissingAsset(
                    reference=reference,
                    absolute_path=resolved,
                    reason="aset tidak ditemukan",
                )
            )
    return tuple(missing)


def resolve_deck_asset(source: str | Path, deck_root: str | Path) -> Path:
    """Resolve aset relatif, pastikan berada di bawah deck, dan berupa berkas.

    Dipakai jalur gambar dan diagram agar containment serta keberadaan berkas
    tidak punya dua perilaku berbeda.
    """
    relative = str(source)
    root = Path(deck_root).resolve()
    candidate = root / Path(relative)
    try:
        resolved = candidate.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise DeckError(
            DECK_INPUT,
            f"path aset tidak dapat di-resolve: {error}",
            path=relative,
        ) from error
    if not resolved.is_relative_to(root):
        raise DeckError(DECK_INPUT, "sumber aset keluar dari folder deck", path=relative)
    if not resolved.is_file():
        raise DeckError(DECK_INPUT, "berkas aset tidak ditemukan", path=relative)
    return resolved


def format_missing_assets(missing: Sequence[MissingAsset]) -> str:
    """Gabungkan temuan aset menjadi satu pesan yang menyebut slide dan block."""
    return "; ".join(item.format() for item in missing)


def deck_asset_error(source: str | Path, missing: Sequence[MissingAsset]) -> DeckError:
    """Bangun error domain ``DECK-INPUT`` untuk aset deck yang tidak valid."""
    return DeckError(
        DECK_INPUT,
        f"aset deck tidak valid: {format_missing_assets(missing)}",
        path=str(source),
    )


def require_deck_assets(deck: DeckIR, source: str | Path) -> None:
    """Gagalkan build sebelum menulis output bila ada aset yang tidak valid."""
    deck_path = Path(source)
    missing = missing_deck_assets(deck, deck_path.parent)
    if missing:
        raise deck_asset_error(deck_path, missing)


__all__ = [
    "AssetReference",
    "MissingAsset",
    "deck_asset_error",
    "deck_asset_references",
    "format_missing_assets",
    "missing_deck_assets",
    "require_deck_assets",
    "resolve_deck_asset",
]
