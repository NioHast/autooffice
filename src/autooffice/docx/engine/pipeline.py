"""Pipeline build DOCX generasi baru.

Urutan build bersifat tetap: baca ``document.md``, validasi front matter,
caption, dan aset gambar, buang front matter, ganti marker ``section-break``
dengan raw OpenXML, lalu tulis Markdown materialized satu kali. Setelah itu
pipeline menulis satu metadata file terkurasi untuk filter dan Pandoc,
menjalankan Pandoc pada berkas materialized, menyerahkan DOCX mentah ke package
port, lalu menulis manifest ``build.json`` di direktori output. Pipeline hanya
bergantung pada :class:`~autooffice.docx.ports.PackagePort` sehingga package
pass dapat diganti pengganti saat implementasi belum ada.

Markdown materialized ditulis di workspace build ``<output>.build``. Workspace
dibuang setelah build selesai, baik berhasil maupun gagal, kecuali
``PipelineOptions.keep`` bernilai benar. Pemanggil CLI meneruskan flag
``--keep`` ke opsi itu dan tetap mengatur intermediate ``.pandoc.docx``.

DOCX dan manifest di-commit berurutan dengan rollback, bukan satu transaksi
atomik penuh. Package menyimpan DOCX ke berkas sementara di direktori output,
manifest dihitung dari berkas sementara itu lalu ditulis ke berkas sementara di
direktori yang sama. Manifest divalidasi dan dipindahkan dengan ``os.replace``
lebih dulu, baru DOCX, sehingga kegagalan manifest tidak pernah meninggalkan
DOCX final. Bila commit DOCX gagal, manifest lama dipulihkan byte-identik atau
manifest baru dihapus. Proses yang berhenti tepat di antara dua ``os.replace``
dapat meninggalkan manifest baru dengan DOCX lama sampai build berikutnya
menimpanya.

Satu direktori output hanya boleh dipakai satu build pada satu waktu. Workspace
``<stem>.build``, intermediate ``<stem>.pandoc.docx``, dan pasangan final
DOCX/manifest dipakai bersama tanpa lock; dua build bersamaan dapat saling
menimpa.
"""

import contextlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Protocol, cast

from ..config.resolve import DEFAULT_FORMAT, resolve_reference
from ..config.schema import DocumentConfig, validate_front_matter
from ..document import Document, read_document
from ..errors import ConfigError, PipelineError
from ..filter.frontmatter import (
    NUMBERING_METADATA_KEY,
    ROLES_METADATA_KEY,
)
from ..filter.terms import parse_terms
from ..filter.toc import TOC_METADATA_KEY
from ..numbering import FILTER_NUMBERING, heading_num_id
from ..package.errors import PackageError, SectionError
from ..paths import intermediate_path
from ..ports import PackagePort
from ..validate import (
    ValidationError,
    validate_image_assets,
    validate_markdown,
)
from ..validate.fences import masked_lines, syntax_lines
from .assets import (
    CitationAssets,
    document_resource_paths,
    pandoc_resource_paths,
    resolve_citation_assets,
    resource_paths,
    stage_citation_assets,
)
from .manifest import (
    MANIFEST_NAME,
    BuildManifest,
    ManifestError,
    ManifestPaths,
    build_manifest_for,
    sha256_file,
    validate_manifest,
    write_manifest,
)
from .metadata import (
    build_pandoc_metadata,
    discard_metadata_file,
    strip_front_matter,
    toc_enabled,
    write_metadata_file,
)
from .section_break import materialize_section_breaks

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
# Nilai tetap agar timestamp DOCX tidak bergantung pada jam mesin.
SOURCE_DATE_EPOCH = "1577836800"
DEFAULT_ROLES: tuple[str, ...] = ("body",)
_ROLE_MARKER = re.compile(
    r"^<!--[ \t]*section[ \t]*:[ \t]*(?P<role>cover|front|body|back)[ \t]*-->$",
    re.IGNORECASE,
)
_SECTION_BREAK = re.compile(r"^<!--[ \t]*section-break[ \t]*-->$", re.IGNORECASE)
_LEVEL_ONE = re.compile(r"^ {0,3}#[ \t]+\S")
_CITATION = re.compile(r"(?<![\w@])@[\w:.#$%&+?<>~/-]+")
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


def _citation_option(value: object, label: str) -> str | None:
    """Validasi opsi aset sitasi: nama staged atau URL, bukan path absolut."""
    if value is None:
        return None
    text = str(value)
    if text.casefold().startswith(("http://", "https://")):
        return text
    path = Path(text)
    if (
        text.casefold().startswith("file://")
        or path.is_absolute()
        or PureWindowsPath(text).is_absolute()
        or PurePosixPath(text).is_absolute()
        or text.startswith("\\")
    ):
        raise ValueError(f"{label} harus nama staged atau URL, bukan path absolut: {text}")
    return text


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
    relatif tetap ditemukan. ``--csl`` dan ``--bibliography`` dikirim sebagai
    nama berkas yang sudah di-stage di workspace (atau URL apa adanya), agar
    Pandoc tidak menulis path absolut ke custom properties. Status daftar isi
    dikirim sebagai metadata ``autooffice-toc``, bukan ``toc``, agar Pandoc
    tidak menulis daftar isi bawaannya sendiri. ``--citeproc`` ditambahkan
    hanya bila naskah meminta sitasi.
    """
    pandoc = str(options.get("pandoc", PANDOC_EXECUTABLE))
    metadata = options.get("metadata")
    extra_paths = options.get("resource_paths")
    if extra_paths is None:
        directories: tuple[Path, ...] = ()
    else:
        entries = cast("Sequence[str | Path]", extra_paths)
        directories = tuple(Path(path) for path in entries)
    paths = resource_paths(*directories, *document_resource_paths(source, reference))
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
    csl = _citation_option(options.get("csl"), "csl")
    if csl is not None:
        arguments.append(f"--csl={csl}")
    bibliography = _citation_option(options.get("bibliography"), "bibliography")
    if bibliography is not None:
        arguments.append(f"--bibliography={bibliography}")
    if options.get("citeproc"):
        arguments.append("--citeproc")
    arguments.extend(("--filter", PANDOC_FILTER, "-o", str(output)))
    return tuple(arguments)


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
    for line in syntax_lines(markdown):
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


def _generated_sections(document: Document, config: DocumentConfig, citeproc: bool) -> int:
    """Perkirakan jumlah H1 bibliografi yang akan dibuat citeproc."""
    if config.titles.bibliography is None:
        return 0
    if not citeproc:
        return 0
    return 1 if _has_citation(document.body) else 0


def _numbering_body(config: DocumentConfig) -> str:
    """Peta mode ``heading_numbering`` ke metadata numbering untuk filter."""
    return FILTER_NUMBERING[config.heading_numbering]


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


def _validate_images(
    document: Document,
    source: Path,
    reference: Path,
    workspace: Path,
) -> None:
    """Validasi gambar dengan direktori resource yang sama persis seperti Pandoc."""
    validate_image_assets(
        document.source,
        source,
        resource_dirs=pandoc_resource_paths(source, reference, workspace),
    )


def _workspace_path(destination: Path, settings: PipelineOptions) -> Path:
    """Direktori materialisasi Markdown untuk satu build."""
    if settings.workspace is not None:
        return Path(settings.workspace)
    return destination.parent / f"{destination.stem}.build"


def _write_materialized(target: Path, text: str) -> None:
    """Tulis Markdown materialized dengan line ending LF."""
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        raise PipelineError(
            "PIPELINE-OUTPUT",
            f"Markdown materialized tidak dapat ditulis: {target}: {error}",
        ) from error


def _materialize_markdown(
    document: Document,
    destination: Path,
    reference: Path,
    settings: PipelineOptions,
) -> Path:
    """Hitung semua transformasi teks lalu tulis Markdown materialized sekali.

    Front matter dibuang, lalu marker section dimaterialisasi. Berkas baru
    ditulis setelah kedua tahap berhasil sehingga kegagalan di tengah tidak
    meninggalkan Markdown setengah jadi. Workspace diturunkan dari
    ``destination`` dan ``settings`` yang sama dengan yang dipakai pemanggil.
    """
    workspace = _workspace_path(destination, settings)
    text = strip_front_matter(document.source)
    text = materialize_section_breaks(text, reference)
    materialized = workspace / f"{destination.stem}.materialized.md"
    _write_materialized(materialized, text)
    return materialized


def _discard_workspace(workspace: Path) -> None:
    """Hapus workspace materialisasi tanpa menggagalkan build."""
    shutil.rmtree(workspace, ignore_errors=True)


def _temporary_sibling(destination: Path) -> Path:
    """Path sementara unik di direktori tujuan untuk commit atomik.

    Berkas tidak dibuat oleh fungsi ini; penulis output yang membuatnya lalu
    pemanggil memindahkannya ke ``destination`` bila seluruh output berhasil.
    """
    return destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")


def _discard_temporary(path: Path | None) -> None:
    """Hapus berkas sementara bila ada tanpa menutupi error utama."""
    if path is None:
        return
    with contextlib.suppress(OSError):
        path.unlink()


def _read_manifest_backup(path: Path) -> bytes | None:
    """Baca byte manifest lama untuk pemulihan byte-identik."""
    if not path.is_file():
        return None
    try:
        return path.read_bytes()
    except OSError as error:
        raise PipelineError(
            "PIPELINE-COMMIT",
            f"manifest lama tidak dapat dibaca: {path}: {error}",
        ) from error


def _restore_manifest(path: Path, payload: bytes | None) -> None:
    """Pulihkan manifest lama secara atomik atau hapus manifest baru.

    Melempar ``OSError`` bila penulisan, pemindahan, atau penghapusan berkas
    gagal sehingga pemanggil dapat mencatat state output yang tidak konsisten.
    """
    if payload is None:
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
        return
    temporary = _temporary_sibling(path)
    try:
        temporary.write_bytes(payload)
        os.replace(temporary, path)
    finally:
        _discard_temporary(temporary)


def _verify_manifest_temp(
    path: Path,
    manifest: BuildManifest,
    docx_temp: Path,
) -> None:
    """Baca ulang manifest sementara dan cocokkan hash dengan DOCX sementara."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ManifestError(
            "MANIFEST-WRITE",
            f"manifest sementara tidak dapat dibaca: {path}: {error}",
        ) from error
    saved = validate_manifest(data)
    digest = sha256_file(docx_temp)
    if saved != manifest or saved["output"]["sha256"] != digest:
        raise ManifestError(
            "MANIFEST-HASH-MISMATCH",
            f"manifest sementara tidak cocok dengan DOCX sementara: {path}",
        )


def _rollback_manifest(path: Path, payload: bytes | None, error: OSError) -> None:
    """Pulihkan manifest lama setelah commit DOCX gagal."""
    problem = PipelineError(
        "PIPELINE-COMMIT",
        f"DOCX tidak dapat dipindahkan ke lokasi final: {error}",
    )
    try:
        _restore_manifest(path, payload)
    except OSError as restore_error:
        note = (
            "state output tidak konsisten: commit DOCX gagal dan rollback "
            f"manifest gagal di {path}: {restore_error}"
        )
        problem.add_note(note)
    raise problem from error


def _commit_outputs(
    package: PackagePort,
    destination: Path,
    manifest_factory: Callable[[Path, int], BuildManifest],
    started: float,
    caption_labels: Mapping[str, str],
) -> Path:
    """Simpan DOCX dan manifest dengan commit berurutan dan rollback.

    DOCX ditulis ke berkas sementara, manifest dibangun dari byte sementara
    dengan path final, lalu manifest di-commit lebih dulu. Kegagalan manifest
    menghapus DOCX sementara tanpa menyentuh output lama; kegagalan commit DOCX
    memulihkan manifest lama atau menghapus manifest baru.

    Satu direktori output harus dipakai satu build pada satu waktu; pasangan
    final dan intermediate tidak memakai lock.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = destination.parent / MANIFEST_NAME
    docx_temp = _temporary_sibling(destination)
    manifest_temp = _temporary_sibling(manifest_path)
    try:
        _save_package(package, docx_temp, caption_labels)
        package_ms = _elapsed_ms(started)
        if not docx_temp.is_file():
            raise PipelineError(
                "PIPELINE-OUTPUT",
                "DOCX tidak terbentuk di lokasi sementara.",
            )
        manifest = manifest_factory(docx_temp, package_ms)
        write_manifest(manifest, manifest_temp.parent, name=manifest_temp.name)
        _verify_manifest_temp(manifest_temp, manifest, docx_temp)
        previous_manifest = _read_manifest_backup(manifest_path)
        try:
            os.replace(manifest_temp, manifest_path)
        except OSError as error:
            raise ManifestError(
                "MANIFEST-WRITE",
                f"manifest tidak dapat dipindahkan ke lokasi final: {error}",
            ) from error
        try:
            os.replace(docx_temp, destination)
        except OSError as error:
            _rollback_manifest(manifest_path, previous_manifest, error)
    finally:
        _discard_temporary(docx_temp)
        _discard_temporary(manifest_temp)
    return manifest_path


def _section_roles(
    document: Document,
    config: DocumentConfig,
    settings: PipelineOptions,
    citeproc: bool,
) -> tuple[str, ...]:
    """Pilih rencana peran eksplisit atau susun dari marker Markdown."""
    if settings.roles is not None:
        return settings.roles
    generated = _generated_sections(document, config, citeproc)
    return roles_from_markdown(document.body, generated_sections=generated)


def _apply_roles(package: PackagePort, roles: Sequence[str]) -> None:
    """Terapkan peran section dan bungkus kegagalan jumlah sebagai pipeline error."""
    try:
        package.apply_sections(roles)
    except PackageError as error:
        if isinstance(error, SectionError):
            raise PipelineError(
                "PIPELINE-ROLES",
                f"rencana {len(roles)} peran tidak sesuai dengan section DOCX: {error}",
            ) from error
        raise _pipeline_error(error) from error


def _open_package(package: PackagePort, path: Path) -> None:
    """Buka package dan ubah kegagalan domain menjadi ``PipelineError``."""
    try:
        package.open(path)
    except PackageError as error:
        raise _pipeline_error(error) from error


def _apply_heading_numbering(package: PackagePort, num_id: int) -> None:
    """Pasang numbering heading dengan error package yang sudah dibungkus."""
    try:
        package.apply_heading_numbering(num_id)
    except PackageError as error:
        raise _pipeline_error(error) from error


def _pipeline_error(error: PackageError) -> PipelineError:
    """Ubah error package menjadi ``PipelineError`` dengan kode yang sama."""
    message = str(error)
    prefix = f"{error.code}: "
    return PipelineError(
        error.code,
        message[len(prefix) :] if message.startswith(prefix) else message,
    )


def _verify_reference_styles(reference: Path) -> None:
    """Pastikan reference punya style wajib filter sebelum Pandoc merender."""
    if not reference.is_file():
        return
    from ..package.docx import DocumentPackage
    from ..package.verify import verify_reference_styles

    try:
        verify_reference_styles(DocumentPackage.load(reference))
    except PackageError as error:
        raise _pipeline_error(error) from error


def _caption_labels(config: DocumentConfig) -> dict[str, str]:
    """Kumpulkan label caption aktif untuk verifier prefix manual."""
    values = {
        "table": config.captions.table_label,
        "figure": config.captions.figure_label,
        "equation": config.captions.equation_label,
    }
    return {key: value for key, value in values.items() if value is not None}


def _verify_package(package: PackagePort, caption_labels: Mapping[str, str]) -> None:
    """Verifikasi package dan ubah kegagalan domain menjadi ``PipelineError``."""
    try:
        package.verify(caption_labels=caption_labels)
    except PackageError as error:
        raise _pipeline_error(error) from error


def _save_package(
    package: PackagePort,
    path: Path,
    caption_labels: Mapping[str, str],
) -> None:
    """Simpan package dengan label caption yang sama seperti verifikasi."""
    try:
        package.save(path, caption_labels=caption_labels)
    except PackageError as error:
        raise _pipeline_error(error) from error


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
    citation: CitationAssets


def _pandoc_command(
    inputs: _CommandInputs,
    settings: PipelineOptions,
    roles: Sequence[str],
) -> tuple[str, ...]:
    """Susun argv Pandoc dengan aset format dan metadata terkurasi."""
    citation = stage_citation_assets(inputs.citation, inputs.materialized.parent)
    csl = citation.csl.name if isinstance(citation.csl, Path) else citation.csl
    bibliography = (
        citation.bibliography.name
        if isinstance(citation.bibliography, Path)
        else citation.bibliography
    )
    return build_pandoc_command(
        inputs.materialized,
        inputs.intermediate,
        inputs.reference,
        pandoc=settings.pandoc,
        metadata=inputs.metadata,
        roles=roles,
        numbering_body=_numbering_body(inputs.config),
        resource_paths=pandoc_resource_paths(
            inputs.source_path,
            inputs.reference,
            inputs.materialized.parent,
        ),
        citeproc=citation.requested,
        reference_section_title=inputs.config.titles.bibliography,
        toc=toc_enabled(inputs.config),
        csl=csl,
        bibliography=bibliography,
    )


def _prepare_pandoc_run(
    inputs: _CommandInputs,
    settings: PipelineOptions,
) -> tuple[tuple[str, ...], tuple[str, ...], int]:
    """Susun peran dan argv Pandoc, lalu jalankan proses untuk satu build."""
    roles = _section_roles(
        inputs.document,
        inputs.config,
        settings,
        inputs.citation.requested,
    )
    command = _pandoc_command(inputs, settings, roles)
    started = time.perf_counter()
    _run_pandoc(command, settings)
    return roles, command, _elapsed_ms(started)


def _prepare_package(
    package: PackagePort,
    intermediate: Path,
    config: DocumentConfig,
    roles: Sequence[str],
) -> dict[str, str]:
    """Buka package, pasang numbering/peran, lalu verifikasi sebelum commit."""
    _open_package(package, intermediate)
    _apply_heading_numbering(package, heading_num_id(config.heading_numbering))
    _apply_roles(package, roles)
    caption_labels = _caption_labels(config)
    _verify_package(package, caption_labels)
    return caption_labels


def _record_pandoc_version(
    settings: PipelineOptions,
    warnings: list[str],
) -> str:
    """Tentukan versi Pandoc dan tambahkan warning identitas ke daftar build."""
    version, version_warnings = _pandoc_identity(settings)
    warnings.extend(version_warnings)
    return version


def _manifest_factory(
    source_path: Path,
    destination: Path,
    pandoc_ms: int,
    version: str,
    warnings: Sequence[str],
) -> Callable[[Path, int], BuildManifest]:
    """Buat callback manifest yang mengisi path final dan durasi satu build."""

    def manifest_for(docx_temp: Path, package_ms: int) -> BuildManifest:
        """Bangun manifest dari DOCX sementara dengan path final."""
        return build_manifest_for(
            ManifestPaths(source_path, destination, docx_temp),
            pandoc_version=version,
            duration_ms={"pandoc": pandoc_ms, "package": package_ms},
            warnings=warnings,
        )

    return manifest_for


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
    _verify_reference_styles(reference)
    destination = Path(output)
    workspace = _workspace_path(destination, settings)
    _validate_images(document, source_path, reference, workspace)
    intermediate = intermediate_path(destination)
    try:
        materialized = _materialize_markdown(
            document,
            destination,
            reference,
            settings,
        )
        glossary = _read_glossary(_resolve_glossary(source_path, config.glossary))
        metadata = write_metadata_file(
            build_pandoc_metadata(config, glossary, document.front_matter)
        )
        try:
            inputs = _CommandInputs(
                document,
                config,
                source_path,
                reference,
                materialized,
                intermediate,
                metadata,
                resolve_citation_assets(document.front_matter, source_path, reference),
            )
            warnings = list(settings.warnings)
            roles, command, pandoc_ms = _prepare_pandoc_run(inputs, settings)
        finally:
            discard_metadata_file(metadata)
        package_started = time.perf_counter()
        caption_labels = _prepare_package(package, intermediate, config, roles)
        version = _record_pandoc_version(settings, warnings)
        manifest_for = _manifest_factory(
            source_path,
            destination,
            pandoc_ms,
            version,
            warnings,
        )
        manifest_path = _commit_outputs(
            package,
            destination,
            manifest_for,
            package_started,
            caption_labels,
        )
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
