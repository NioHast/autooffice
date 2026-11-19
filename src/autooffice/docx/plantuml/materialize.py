"""Materialisasi blok PlantUML menjadi Markdown dan PNG.

API publik :func:`render_plantuml` menerima Markdown, mengganti setiap code
fence PlantUML dengan gambar Markdown ``![caption](gambar/plantuml-<hash>.png)``,
menulis PNG ke ``<workspace>/gambar``, lalu menulis Markdown hasil ke
``<workspace>/document.md`` dan mengembalikan path berkas itu.
:func:`render_plantuml_text` menjalankan render yang sama tanpa menulis
Markdown, sehingga pemanggil dapat menggabungkan seluruh transformasi teks dan
menulis hasil akhir satu kali. Nomor ``Gambar bab.n`` tidak dibuat di sini;
filter caption DOCX yang memberi nomor per bab.

PNG yang sudah ada dipakai ulang tanpa memanggil PlantUML selama strukturnya
valid. Cache persisten opsional memakai kunci content-addressed yang memuat
opsi render, fingerprint executable, dan ``SOURCE_DATE_EPOCH``.
"""

from dataclasses import dataclass
from pathlib import Path

from .cache import (
    CacheKey,
    cached_png_for,
    copy_png_atomic,
    executable_fingerprint,
    find_cached_png,
    store_cached_png,
    validate_cache_dir,
)
from .constants import IMAGE_DIR
from .errors import PlantUmlError
from .extract import PlantUmlBlock, extract_blocks
from .hashing import cache_digest, render_hash
from .options import RenderOptions, RenderSettings, resolve_settings
from .png import discard_invalid_png, png_file_problem
from .render import render_png
from .tools import find_plantuml, missing_message

__all__ = ["render_plantuml", "render_plantuml_text", "write_markdown"]

_DEFAULT_ENDING = "\n"


@dataclass(frozen=True, slots=True)
class _BlockPlan:
    """Rencana penggantian satu blok tanpa menyentuh berkas."""

    block: PlantUmlBlock
    digest: str
    relative_path: str
    image_path: Path
    markdown: str


def _escape_alt_text(caption: str) -> str:
    return caption.replace("\\", "\\\\").replace("]", "\\]")


def _plan_blocks(
    blocks: list[PlantUmlBlock],
    base_dir: Path,
    options: RenderOptions,
) -> list[_BlockPlan]:
    plans: list[_BlockPlan] = []
    for block in blocks:
        digest = render_hash(block.code, options)
        filename = f"plantuml-{digest}.png"
        relative_path = f"{IMAGE_DIR}/{filename}"
        plans.append(
            _BlockPlan(
                block=block,
                digest=digest,
                relative_path=relative_path,
                image_path=base_dir / IMAGE_DIR / filename,
                markdown=f"![{_escape_alt_text(block.caption)}]({relative_path})",
            )
        )
    return plans


def _line_ending(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    if line.endswith("\r"):
        return "\r"
    return ""


def _default_line_ending(text: str) -> str:
    if "\r\n" in text:
        return "\r\n"
    if "\n" in text:
        return "\n"
    if "\r" in text:
        return "\r"
    return _DEFAULT_ENDING


def _replacement_ending(lines: list[str], block: PlantUmlBlock, default: str) -> str:
    """Line ending untuk baris pengganti; blok terakhir tanpa EOL tetap tanpa EOL."""

    ending = _line_ending(lines[block.start]) or default
    if block.end == len(lines) and not _line_ending(lines[block.end - 1]):
        return ""
    return ending


def _rewrite_markdown(text: str, plans: list[_BlockPlan]) -> str:
    """Ganti blok PlantUML dengan gambar Markdown tanpa mengubah baris lain."""

    if not plans:
        return text
    lines = text.splitlines(keepends=True)
    default_ending = _default_line_ending(text)
    pieces: list[str] = []
    cursor = 0
    for plan in sorted(plans, key=lambda item: item.block.start):
        block = plan.block
        if block.start < cursor or block.end < block.start:
            raise PlantUmlError(
                "Rencana penggantian PlantUML tumpang tindih.",
                code="PLANTUML-INPUT",
            )
        if block.end > len(lines):
            raise PlantUmlError(
                "Rencana penggantian PlantUML di luar batas berkas.",
                code="PLANTUML-INPUT",
            )
        pieces.extend(lines[cursor : block.start])
        ending = _replacement_ending(lines, block, default_ending)
        pieces.append(f"{block.container_prefix}{plan.markdown}{ending}")
        cursor = block.end
    pieces.extend(lines[cursor:])
    return "".join(pieces)


def _needs_render(plan: _BlockPlan) -> bool:
    """True bila PNG belum ada atau strukturnya tidak valid."""

    if not plan.image_path.is_file():
        return True
    if png_file_problem(plan.image_path) is None:
        return False
    discard_invalid_png(plan.image_path)
    return True


def _pending_plans(plans: list[_BlockPlan]) -> list[_BlockPlan]:
    """Deduplikasi blok dengan hash sama yang masih perlu dirender."""

    pending: dict[str, _BlockPlan] = {}
    for plan in plans:
        if _needs_render(plan):
            pending.setdefault(plan.digest, plan)
    return list(pending.values())


def _cache_key(
    plan: _BlockPlan,
    options: RenderOptions,
    settings: RenderSettings,
    fingerprint: dict[str, object] | None,
) -> CacheKey | None:
    """Bangun kunci cache penuh; ``None`` bila fingerprint tidak tersedia."""

    if fingerprint is None:
        return None
    return CacheKey(
        digest=cache_digest(
            plan.digest,
            options,
            fingerprint,
            settings.source_date_epoch,
        ),
        render_digest=plan.digest,
        options=options,
        fingerprint=fingerprint,
        source_date_epoch=settings.source_date_epoch,
    )


def _reuse_cache(
    plan: _BlockPlan,
    cache_root: Path,
    options: RenderOptions,
    settings: RenderSettings,
    fingerprint: dict[str, object] | None,
) -> bool:
    """Salin PNG dari cache ke workspace; ``True`` bila berhasil."""

    key = _cache_key(plan, options, settings, fingerprint)
    if key is None:
        cached = find_cached_png(
            cache_root,
            render_digest=plan.digest,
            options=options,
            source_date_epoch=settings.source_date_epoch,
        )
    else:
        cached = cached_png_for(cache_root, key)
    if cached is None:
        return False
    copy_png_atomic(cached, plan.image_path)
    return True


def _store_cache(
    plan: _BlockPlan,
    cache_root: Path,
    options: RenderOptions,
    settings: RenderSettings,
    fingerprint: dict[str, object] | None,
) -> None:
    """Simpan render baru ke cache bila fingerprint tersedia."""

    key = _cache_key(plan, options, settings, fingerprint)
    if key is not None:
        store_cached_png(plan.image_path, cache_root, key)


def _render_plans(plans: list[_BlockPlan], settings: RenderSettings) -> None:
    """Render semua plan yang belum memiliki PNG valid atau cache."""

    pending = _pending_plans(plans)
    if not pending:
        return
    options = RenderOptions() if settings.options is None else settings.options
    executable = find_plantuml(settings.plantuml)
    cache_root = validate_cache_dir(settings.cache_dir) if settings.cache_dir is not None else None
    fingerprint = executable_fingerprint(executable) if executable is not None else None
    unresolved: list[_BlockPlan] = []
    for plan in pending:
        if cache_root is not None and _reuse_cache(
            plan, cache_root, options, settings, fingerprint
        ):
            continue
        unresolved.append(plan)
    if not unresolved:
        return
    if executable is None:
        raise PlantUmlError(missing_message(settings.plantuml), code="PLANTUML-MISSING")
    for plan in unresolved:
        render_png(plan.block.code, plan.image_path, executable, options, settings.timeout)
        if cache_root is not None:
            _store_cache(plan, cache_root, options, settings, fingerprint)


def write_markdown(target: str | Path, text: str) -> None:
    """Tulis Markdown materialized dengan line ending LF."""

    path = Path(target)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise PlantUmlError(
            f"Gagal menulis Markdown materialized {path}: {exc}",
            code="PLANTUML-OUTPUT",
        ) from exc


def _render_plantuml_text(
    markdown: str,
    workspace: str | Path,
    settings: RenderSettings,
) -> str:
    """Render PNG PlantUML dan kembalikan Markdown hasil tanpa menulis berkas."""

    base_path = Path(workspace)
    if base_path.exists() and not base_path.is_dir():
        raise PlantUmlError(f"workspace bukan direktori: {base_path}", code="PLANTUML-OUTPUT")
    options = RenderOptions() if settings.options is None else settings.options
    blocks = extract_blocks(markdown, path=settings.path)
    plans = _plan_blocks(blocks, base_path, options)
    _render_plans(plans, settings)
    return _rewrite_markdown(markdown, plans)


def render_plantuml_text(
    markdown: str,
    workspace: str | Path,
    settings: RenderSettings | None = None,
    **overrides: object,
) -> str:
    """Render blok PlantUML dan kembalikan Markdown hasil tanpa menulisnya.

    ``workspace`` menjadi akar PNG (``workspace/gambar``). Seluruh transformasi
    teks terjadi di memori sehingga pemanggil dapat menulis materialized sekali
    setelah front matter dan marker section juga diproses. Dokumen tanpa blok
    PlantUML dikembalikan apa adanya tanpa mencari PlantUML.

    ``settings`` boleh dilengkapi override kata kunci seperti ``plantuml``,
    ``options``, ``cache_dir``, ``timeout``, ``path``, ``filename``, atau
    ``source_date_epoch``. ``PlantUmlError`` dengan kode ``PLANTUML-MISSING``
    dilempar bila blok perlu dirender tetapi PlantUML tidak ditemukan dan cache
    tidak menyediakan PNG yang cocok.
    """

    resolved = resolve_settings(settings, dict(overrides))
    return _render_plantuml_text(markdown, workspace, resolved)


def render_plantuml(
    markdown: str,
    workspace: str | Path,
    settings: RenderSettings | None = None,
    **overrides: object,
) -> Path:
    """Render blok PlantUML dan tulis Markdown materialized.

    ``workspace`` menjadi akar PNG (``workspace/gambar``) dan berkas Markdown
    hasil (``workspace/document.md`` secara bawaan). Nilai yang dikembalikan
    adalah path Markdown materialized. Dokumen tanpa blok PlantUML tetap
    ditulis apa adanya tanpa mencari PlantUML.

    ``settings`` boleh dilengkapi override kata kunci seperti ``plantuml``,
    ``options``, ``cache_dir``, ``timeout``, ``path``, ``filename``, atau
    ``source_date_epoch``. ``PlantUmlError`` dengan kode ``PLANTUML-MISSING``
    dilempar bila blok perlu dirender tetapi PlantUML tidak ditemukan dan cache
    tidak menyediakan PNG yang cocok.
    """

    resolved = resolve_settings(settings, dict(overrides))
    text = _render_plantuml_text(markdown, workspace, resolved)
    output = Path(workspace) / resolved.filename
    write_markdown(output, text)
    return output
