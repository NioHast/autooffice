"""Tes front matter seluruh contoh dan korpus paritas terhadap schema.

Setiap ``examples/*/document.md`` dan ``tools/parity/corpus/docs/*.md`` wajib
lolos :func:`validate_front_matter`. Kunci wajib yang hilang, misalnya
``titles.toc`` atau label caption, menggagalkan test dengan kode error schema.
"""

from pathlib import Path

import pytest

from autooffice.docx_next.config.schema import validate_front_matter
from autooffice.docx_next.document import read_document

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCUMENT_PATHS = tuple(
    sorted(
        (
            *REPO_ROOT.glob("examples/*/document.md"),
            *REPO_ROOT.glob("tools/parity/corpus/docs/*.md"),
        ),
        key=lambda path: path.as_posix(),
    )
)
TOC_DISABLED_DOCUMENTS = frozenset(
    {
        "examples/assignment-single/document.md",
        "tools/parity/corpus/docs/01-tabel-header-only.md",
        "tools/parity/corpus/docs/02-caption-prefix.md",
        "tools/parity/corpus/docs/03-dua-tabel-caption-atas.md",
        "tools/parity/corpus/docs/04-tanpa-heading-1.md",
        "tools/parity/corpus/docs/05-footnote-istilah-asing.md",
        "tools/parity/corpus/docs/06-persamaan-nomor-bab.md",
        "tools/parity/corpus/docs/07-lampiran.md",
    }
)


def _identifier(path: Path) -> str:
    """Nama test stabil berupa path relatif repo."""
    return path.relative_to(REPO_ROOT).as_posix()


def test_corpus_documents_are_discovered() -> None:
    assert len(DOCUMENT_PATHS) >= 10


@pytest.mark.parametrize("path", DOCUMENT_PATHS, ids=_identifier)
def test_front_matter_matches_schema(path: Path) -> None:
    document = read_document(path)
    config = validate_front_matter(document.front_matter)
    identifier = path.relative_to(REPO_ROOT).as_posix()

    assert config.titles.toc
    assert config.toc is (identifier not in TOC_DISABLED_DOCUMENTS)
