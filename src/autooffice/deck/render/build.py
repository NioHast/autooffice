"""Bangun deck v2 menjadi PPTX native yang deterministik."""

import hashlib
import io
import json
import os
import shutil
import tempfile
import time
import zipfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from lxml import etree

from ..assets import require_deck_assets
from ..config.loader import load_deck
from ..copy import Diagnostic, check_copy, has_errors, load_copy_config_for_deck
from ..copy.config import copy_config_path
from ..errors import DECK_INPUT, DECK_OUTPUT, DECK_TEMPLATE, DECK_UNSUPPORTED, DeckError
from ..math.omml import PandocOmml
from ..math.package import inject_math
from ..math.plan import math_shapes
from ..media.plantuml import PlantUmlRenderer
from ..model.ir import BlockIR, DeckIR
from ..template.contract import DATA_PACKAGE, TEMPLATE_RESOURCE_DIR, assert_template
from ..transcript import load_transcript, write_transcript_copy
from ..transcript.parser import transcript_path as transcript_source_path
from ..verify.output import verify_output
from .binder import AsposeBinder, TableFit, TableIR

BUILD_SCHEMA = "autooffice.deck-build/v1"
MANIFEST_NAME = "build.json"
FIXED_ZIP_TIME = (2000, 1, 1, 0, 0, 0)
FIXED_CORE_TIME = "2000-01-01T00:00:00Z"
ZIP_COMPRESSION_LEVEL = 9
EMBEDDED_WORKBOOK_PREFIX = "ppt/embeddings/"
EMBEDDED_WORKBOOK_SUFFIX = ".xlsx"
CORE_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"


@dataclass(frozen=True, slots=True)
class _RenderContext:
    """Sumber deck dan resource render yang dipakai satu build."""

    source_dir: Path
    renderer: PlantUmlRenderer
    workspace: Path


@dataclass(frozen=True, slots=True)
class BuildResult:
    """Hasil satu build deck beserta hash dan manifest."""

    output: Path
    manifest: Path
    theme: str
    input_sha256: str
    output_sha256: str
    template_sha256: str
    warnings: tuple[str, ...]
    duration_ms: int
    slide_count: int
    work_dir: Path | None = None
    transcript_path: Path | None = None
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def output_path(self) -> Path:
        """Alias path output untuk pemanggil yang memakai nama eksplisit."""
        return self.output

    @property
    def manifest_path(self) -> Path:
        """Alias path manifest untuk pemanggil yang memakai nama eksplisit."""
        return self.manifest

    @property
    def artifacts_dir(self) -> Path | None:
        """Direktori artefak antara saat keep=True."""
        return self.work_dir


@contextmanager
def _template_resource(theme: str) -> Iterator[Path]:
    """Buka template package data sebagai path yang valid selama build."""
    resource = resources.files(DATA_PACKAGE).joinpath(
        TEMPLATE_RESOURCE_DIR,
        f"template-{theme}.pptx",
    )
    with resources.as_file(resource) as path:
        yield path


def _sha256(path: Path) -> str:
    """Hash SHA-256 isi berkas."""
    try:
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "sha256").hexdigest()
    except OSError as error:
        raise DeckError(
            DECK_INPUT, f"berkas tidak dapat dibaca: {error}", path=str(path)
        ) from error


def _as_text(value: object, path: str) -> str:
    """Ambil teks dari payload IR."""
    if not isinstance(value, str):
        raise DeckError(DECK_UNSUPPORTED, "payload wajib berupa teks", path=path)
    return value


def _as_text_tuple(value: object, path: str) -> tuple[str, ...]:
    """Ambil array teks dari payload IR."""
    if not isinstance(value, (list, tuple)):
        raise DeckError(DECK_UNSUPPORTED, "payload wajib berupa array teks", path=path)
    return tuple(str(item) for item in value)


def _table_ir(block: BlockIR) -> TableIR:
    """Bentuk TableIR dari payload blok."""
    columns = _as_text_tuple(block.payload.get("columns"), f"{block.slot}.columns")
    rows_value = block.payload.get("rows")
    if not isinstance(rows_value, (list, tuple)):
        raise DeckError(DECK_UNSUPPORTED, "rows wajib berupa array", path=f"{block.slot}.rows")
    rows = tuple(
        _as_text_tuple(row, f"{block.slot}.rows[{index}]") for index, row in enumerate(rows_value)
    )
    emphasis = block.payload.get("emphasis_column")
    return TableIR(
        columns=columns,
        rows=rows,
        emphasis_column=int(emphasis) if isinstance(emphasis, int) else None,
    )


def _create_renderer(cache_dir: Path) -> PlantUmlRenderer:
    """Buat renderer PlantUML untuk satu build."""
    return PlantUmlRenderer(cache_dir)


def _create_math_converter(cache_dir: Path) -> PandocOmml:
    """Buat konverter OMML untuk satu build."""
    return PandocOmml(cache_dir)


def _diagram_source(source_dir: Path, relative: str) -> Path:
    """Resolusi sumber .puml relatif dan pastikan tetap di bawah folder deck."""
    root = source_dir.resolve()
    source = (root / Path(relative)).resolve()
    try:
        source.relative_to(root)
    except ValueError as error:
        raise DeckError(
            DECK_INPUT, "sumber diagram keluar dari folder deck", path=relative
        ) from error
    return source


def _image_source(source_dir: Path, relative: str) -> Path:
    """Resolusi gambar relatif dan pastikan berkas tetap di bawah folder deck."""
    root = source_dir.resolve()
    source = (root / Path(relative)).resolve()
    try:
        source.relative_to(root)
    except ValueError as error:
        raise DeckError(
            DECK_INPUT, "sumber gambar keluar dari folder deck", path=relative
        ) from error
    if not source.is_file():
        raise DeckError(DECK_INPUT, "berkas gambar tidak ditemukan", path=relative)
    return source


def _diagram_png(
    relative: str,
    context: _RenderContext,
) -> Path:
    """Render diagram ke workspace build dan kembalikan path PNG."""
    source = _diagram_source(context.source_dir, relative)
    data = context.renderer.render(source)
    image = context.workspace / "diagrams" / f"{hashlib.sha256(data).hexdigest()}.png"
    try:
        image.parent.mkdir(parents=True, exist_ok=True)
        image.write_bytes(data)
    except OSError as error:
        raise DeckError(
            DECK_OUTPUT,
            f"PNG diagram tidak dapat ditulis: {error}",
            path=str(image),
        ) from error
    return image


def _block_text(block: BlockIR) -> str:
    """Gabungkan heading opsional dan teks untuk blok point atau step."""
    text = _as_text(block.payload.get("text"), f"{block.slot}.text")
    heading = block.payload.get("heading")
    if isinstance(heading, str) and heading:
        return f"{heading}\n{text}"
    return text


def _fill_block(
    binder: AsposeBinder,
    block: BlockIR,
    context: _RenderContext,
) -> TableFit | None:
    """Isi satu blok IR ke slide aktif dan kembalikan ukuran tabel bila ada."""
    shape_name = f"ph_{block.slot}"
    if block.kind == "text":
        binder.fill_text(shape_name, _block_text(block))
    elif block.kind == "bullets":
        binder.fill_bullets(shape_name, _as_text_tuple(block.payload.get("items"), block.slot))
    elif block.kind == "metric":
        binder.fill_metric(
            shape_name,
            _as_text(block.payload.get("value"), f"{block.slot}.value"),
            _as_text(block.payload.get("label"), f"{block.slot}.label"),
        )
    elif block.kind == "table":
        return binder.replace_table(shape_name, _table_ir(block))
    elif block.kind == "chart":
        chart = block.chart
        if chart is None:
            raise DeckError(
                DECK_UNSUPPORTED,
                "blok chart tidak memiliki data chart",
                path=block.slot,
            )
        if chart.legend:
            binder.fill_legend("ph_legend", chart.legend)
        binder.replace_chart(shape_name, chart)
    elif block.kind == "image":
        binder.replace_image(
            shape_name,
            _image_source(
                context.source_dir,
                _as_text(block.payload.get("source"), block.slot),
            ),
            _as_text(block.payload.get("alt"), f"{block.slot}.alt"),
        )
    elif block.kind == "diagram":
        binder.replace_picture(
            shape_name,
            _diagram_png(
                _as_text(block.payload.get("source"), block.slot),
                context,
            ),
            _as_text(block.payload.get("alt"), f"{block.slot}.alt"),
        )
    else:
        raise DeckError(
            DECK_UNSUPPORTED,
            f"tipe blok {block.kind!r} belum didukung",
            path=block.slot,
        )
    return None


def _slot_for_placeholder(name: str) -> str:
    """Turunkan id slot dari nama shape placeholder."""
    slot = name.removeprefix("ph_")
    return slot.removesuffix("_value").removesuffix("_label")


def _drop_unused(binder: AsposeBinder, used: set[str]) -> None:
    """Hapus placeholder yang tidak dipakai slide IR."""
    for name in binder.placeholder_names():
        if _slot_for_placeholder(name) not in used:
            binder.remove_placeholder(name)


def _rename_filled(binder: AsposeBinder, used: set[str]) -> None:
    """Ganti nama placeholder yang benar-benar terisi, bukan sisa placeholder."""
    for name in binder.placeholder_names():
        if _slot_for_placeholder(name) not in used:
            raise DeckError(
                DECK_TEMPLATE,
                f"placeholder {name!r} tidak terpakai tetapi masih ada",
                path=name,
            )
        binder.rename_placeholder(name, name.removeprefix("ph_"))


def _fill_deck(
    binder: AsposeBinder,
    deck: DeckIR,
    warnings: list[str],
    context: _RenderContext,
) -> None:
    """Clone layout dan isi seluruh slot untuk setiap slide IR."""
    for slide in deck.slides:
        binder.clone_layout(slide.layout)
        used = {block.slot for block in slide.blocks}
        if any(
            block.kind == "chart" and block.chart and block.chart.legend for block in slide.blocks
        ):
            used.add("legend")
        _drop_unused(binder, used)
        # Chart ditulis terakhir agar shape teks lain tidak memicu penulisan ulang part chart.
        for block in sorted(slide.blocks, key=lambda item: item.kind == "chart"):
            fit = _fill_block(
                binder,
                block,
                context,
            )
            if fit is not None and fit.overflows:
                warnings.append(
                    f"slides[{slide.order}] tabel {block.slot!r} meluap: "
                    f"tinggi isi {fit.required_height_pt:.1f} pt melebihi "
                    f"rect {fit.available_height_pt:.1f} pt"
                )
        _rename_filled(binder, used)
        if slide.notes is not None:
            binder.add_notes(slide.notes)


def _read_package(data: bytes) -> dict[str, bytes]:
    """Baca seluruh part PPTX dari byte ZIP."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            if len(names) != len(set(names)):
                raise DeckError(DECK_OUTPUT, "paket PPTX memuat entry ZIP duplikat", path="output")
            parts = {name: archive.read(name) for name in names}
    except zipfile.BadZipFile as error:
        raise DeckError(DECK_OUTPUT, f"paket PPTX tidak valid: {error}", path="output") from error
    if "[Content_Types].xml" not in parts or "ppt/presentation.xml" not in parts:
        raise DeckError(DECK_OUTPUT, "paket PPTX kehilangan part wajib", path="output")
    return parts


def _set_core_text(root: etree._Element, tag: str, value: str) -> None:
    """Set teks elemen core properties, buat bila belum ada."""
    element = root.find(tag)
    if element is None:
        element = etree.SubElement(root, tag)
    element.text = value


def _parse_core(data: bytes, label: str) -> etree._Element:
    """Parse core properties dengan parser XML yang aman."""
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
    )
    try:
        return etree.fromstring(data, parser=parser)
    except etree.LxmlError as error:
        raise DeckError(DECK_OUTPUT, f"{label} bukan XML valid: {error}", path="output") from error


def _serialize_core(root: etree._Element) -> bytes:
    """Serialisasi core properties secara deterministik."""
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True))


def _normalize_core(data: bytes, *, title: str, author: str) -> bytes:
    """Normalisasi core properties agar build deterministik."""
    root = _parse_core(data, "core properties")
    _set_core_text(root, f"{{{DC_NS}}}title", title)
    _set_core_text(root, f"{{{DC_NS}}}creator", author)
    _set_core_text(root, f"{{{CORE_NS}}}lastModifiedBy", "AutoOffice")
    _set_core_text(root, f"{{{CORE_NS}}}revision", "1")
    _set_core_text(root, f"{{{DCTERMS_NS}}}created", FIXED_CORE_TIME)
    _set_core_text(root, f"{{{DCTERMS_NS}}}modified", FIXED_CORE_TIME)
    return _serialize_core(root)


def _normalize_workbook_core(data: bytes) -> bytes:
    """Patok timestamp core properties workbook tertanam."""
    root = _parse_core(data, "core properties workbook tertanam")
    _set_core_text(root, f"{{{DCTERMS_NS}}}created", FIXED_CORE_TIME)
    _set_core_text(root, f"{{{DCTERMS_NS}}}modified", FIXED_CORE_TIME)
    return _serialize_core(root)


def _normalize_workbook(data: bytes) -> bytes:
    """Tulis ulang workbook tertanam dengan timestamp isi dan ZIP yang tetap.

    Aspose menulis waktu build ke header ZIP setiap entry workbook chart.
    Isi part sendiri identik antar-build, jadi normalisasi hanya menyentuh
    metadata ZIP dan timestamp ``docProps/core.xml``; struktur workbook tetap.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as workbook:
            names = [info.filename for info in workbook.infolist() if not info.is_dir()]
            if len(names) != len(set(names)):
                raise DeckError(
                    DECK_OUTPUT,
                    "workbook tertanam memuat entry ZIP duplikat",
                    path="output",
                )
            parts = {name: workbook.read(name) for name in names}
    except zipfile.BadZipFile as error:
        raise DeckError(
            DECK_OUTPUT, f"workbook tertanam tidak valid: {error}", path="output"
        ) from error
    core = parts.get("docProps/core.xml")
    if core is not None:
        parts["docProps/core.xml"] = _normalize_workbook_core(core)
    stream = io.BytesIO()
    with zipfile.ZipFile(
        stream,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=ZIP_COMPRESSION_LEVEL,
    ) as archive:
        for name in sorted(parts):
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, parts[name])
    return stream.getvalue()


def normalize_package(data: bytes, *, title: str, author: str) -> bytes:
    """Tulis ulang paket dengan urutan, timestamp, core, dan workbook tetap."""
    parts = _read_package(data)
    core = parts.get("docProps/core.xml")
    if core is not None:
        parts["docProps/core.xml"] = _normalize_core(core, title=title, author=author)
    for name in parts:
        if name.startswith(EMBEDDED_WORKBOOK_PREFIX) and name.lower().endswith(
            EMBEDDED_WORKBOOK_SUFFIX
        ):
            parts[name] = _normalize_workbook(parts[name])
    stream = io.BytesIO()
    with zipfile.ZipFile(
        stream,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=ZIP_COMPRESSION_LEVEL,
    ) as archive:
        for name in sorted(parts):
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, parts[name])
    return stream.getvalue()


def _write_manifest(path: Path, manifest: Mapping[str, object]) -> None:
    """Tulis manifest JSON deterministik."""
    text = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        raise DeckError(
            DECK_OUTPUT, f"manifest tidak dapat ditulis: {error}", path=str(path)
        ) from error


def _render_draft(
    deck: DeckIR,
    source_path: Path,
    draft: Path,
    warnings: list[str],
    *,
    theme: str,
) -> str:
    """Render deck ke draft dan kembalikan SHA-256 template yang dipakai."""
    with _template_resource(theme) as template_path:
        template = Path(template_path)
        template_sha256 = _sha256(template)
        binder = AsposeBinder(theme=theme)
        renderer = _create_renderer(source_path.parent / ".autooffice" / "cache" / "plantuml")
        context = _RenderContext(source_path.parent, renderer, draft.parent)
        try:
            binder.open(template)
            _fill_deck(binder, deck, warnings, context)
            binder.save(draft)
        finally:
            binder.close()
    return template_sha256


def _content_checks(
    deck: DeckIR,
    source_path: Path,
    warnings: list[str],
) -> tuple[tuple[Diagnostic, ...], Path | None]:
    """Jalankan copy checker dan parser transkrip sebelum render."""
    copy_config = load_copy_config_for_deck(source_path)
    transcript_file = transcript_source_path(source_path)
    transcript = None
    if transcript_file.exists():
        transcript = load_transcript(
            transcript_file,
            [slide.slide_id for slide in deck.slides],
        )
    diagnostics = check_copy(deck, copy_config, transcript=transcript)
    if has_errors(diagnostics):
        errors = "; ".join(
            diagnostic.format() for diagnostic in diagnostics if diagnostic.severity == "error"
        )
        copy_file = copy_config_path(source_path)
        raise DeckError(
            DECK_INPUT,
            f"copy checker menemukan error: {errors}",
            path=str(copy_file if copy_file.exists() else source_path),
        )
    for diagnostic in diagnostics:
        if diagnostic.severity == "warning":
            warnings.append(f"copy {diagnostic.format()}")
    return diagnostics, transcript_file if transcript is not None else None


def build_deck(
    source: Path,
    output: Path,
    *,
    theme: str | None = None,
    keep: bool = False,
) -> BuildResult:
    """Bangun satu deck v2 menjadi PPTX tervalidasi dan tulis manifest."""
    started = time.perf_counter()
    source_path = Path(source)
    output_path = Path(output)
    deck = load_deck(source_path)
    require_deck_assets(deck, source_path)
    selected_theme = theme if theme is not None else deck.theme_name
    assert_template(selected_theme)
    warnings: list[str] = []
    diagnostics, transcript_source = _content_checks(deck, source_path, warnings)

    input_sha256 = _sha256(source_path)
    template_sha256 = ""
    output_sha256 = ""
    duration_ms = 0
    transcript_output: Path | None = None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix=f".{output_path.stem}-", dir=output_path.parent))
    draft = work_dir / f"{output_path.stem}.draft.pptx"
    normalized = work_dir / f"{output_path.stem}.normalized.pptx"
    manifest_path = output_path.parent / MANIFEST_NAME

    try:
        template_sha256 = _render_draft(
            deck,
            source_path,
            draft,
            warnings,
            theme=selected_theme,
        )

        if math_shapes(deck):
            converter = _create_math_converter(
                source_path.parent / ".autooffice" / "cache" / "omml"
            )
            inject_math(draft, deck, converter)

        data = normalize_package(
            draft.read_bytes(),
            title=str(deck.meta.get("title", "")),
            author=str(deck.meta.get("author", "")),
        )
        normalized.write_bytes(data)
        verify_output(normalized, deck)
        if transcript_source is not None:
            transcript_output = output_path.with_name(f"{output_path.stem}.transcript.md")
            write_transcript_copy(transcript_source, transcript_output)
        os.replace(normalized, output_path)
        output_sha256 = hashlib.sha256(data).hexdigest()
        duration_ms = int((time.perf_counter() - started) * 1000)
        manifest = {
            "schema": BUILD_SCHEMA,
            "input_sha256": input_sha256,
            "output_sha256": output_sha256,
            "theme": selected_theme,
            "template_sha256": template_sha256,
            "warnings": list(warnings),
            "duration_ms": duration_ms,
        }
        _write_manifest(manifest_path, manifest)
    finally:
        if not keep:
            shutil.rmtree(work_dir, ignore_errors=True)

    return BuildResult(
        output=output_path,
        manifest=manifest_path,
        theme=selected_theme,
        input_sha256=input_sha256,
        output_sha256=output_sha256,
        template_sha256=template_sha256,
        warnings=tuple(warnings),
        duration_ms=duration_ms,
        slide_count=len(deck.slides),
        work_dir=work_dir if keep else None,
        transcript_path=transcript_output,
        diagnostics=diagnostics,
    )


__all__ = ["BUILD_SCHEMA", "BuildResult", "build_deck", "normalize_package"]
