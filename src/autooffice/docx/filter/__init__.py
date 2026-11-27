"""Registry transformasi AST filter Pandoc.

Registry memakai urutan tetap :data:`TRANSFORMS`: caption, style sel tabel,
daftar isi, persamaan, daftar tabel/gambar/persamaan/lampiran, istilah, lalu
front matter.
Persamaan berjalan sebelum daftar agar field ``TC`` daftar persamaan memakai
nomor literal yang sudah ditulis filter persamaan. Setiap transformasi
mengimplementasikan :class:`Transform` dan menerima dokumen JSON Pandoc tanpa
menyentuh filesystem.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from . import captions, equations, frontmatter, lists, tables, terms, toc

__all__ = [
    "REGISTRY",
    "TRANSFORMS",
    "FunctionTransform",
    "Transform",
    "run_transforms",
]

type JsonDocument = dict[str, Any]
type Context = Mapping[str, object]


class Transform(Protocol):
    """Satu transformasi AST dengan nama stabil dan operasi ``apply``."""

    name: str

    def apply(self, document: JsonDocument, context: Context) -> JsonDocument:
        """Terapkan transformasi dan kembalikan dokumen hasil."""


@dataclass(frozen=True)
class FunctionTransform:
    """Adapter fungsi murni menjadi :class:`Transform` bernama."""

    name: str
    function: Callable[[JsonDocument, Context], JsonDocument]

    def apply(self, document: JsonDocument, context: Context) -> JsonDocument:
        """Panggil fungsi transformasi dengan dokumen dan konteks."""
        return self.function(document, context)


TRANSFORMS: tuple[FunctionTransform, ...] = (
    FunctionTransform("captions", captions.apply),
    FunctionTransform("tables", tables.apply),
    FunctionTransform("toc", toc.apply),
    FunctionTransform("equations", equations.apply),
    FunctionTransform("lists", lists.apply),
    FunctionTransform("terms", terms.apply),
    FunctionTransform("frontmatter", frontmatter.apply),
)

REGISTRY: tuple[FunctionTransform, ...] = TRANSFORMS


def run_transforms(
    document: JsonDocument,
    context: Context | None = None,
    transforms: Sequence[Transform] | None = None,
) -> JsonDocument:
    """Jalankan transformasi berurutan dan kembalikan dokumen akhir."""
    active_context: Context = {} if context is None else context
    result = document
    for transform in TRANSFORMS if transforms is None else transforms:
        result = transform.apply(result, active_context)
    return result
