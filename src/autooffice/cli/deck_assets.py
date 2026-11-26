"""Deteksi aset gambar dan diagram pada IR deck v2 untuk perintah CLI.

IR deck v2 menyimpan sumber aset di ``BlockIR.payload["source"]`` untuk block
``image`` dan ``diagram``. Helper di modul ini hanya membaca IR; renderer tetap
menjadi satu-satunya pihak yang membuka dan menyalin berkas aset.
"""

from dataclasses import dataclass
from pathlib import Path

from autooffice.deck.model.ir import DeckIR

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
        except OSError, RuntimeError:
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


def format_missing_assets(missing: tuple[MissingAsset, ...]) -> str:
    """Gabungkan temuan aset menjadi satu pesan yang menyebut slide dan block."""
    return "; ".join(item.format() for item in missing)


__all__ = [
    "AssetReference",
    "MissingAsset",
    "deck_asset_references",
    "format_missing_assets",
    "missing_deck_assets",
]
