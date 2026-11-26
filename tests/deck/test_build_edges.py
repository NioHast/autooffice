"""Tes edge helper build deck: validasi payload, sumber, dan paket."""

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.deck.errors import DeckError
from autooffice.deck.model.ir import BlockIR, ChartIR, DeckIR, SeriesIR, SlideIR
from autooffice.deck.render import build


def _deck() -> DeckIR:
    return DeckIR(
        schema="autooffice.deck/v2",
        meta={"title": "Deck", "author": "Tim"},
        theme_name="indigo",
        slides=(SlideIR(slide_id="s01", layout="content", order=0, blocks=()),),
    )


def _chart() -> ChartIR:
    return ChartIR(
        kind="bar",
        title="Chart",
        alt="Alt",
        categories=("A",),
        series=(SeriesIR(name="S", values=(1.0,)),),
    )


def _zip_bytes(entries: dict[str, bytes], *, duplicate: str | None = None) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        if duplicate is not None:
            archive.writestr(duplicate, b"second")
    return stream.getvalue()


def test_build_result_aliases() -> None:
    result = build.BuildResult(
        output=Path("out.pptx"),
        manifest=Path("build.json"),
        theme="indigo",
        input_sha256="a" * 64,
        output_sha256="b" * 64,
        template_sha256="c" * 64,
        warnings=(),
        duration_ms=1,
        slide_count=1,
        work_dir=Path("work"),
    )

    assert result.output_path == Path("out.pptx")
    assert result.manifest_path == Path("build.json")
    assert result.artifacts_dir == Path("work")


def test_sha256_reports_unreadable_file(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="tidak dapat dibaca"):
        build._sha256(tmp_path / "missing.bin")


def test_payload_helpers_reject_wrong_types() -> None:
    with pytest.raises(DeckError, match="wajib berupa teks"):
        build._as_text(1, "x")
    with pytest.raises(DeckError, match="array teks"):
        build._as_text_tuple(1, "x")


def test_table_ir_rejects_missing_rows_and_bad_row() -> None:
    with pytest.raises(DeckError, match="rows wajib"):
        build._table_ir(BlockIR(slot="t", kind="table", payload={"columns": ["A"]}))
    with pytest.raises(DeckError, match="array teks"):
        build._table_ir(
            BlockIR(
                slot="t",
                kind="table",
                payload={"columns": ["A"], "rows": [1]},
            )
        )


def test_table_ir_accepts_emphasis_column() -> None:
    table = build._table_ir(
        BlockIR(
            slot="t",
            kind="table",
            payload={"columns": ["A"], "rows": [["x"]], "emphasis_column": 0},
        )
    )

    assert table.emphasis_column == 0


def test_diagram_source_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="keluar dari folder deck"):
        build._diagram_source(tmp_path, "../outside.puml")


def test_image_source_rejects_traversal_and_missing(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="keluar dari folder deck"):
        build._image_source(tmp_path, "../outside.png")
    with pytest.raises(DeckError, match="tidak ditemukan"):
        build._image_source(tmp_path, "missing.png")


def test_diagram_png_wraps_workspace_error(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.write_text("not a directory", encoding="utf-8")
    source = tmp_path / "flow.puml"
    source.write_text("@startuml\n@enduml\n", encoding="utf-8")
    context = build._RenderContext(
        source_dir=tmp_path,
        renderer=SimpleNamespace(render=lambda _path: b"png"),
        workspace=workspace,
    )

    with pytest.raises(DeckError, match="PNG diagram"):
        build._diagram_png("flow.puml", context)


def test_block_text_includes_optional_heading() -> None:
    assert (
        build._block_text(BlockIR(slot="t", kind="text", payload={"heading": "H", "text": "T"}))
        == "H\nT"
    )
    assert build._block_text(BlockIR(slot="t", kind="text", payload={"text": "T"})) == "T"


def test_fill_block_rejects_chart_without_data_and_unknown_kind(tmp_path: Path) -> None:
    context = build._RenderContext(
        source_dir=tmp_path,
        renderer=SimpleNamespace(),
        workspace=tmp_path,
    )
    binder = SimpleNamespace()

    with pytest.raises(DeckError, match="tidak memiliki data chart"):
        build._fill_block(binder, BlockIR(slot="c", kind="chart", payload={}), context)  # type: ignore[arg-type]
    with pytest.raises(DeckError, match="belum didukung"):
        build._fill_block(binder, BlockIR(slot="x", kind="unknown", payload={}), context)  # type: ignore[arg-type]


def test_fill_block_chart_with_legend_uses_binder(tmp_path: Path) -> None:
    calls: list[tuple[str, object]] = []
    binder = SimpleNamespace(
        fill_legend=lambda name, legend: calls.append((name, legend)),
        replace_chart=lambda name, chart: calls.append((name, chart)),
    )
    context = build._RenderContext(tmp_path, SimpleNamespace(), tmp_path)
    block = BlockIR(
        slot="chart1",
        kind="chart",
        payload={},
        chart=ChartIR(
            kind="bar",
            title="C",
            alt="A",
            categories=("A",),
            series=(SeriesIR(name="S", values=(1.0,)),),
            legend=("L",),
        ),
    )

    build._fill_block(binder, block, context)  # type: ignore[arg-type]

    assert calls[0] == ("ph_legend", ("L",))
    assert calls[1][0] == "ph_chart1"


def test_read_package_rejects_bad_and_incomplete_zip() -> None:
    with pytest.raises(DeckError, match="tidak valid"):
        build._read_package(b"not a zip")
    incomplete = _zip_bytes({"[Content_Types].xml": b"x"})
    with pytest.raises(DeckError, match="kehilangan part wajib"):
        build._read_package(incomplete)


def test_parse_core_rejects_invalid_xml() -> None:
    with pytest.raises(DeckError, match="bukan XML valid"):
        build._parse_core(b"<broken", "core")


def test_normalize_workbook_rejects_bad_zip() -> None:
    with pytest.raises(DeckError, match="tidak valid"):
        build._normalize_workbook(b"not a zip")


def test_write_manifest_reports_os_error(tmp_path: Path) -> None:
    target = tmp_path / "dir"
    target.mkdir()

    with pytest.raises(DeckError, match="manifest tidak dapat ditulis"):
        build._write_manifest(target, {"a": 1})


def test_normalize_package_rewrites_workbook_part() -> None:
    workbook = _zip_bytes({"docProps/core.xml": b"<coreProperties/>"})
    package = _zip_bytes(
        {
            "[Content_Types].xml": b"<Types/>",
            "ppt/presentation.xml": b"<p:presentation/>",
            "ppt/embeddings/book1.xlsx": workbook,
        }
    )

    normalized = build.normalize_package(package, title="T", author="A")

    assert b"ppt/embeddings/book1.xlsx" in normalized


def test_deck_helper_fixture_has_one_slide() -> None:
    assert len(_deck().slides) == 1
    assert _chart().alt == "Alt"
