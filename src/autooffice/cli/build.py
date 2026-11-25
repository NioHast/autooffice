"""Orkestrasi build CLI untuk Markdown/DOCX.

Modul domain diimpor di dalam fungsi yang membutuhkannya sehingga
``--help``/``--version`` tidak menyentuh Pandoc atau renderer.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from . import CliError
from .outputs import resolve_output_directory
from .targets import MD_TARGETS, InputKind


@dataclass(frozen=True, slots=True)
class BuildOutcome:
    """Hasil satu build atau rencana dry-run yang siap dicetak CLI."""

    source: Path
    kind: InputKind
    targets: tuple[str, ...]
    files: tuple[Path, ...] = ()
    warnings: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    dry_run: bool = False


def build_markdown(
    input: Path,
    targets: Sequence[str],
    out: Path | None = None,
    keep: bool = False,
    dry_run: bool = False,
) -> BuildOutcome:
    """Bangun DOCX dari ``document.md`` dengan engine DOCX."""
    requested = _validated_targets(targets, MD_TARGETS, "markdown")
    if out is not None:
        out = resolve_output_directory(input, out)

    from .docx_build import build_document

    return build_document(
        input,
        requested,
        out=out,
        keep=keep,
        dry_run=dry_run,
    )


def _validated_targets(
    targets: Sequence[str],
    allowed: tuple[str, ...],
    label: str,
) -> tuple[str, ...]:
    requested = tuple(targets)
    if not requested:
        raise CliError(
            "minimal satu target diperlukan",
            code="CLI-TARGET-MISSING",
            exit_code=2,
        )
    invalid = sorted(set(requested) - set(allowed))
    if invalid:
        raise CliError(
            f"target tidak valid untuk input {label}: {', '.join(invalid)}; "
            f"pilihan: {', '.join(allowed)}",
            code="CLI-TARGET-INVALID",
            exit_code=2,
        )
    return requested


__all__ = [
    "BuildOutcome",
    "build_markdown",
]
