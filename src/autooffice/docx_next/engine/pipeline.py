"""Pipeline build DOCX generasi baru.

Urutan build bersifat tetap: baca ``document.md``, validasi front matter dan
caption, render blok PlantUML ke Markdown materialized, buang front matter dari
salinan materialized, ganti marker ``section-break`` dengan raw OpenXML, tulis
satu metadata file terkurasi untuk filter dan Pandoc, jalankan Pandoc pada
berkas materialized, serahkan DOCX mentah ke package port, lalu tulis manifest
``build.json`` di direktori output. Pipeline hanya bergantung pada
:class:`~autooffice.docx_next.ports.PackagePort` sehingga package pass dapat
diganti pengganti saat implementasi belum ada.

Markdown materialized dan PNG PlantUML ditulis di workspace build
``<output>.build``. Workspace dibuang setelah build selesai, baik berhasil
maupun gagal, kecuali ``PipelineOptions.keep`` bernilai benar. Pemanggil CLI
meneruskan flag ``--keep`` ke opsi itu dan tetap mengatur intermediate
``.pandoc.docx``.

Manifest ditulis setelah package menyimpan DOCX. Kegagalan menulis manifest
dilempar sebagai ``MANIFEST-WRITE`` dan menggagalkan build; DOCX yang sudah
tersimpan tidak dihapus agar hasilnya dapat diperiksa.
"""

import os
import re
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from ..config.resolve import DEFAULT_FORMAT, resolve_reference
from ..config.schema import CITATION_KEYS, DocumentConfig, validate_front_matter
from ..document import Document, read_document
from ..errors import ConfigError, PipelineError
from ..filter.frontmatter import (
    ARABIC_DOTTED,
    NUMBERING_METADATA_KEY,
    ROLES_METADATA_KEY,
    ROMAN_CHAPTER,
)
from ..filter.terms import parse_terms
from ..filter.toc import TOC_METADATA_KEY
from ..package.errors import SectionError
from ..plantuml import SOURCE_DATE_EPOCH, RenderOptions, RenderSettings, render_plantuml
from ..plantuml.cache import default_cache_dir
from ..ports import PackagePort
from ..validate import ValidationError, validate_markdown
from ..validate.fences import masked_lines
from .assets import (
    DEFAULT_BIBLIOGRAPHY,
    format_asset_dir,
    resolve_citation_assets,
    resource_paths,
)
from .manifest import build_manifest, write_manifest
from .metadata import (
    build_pandoc_metadata,
    discard_metadata_file,
    strip_front_matter_file,
    toc_enabled,
    write_metadata_file,
)
from .section_break import materialize_section_break_file

__all__ = [
    "DEFAULT_GLOSSARY",
    "PANDOC_EXECUTABLE",
    "PANDOC_FILTER",
    "PipelineOptions",
    "PipelineResult",
    "build_document",
    "build_pandoc_command",
    "build_pandoc_environment",
    "roles_from_markdown",
    "run_pipeline",
]

PANDOC_EXECUTABLE = "pandoc"
PANDOC_FILTER = "autooffice-pandoc-filter"
DEFAULT_GLOSSARY = "terms.txt"
DEFAULT_ROLES: tuple[str, ...] = ("body",)
DEFAULT_NUMBERING_BODY = ROMAN_CHAPTER
STRUCTURE_RELATIVE = Path("docx") / "data" / "structures"
STRUCTURE_FILENAME = "structure.yaml"
_STRUCTURE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ROLE_MARKER = re.compile(
    r"^<!--[ \t]*section[ \t]*:[ \t]*(?P<role>cover|front|body|back)[ \t]*-->$",
    re.IGNORECASE,
)
_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)
_LEVEL_ONE = re.compile(r"^ {0,3}#[ \t]+\S")
_CITATION = re.compile(r"(?<![\w@])@[\w:.#$%&+?<>~/-]+")
_SUPPORTED_NUMBERING = frozenset({ROMAN_CHAPTER, ARABIC_DOTTED})
_PANDOC_VERSION_LINE = re.compile(r"^pandoc(?:\.exe)?\s+(?P<version>\S+)", re.IGNORECASE)


class PandocRunner(Protocol):
    """Pemanggil Pandoc yang dapat diganti pada test tanpa subprocess nyata."""

    def __call__(
        self,
        command: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Jalankan perintah dan kembalikan hasil proses."""


@dataclass(frozen=True)
class PipelineOptions:
    """Opsi build yang tidak berasal dari front matter."""

    reference: str | Path | None = None
    pandoc: str = PANDOC_EXECUTABLE
    runner: PandocRunner | None = None
    environment: Mapping[str, str] | None = None
    roles: tuple[str, ...] | None = None
    pandoc_version: str | None = None
    warnings: tuple[str, ...] = ()
    plantuml: str | Path | None = None
    plantuml_options: RenderOptions | None = None
    plantuml_cache_dir: Path | None = None
    workspace: Path | None = None
    keep: bool = False


@dataclass(frozen=True)
class PipelineResult:
    """Hasil satu build: dokumen, konfigurasi, perintah, output, dan manifest."""

    document: Document
    config: DocumentConfig
    reference: Path
    intermediate: Path
    output: Path
    command: tuple[str, ...]
    manifest: Path
    warnings: tuple[str, ...] = ()
    materialized: Path | None = None
    workspace: Path | None = None


def _run_subprocess(
    command: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Jalankan Pandoc tanpa menulis ke stdout proses induk."""
    return subprocess.run(
        list(command),
        check=False,
        capture_output=True,
        text=True,
        env=dict(env) if env is not None else None,
    )


def build_pandoc_environment(overrides: Mapping[str, str] | None = None) -> dict[str, str]:
    """Salin environment proses dan pasang waktu Pandoc yang deterministik.

    Pandoc memakai ``SOURCE_DATE_EPOCH`` untuk ``dcterms:created``,
    ``dcterms:modified``, dan timestamp ZIP. Nilai tetap membuat hasil build
    sama di mesin dan waktu berbeda. Variabel lain, termasuk ``PATH`` dan
    ``SYSTEMROOT``, tetap diwarisi agar executable dan library Pandoc dapat
    ditemukan.
    """

    environment = dict(os.environ)
    if overrides is not None:
        environment.update(overrides)
    # Nilai tetap dipasang terakhir: override pemanggil tidak boleh membuat
    # output kembali bergantung pada jam dinding.
    environment["SOURCE_DATE_EPOCH"] = SOURCE_DATE_EPOCH
    return environment


def build_pandoc_command(
    source: str | Path,
    output: str | Path,
    reference: str | Path,
    **options: object,
) -> tuple[str, ...]:
    """Susun argv Pandoc dari opsi ``pandoc``, ``metadata``, dan ``citeproc``.

    ``--top-level-division=chapter`` membuat Pandoc menulis satu ``w:sectPr``
    per H1 sehingga peran section dapat diterapkan per bab. Rencana peran
    dikirim sebagai metadata ``autooffice-roles`` agar filter dapat memetakan
    setiap H1 ke section yang tepat. Metadata dokumen dikirim lewat satu
    ``--metadata-file`` hasil kurasi pipeline; Markdown materialized tidak lagi
    membawa front matter. ``--resource-path`` selalu menunjuk direktori sumber
    Markdown dan direktori ``reference.docx`` agar gambar serta aset format
    relatif tetap ditemukan. ``--csl`` dan ``--bibliography`` dikirim eksplisit
    agar citeproc tidak bergantung pada direktori kerja. Status daftar isi
    dikirim sebagai metadata ``autooffice-toc``, bukan ``toc``, agar Pandoc
    tidak menulis daftar isi bawaannya sendiri. ``--citeproc`` ditambahkan
    hanya bila naskah meminta sitasi.
    """
    pandoc = str(options.get("pandoc", PANDOC_EXECUTABLE))
    metadata = options.get("metadata")
    extra_paths = options.get("resource_paths")
    if extra_paths is None:
        directories: tuple[Path, ...] = (Path(source).parent,)
    else:
        entries = cast("Sequence[str | Path]", extra_paths)
        directories = tuple(Path(path) for path in entries)
    paths = resource_paths(*directories, Path(source).parent, format_asset_dir(reference))
    arguments = [
        pandoc,
        str(source),
        "--to=docx",
        "--top-level-division=chapter",
        f"--reference-doc={reference}",
        f"--resource-path={os.pathsep.join(str(path) for path in paths)}",
    ]
    if metadata is not None:
        arguments.append(f"--metadata-file={metadata}")
    roles = options.get("roles")
    if roles is not None:
        plan = cast("Sequence[str]", roles)
        arguments.append(f"--metadata={ROLES_METADATA_KEY}={','.join(plan)}")
    numbering = options.get("numbering_body")
    if numbering is not None:
        arguments.append(f"--metadata={NUMBERING_METADATA_KEY}={numbering}")
    reference_section_title = options.get("reference_section_title")
    if reference_section_title is not None:
        arguments.append(f"--metadata=reference-section-title={reference_section_title}")
    toc = options.get("toc")
    if toc is not None:
        value = "true" if cast("bool", toc) else "false"
        arguments.append(f"--metadata={TOC_METADATA_KEY}={value}")
    csl = options.get("csl")
    if csl is not None:
        arguments.append(f"--csl={csl}")
    bibliography = options.get("bibliography")
    if bibliography is not None:
        arguments.append(f"--bibliography={bibliography}")
    if options.get("citeproc"):
        arguments.append("--citeproc")
    arguments.extend(("--filter", PANDOC_FILTER, "-o", str(output)))
    return tuple(arguments)


def _citeproc_requested(front_matter: Mapping[str, object], source: Path) -> bool:
    """True bila naskah memakai sitasi dan butuh ``--citeproc``.

    Front matter ``bibliography`` atau ``csl`` menjadi penanda eksplisit.
    Tanpa penanda itu, ``references.bib`` di samping ``document.md`` juga
    dianggap permintaan sitasi supaya naskah contoh langsung bekerja.
    """
    if any(front_matter.get(key) is not None for key in CITATION_KEYS):
        return True
    return (source.parent / DEFAULT_BIBLIOGRAPHY).is_file()


def roles_from_markdown(markdown: str, *, generated_sections: int = 0) -> tuple[str, ...]:
    """Susun peran section dari marker ``<!-- section: ... -->``.

    Marker membuka rentang: section berikutnya mewarisi peran sampai marker
    lain muncul. Setiap H1 dan setiap ``section-break`` di luar code fence
    menambah satu section. Tanpa marker, semua section berperan ``body``.
    ``generated_sections`` menampung H1 bibliografi yang dibuat citeproc
    sesudah Markdown sumber dibaca.
    """
    roles: list[str] = []
    current = DEFAULT_ROLES[0]
    marked = False
    for line in masked_lines(markdown):
        content = line.strip()
        marker = _ROLE_MARKER.fullmatch(content)
        if marker is not None:
            current = marker.group("role").casefold()
            marked = True
            continue
        if _SECTION_BREAK.fullmatch(content) or _LEVEL_ONE.match(content):
            roles.append(current)
    if not roles:
        roles.append(current if marked else DEFAULT_ROLES[0])
    roles.extend(current for _ in range(max(0, generated_sections)))
    return tuple(roles)


def _has_citation(markdown: str) -> bool:
    """True bila ada sitasi Pandoc di luar code fence dan code span."""
    return any(_CITATION.search(line) for line in masked_lines(markdown))


def _generated_sections(document: Document, config: DocumentConfig, source: Path) -> int:
    """Perkirakan jumlah H1 bibliografi yang akan dibuat citeproc."""
    if config.titles.bibliography is None:
        return 0
    if not _citeproc_requested(document.front_matter, source):
        return 0
    return 1 if _has_citation(document.body) else 0


def _structure_numbering(structure_id: str) -> str:
    """Baca ``numbering.body`` dari ``structure.yaml``; default bila tidak ada."""
    path = (
        Path(__file__).resolve().parents[2] / STRUCTURE_RELATIVE / structure_id / STRUCTURE_FILENAME
    )
    if not path.is_file():
        return DEFAULT_NUMBERING_BODY
    try:
        data = YAML(typ="safe", pure=True).load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, YAMLError) as error:
        raise PipelineError(
            "PIPELINE-HEADING",
            f"structure.yaml tidak dapat dibaca: {path}: {error}",
        ) from error
    numbering = data.get("numbering") if isinstance(data, Mapping) else None
    value = numbering.get("body") if isinstance(numbering, Mapping) else None
    if value not in _SUPPORTED_NUMBERING:
        raise PipelineError(
            "PIPELINE-HEADING",
            f"numbering.body tidak dikenal pada struktur '{structure_id}': {value!r}",
        )
    return str(value)


def _numbering_body(document: Document) -> str:
    """Tentukan format penomoran body dari front matter ``structure``."""
    structure = document.front_matter.get("structure")
    if structure is None:
        return DEFAULT_NUMBERING_BODY
    if not isinstance(structure, str) or _STRUCTURE_ID.fullmatch(structure.strip()) is None:
        raise ConfigError("CONFIG-TYPE", "'structure' harus ID struktur yang valid")
    return _structure_numbering(structure.strip())


def _format_id(document: Document) -> str:
    """Ambil nama format dari front matter dengan default ``undip-msi``."""
    value = document.front_matter.get("format", DEFAULT_FORMAT)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("CONFIG-TYPE", "'format' harus teks tidak kosong")
    return value


def _reference_path(document: Document, options: PipelineOptions) -> Path:
    """Pilih reference eksplisit atau resolve dari format dokumen."""
    if options.reference is not None:
        return Path(options.reference)
    return resolve_reference(_format_id(document))


def _run_pandoc(command: tuple[str, ...], options: PipelineOptions) -> None:
    """Jalankan Pandoc dan ubah kegagalan proses menjadi ``PipelineError``."""
    runner = _run_subprocess if options.runner is None else options.runner
    try:
        completed = runner(command, env=build_pandoc_environment(options.environment))
    except OSError as error:
        raise PipelineError("PIPELINE-PANDOC", f"pandoc tidak dapat dijalankan: {error}") from error
    returncode = getattr(completed, "returncode", 0)
    if returncode != 0:
        diagnostic = str(getattr(completed, "stderr", "") or "").strip()
        raise PipelineError(
            "PIPELINE-PANDOC",
            f"pandoc gagal dengan status {returncode}: {diagnostic}",
        )


def _probe_pandoc_version(
    executable: str,
    environment: Mapping[str, str] | None,
) -> str | None:
    """Baca versi Pandoc dari keluaran ``--version`` tanpa menggagalkan build."""
    try:
        completed = subprocess.run(
            [executable, "--version"],
            check=False,
            capture_output=True,
            text=True,
            env=dict(environment) if environment is not None else None,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    lines = (completed.stdout or "").strip().splitlines()
    if not lines:
        return None
    match = _PANDOC_VERSION_LINE.match(lines[0].strip())
    return match.group("version") if match is not None else None


def _pandoc_identity(options: PipelineOptions) -> tuple[str, tuple[str, ...]]:
    """Tentukan versi Pandoc beserta warning bila versi tidak dapat dibaca.

    Runner kustom dipakai test tanpa subprocess nyata, sehingga versi hanya
    diprobe saat pipeline memakai runner bawaan.
    """
    if options.pandoc_version is not None:
        return options.pandoc_version, ()
    if options.runner is not None:
        return "unknown", ("PANDOC-VERSION: versi pandoc tidak tersedia dari runner kustom",)
    detected = _probe_pandoc_version(options.pandoc, options.environment)
    if detected is None:
        return "unknown", ("PANDOC-VERSION: versi pandoc tidak terdeteksi",)
    return detected, ()


def _resolve_glossary(source: Path, glossary: str | None) -> Path | None:
    """Resolve nama glosarium relatif terhadap ``document.md``.

    Nilai eksplisit wajib menunjuk berkas yang ada; nilai bawaan ``terms.txt``
    boleh tidak ada dan berarti dokumen tidak memakai glosarium.
    """
    path = Path(DEFAULT_GLOSSARY if glossary is None else glossary)
    if not path.is_absolute():
        path = source.parent / path
    if path.is_file():
        return path
    if glossary is None:
        return None
    raise ConfigError("TERMS-GLOSSARY", f"glosarium tidak ditemukan: {path}")


def _read_glossary(path: Path | None) -> tuple[str, ...] | None:
    """Baca glosarium UTF-8 dan parse menjadi daftar istilah tervalidasi."""
    if path is None:
        return None
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ConfigError("TERMS-GLOSSARY", f"glosarium harus UTF-8: {path}") from error
    except OSError as error:
        raise ConfigError(
            "TERMS-GLOSSARY",
            f"glosarium tidak dapat dibaca: {path}: {error}",
        ) from error
    return parse_terms(text)


def _elapsed_ms(started: float) -> int:
    """Ubah waktu mulai ``perf_counter`` menjadi milidetik non-negatif."""
    return max(0, round((time.perf_counter() - started) * 1000))


def _validate_captions(document: Document, source: Path) -> None:
    """Validasi caption body dan lempar ``ValidationError`` bila ada temuan."""
    line_offset = document.source.count("\n", 0, document.body_start)
    reports = validate_markdown(document.body, path=source, line_offset=line_offset)
    if reports:
        raise ValidationError(source, reports, line_offset=line_offset)


def _workspace_path(destination: Path, settings: PipelineOptions) -> Path:
    """Direktori materialisasi Markdown dan PNG untuk satu build."""
    if settings.workspace is not None:
        return Path(settings.workspace)
    return destination.parent / f"{destination.stem}.build"


def _plantuml_cache_dir(source: Path, settings: PipelineOptions) -> Path | None:
    """Cache persisten PlantUML di samping dokumen sumber."""
    if settings.plantuml_cache_dir is not None:
        return Path(settings.plantuml_cache_dir)
    return default_cache_dir(source.parent)


def _materialize_markdown(
    document: Document,
    destination: Path,
    source: Path,
    settings: PipelineOptions,
    workspace: Path,
) -> Path:
    """Render blok PlantUML dan tulis Markdown materialized untuk Pandoc."""
    render_settings = RenderSettings(
        plantuml=settings.plantuml,
        options=settings.plantuml_options,
        path=source,
        cache_dir=_plantuml_cache_dir(source, settings),
        filename=f"{destination.stem}.materialized.md",
    )
    return render_plantuml(document.source, workspace, render_settings)


def _discard_workspace(workspace: Path) -> None:
    """Hapus workspace materialisasi tanpa menggagalkan build."""
    shutil.rmtree(workspace, ignore_errors=True)


def _section_roles(
    document: Document,
    config: DocumentConfig,
    source: Path,
    settings: PipelineOptions,
) -> tuple[str, ...]:
    """Pilih rencana peran eksplisit atau susun dari marker Markdown."""
    if settings.roles is not None:
        return settings.roles
    generated = _generated_sections(document, config, source)
    return roles_from_markdown(document.body, generated_sections=generated)


def _apply_roles(package: PackagePort, roles: Sequence[str]) -> None:
    """Terapkan peran section dan bungkus kegagalan jumlah sebagai pipeline error."""
    try:
        package.apply_sections(roles)
    except SectionError as error:
        raise PipelineError(
            "PIPELINE-ROLES",
            f"rencana {len(roles)} peran tidak sesuai dengan section DOCX: {error}",
        ) from error


@dataclass(frozen=True)
class _CommandInputs:
    """Nilai yang dibutuhkan untuk menyusun argv Pandoc satu build."""

    document: Document
    config: DocumentConfig
    source_path: Path
    reference: Path
    materialized: Path
    intermediate: Path
    metadata: Path


def _pandoc_command(
    inputs: _CommandInputs,
    settings: PipelineOptions,
    roles: Sequence[str],
) -> tuple[str, ...]:
    """Susun argv Pandoc dengan aset format dan metadata terkurasi."""
    citation = resolve_citation_assets(
        inputs.document.front_matter,
        inputs.source_path,
        inputs.reference,
    )
    return build_pandoc_command(
        inputs.materialized,
        inputs.intermediate,
        inputs.reference,
        pandoc=settings.pandoc,
        metadata=inputs.metadata,
        roles=roles,
        numbering_body=_numbering_body(inputs.document),
        resource_paths=resource_paths(
            inputs.materialized.parent,
            inputs.source_path.parent,
            format_asset_dir(inputs.reference),
        ),
        citeproc=_citeproc_requested(inputs.document.front_matter, inputs.source_path),
        reference_section_title=inputs.config.titles.bibliography,
        toc=toc_enabled(inputs.config),
        csl=citation.csl,
        bibliography=citation.bibliography,
    )


def build_document(
    source: str | Path,
    output: str | Path,
    package: PackagePort,
    options: PipelineOptions | None = None,
) -> PipelineResult:
    """Jalankan build lengkap dari ``document.md`` sampai DOCX tersimpan."""
    settings = PipelineOptions() if options is None else options
    document = read_document(source)
    config = validate_front_matter(document.front_matter)
    source_path = Path(source)
    _validate_captions(document, source_path)
    reference = _reference_path(document, settings)
    destination = Path(output)
    workspace = _workspace_path(destination, settings)
    intermediate = destination.with_name(f"{destination.stem}.pandoc.docx")
    try:
        materialized = _materialize_markdown(
            document,
            destination,
            source_path,
            settings,
            workspace,
        )
        strip_front_matter_file(materialized)
        materialize_section_break_file(materialized, reference)
        glossary = _read_glossary(_resolve_glossary(source_path, config.glossary))
        metadata = write_metadata_file(
            build_pandoc_metadata(config, glossary, document.front_matter)
        )
        roles = _section_roles(document, config, source_path, settings)
        inputs = _CommandInputs(
            document,
            config,
            source_path,
            reference,
            materialized,
            intermediate,
            metadata,
        )
        try:
            command = _pandoc_command(inputs, settings, roles)
            warnings = list(settings.warnings)
            pandoc_started = time.perf_counter()
            _run_pandoc(command, settings)
            pandoc_ms = _elapsed_ms(pandoc_started)
        finally:
            discard_metadata_file(metadata)
        package_started = time.perf_counter()
        package.open(intermediate)
        _apply_roles(package, roles)
        package.verify()
        package.save(destination)
        package_ms = _elapsed_ms(package_started)
        version, version_warnings = _pandoc_identity(settings)
        warnings.extend(version_warnings)
        manifest = build_manifest(
            source_path,
            destination,
            pandoc_version=version,
            duration_ms={"pandoc": pandoc_ms, "package": package_ms},
            warnings=warnings,
        )
        manifest_path = write_manifest(manifest, destination.parent)
    finally:
        if not settings.keep:
            _discard_workspace(workspace)
    return PipelineResult(
        document=document,
        config=config,
        reference=reference,
        intermediate=intermediate,
        output=destination,
        command=command,
        manifest=manifest_path,
        warnings=tuple(warnings),
        materialized=materialized,
        workspace=workspace,
    )


def run_pipeline(
    source: str | Path,
    output: str | Path,
    package: PackagePort,
    options: PipelineOptions | None = None,
) -> PipelineResult:
    """Nama alternatif :func:`build_document` untuk pemanggil CLI."""
    return build_document(source, output, package, options)
