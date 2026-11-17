"""Benchmark manual indeks marker DOCX; slow dan tidak masuk suite default."""

import math
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.package.package import (
    CONTENT_TYPES_PART,
    DOCUMENT_PART,
    PACKAGE_RELS_PART,
    REL_TYPE_OFFICE_DOCUMENT,
    DocumentPackage,
)
from autooffice.docx.stages import toc as toc_module
from autooffice.docx.stages.lists import _toc_list_anchors

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
RELS_CONTENT_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
DOCUMENT_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
SIZES = (50, 100, 200, 400)
SAMPLES = 5
SLOW_EXPONENT_LIMIT = 1.2
SLOW_200_SECONDS = 0.5
REQUESTS = (
    ("tables", "DAFTAR TABEL"),
    ("figures", "DAFTAR GAMBAR"),
    ("equations", "DAFTAR PERSAMAAN"),
    ("appendices", "DAFTAR LAMPIRAN"),
)


def _paragraph(text: str) -> str:
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def _write_package(path: Path, body: str) -> Path:
    document = (
        f'<w:document xmlns:w="{W_NS}"><w:body>{body}<w:sectPr/></w:body></w:document>'
    ).encode()
    content_types = (
        f'<Types xmlns="{CT_NS}">'
        f'<Default Extension="rels" ContentType="{RELS_CONTENT_TYPE}"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/{DOCUMENT_PART}" ContentType="{DOCUMENT_CONTENT_TYPE}"/>'
        "</Types>"
    ).encode()
    package_rels = (
        f'<Relationships xmlns="{REL_NS}">'
        f'<Relationship Id="rId1" Type="{REL_TYPE_OFFICE_DOCUMENT}" '
        f'Target="{DOCUMENT_PART}"/>'
        "</Relationships>"
    ).encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(CONTENT_TYPES_PART, content_types)
        archive.writestr(PACKAGE_RELS_PART, package_rels)
        archive.writestr(DOCUMENT_PART, document)
    return path


def _markdown(size: int, markers: tuple[str, ...]) -> str:
    return (
        "\n\n".join(markers)
        + "\n\n"
        + "\n\n".join(f"Blok markdown {index} tidak ada di DOCX." for index in range(size))
        + "\n"
    )


LIST_MARKERS = (
    "<!-- daftar-tabel -->",
    "<!-- daftar-gambar -->",
    "<!-- daftar-persamaan -->",
    "<!-- daftar-lampiran -->",
)


def _measure(tmp_path: Path, prefix: str, size: int, call) -> float:
    body = "".join(_paragraph(f"Teks dokumen {index} tidak cocok") for index in range(size))
    package = DocumentPackage.load(_write_package(tmp_path / f"{prefix}-{size}.docx", body))
    samples: list[float] = []
    for _ in range(SAMPLES):
        started = time.perf_counter()
        result = call(package)
        samples.append(time.perf_counter() - started)
        assert result is None or all(value is None for value in result.values())
    return min(samples)


def _assert_subquadratic(timings: dict[int, float]) -> None:
    exponent = math.log(timings[400] / timings[50]) / math.log(8)
    assert exponent < SLOW_EXPONENT_LIMIT
    assert timings[200] < SLOW_200_SECONDS


@pytest.mark.slow
def test_list_marker_anchor_lookup_scales_linearly(tmp_path: Path) -> None:
    """Lookup empat marker lists harus subkuadratik pada 50/100/200/400 pasangan.

    Benchmark manual; suite default menjaga indeks sekali-bangun lewat
    ``tests/docx/test_lists.py::test_list_marker_anchors_build_index_once``.
    """

    def call(package, size: int):
        ctx = SimpleNamespace(document=SimpleNamespace(body=_markdown(size, LIST_MARKERS)))
        return _toc_list_anchors(package, ctx, REQUESTS)

    timings = {
        size: _measure(
            tmp_path,
            "lists",
            size,
            lambda package, size=size: call(package, size),
        )
        for size in SIZES
    }

    _assert_subquadratic(timings)


@pytest.mark.slow
def test_toc_marker_anchor_lookup_scales_linearly(tmp_path: Path) -> None:
    """Lookup marker daftar-isi harus subkuadratik pada 50/100/200/400 pasangan.

    Benchmark manual; suite default menjaga indeks paragraf sekali lewat
    ``tests/docx/test_toc.py::test_marker_anchor_builds_paragraph_index_once``.
    """

    def call(package, size: int):
        markdown = _markdown(size, ("<!-- daftar-isi -->",))
        marker = toc_module.DocumentMarker(name="daftar-isi", line=1)
        return toc_module.marker_anchor(package, marker, markdown)

    timings = {
        size: _measure(
            tmp_path,
            "toc",
            size,
            lambda package, size=size: call(package, size),
        )
        for size in SIZES
    }

    _assert_subquadratic(timings)
