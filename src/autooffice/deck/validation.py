"""Satu jalur validasi input deck v2 untuk build, check, dan dry-run.

Urutan issue bersifat tetap dan dipakai semua pemanggil:

1. template contract (``assert_template``);
2. copy config dan copy checker;
3. transcript;
4. aset (``require_deck_assets``);
5. kualitas struktural (``check_flat``).

Transcript dibaca lebih dulu sebagai masukan copy checker agar diagnostic teks
transkrip tetap tersedia, tetapi kegagalan parser-nya dilaporkan pada langkah 3
supaya error copy tetap muncul lebih dulu.
"""

from dataclasses import dataclass
from pathlib import Path

from .assets import require_deck_assets
from .copy import Diagnostic, check_copy, load_copy_config_for_deck
from .copy.config import copy_config_path
from .errors import DECK_INPUT, DeckError
from .model.ir import DeckIR
from .quality import check_flat
from .template.contract import assert_template
from .transcript import load_transcript
from .transcript.parser import transcript_path


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Satu temuan validasi input dengan kode, pesan, path, dan severity."""

    code: str
    message: str
    path: str | None
    severity: str


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Hasil validasi input deck tanpa efek samping.

    ``issues`` hanya memuat error agar ``require_valid_deck`` punya urutan
    stabil; diagnostic copy lengkap tetap tersedia untuk dicetak CLI.
    """

    issues: tuple[ValidationIssue, ...]
    warnings: tuple[str, ...]
    diagnostics: tuple[Diagnostic, ...] = ()
    transcript_file: Path | None = None

    @property
    def has_errors(self) -> bool:
        """True bila ada minimal satu issue berperingkat error."""
        return any(issue.severity == "error" for issue in self.issues)


def validate_deck_inputs(
    deck: DeckIR,
    source: str | Path,
    *,
    theme: str | None = None,
) -> ValidationResult:
    """Validasi input deck dengan urutan template, copy, transcript, lalu aset."""
    source_path = Path(source)
    selected_theme = theme if theme is not None else deck.theme_name
    issues: list[ValidationIssue] = []
    warnings: list[str] = []
    diagnostics: tuple[Diagnostic, ...] = ()
    transcript_file: Path | None = None

    try:
        assert_template(selected_theme)
    except DeckError as error:
        issues.append(_issue(error))

    copy_config = None
    try:
        copy_config = load_copy_config_for_deck(source_path)
    except DeckError as error:
        issues.append(_issue(error))

    transcript = None
    transcript_error: DeckError | None = None
    candidate_transcript = transcript_path(source_path)
    if candidate_transcript.exists():
        try:
            transcript = load_transcript(
                candidate_transcript,
                [slide.slide_id for slide in deck.slides],
            )
            transcript_file = candidate_transcript
        except DeckError as error:
            transcript_error = error

    if copy_config is not None:
        try:
            diagnostics = check_copy(deck, copy_config, transcript=transcript)
        except DeckError as error:
            issues.append(_issue(error))
        else:
            copy_errors = tuple(
                diagnostic for diagnostic in diagnostics if diagnostic.severity == "error"
            )
            if copy_errors:
                copy_file = copy_config_path(source_path)
                issues.append(
                    ValidationIssue(
                        code=DECK_INPUT,
                        message="copy checker menemukan error: "
                        + "; ".join(diagnostic.format() for diagnostic in copy_errors),
                        path=str(copy_file if copy_file.exists() else source_path),
                        severity="error",
                    )
                )
            warnings.extend(
                f"copy {diagnostic.format()}"
                for diagnostic in diagnostics
                if diagnostic.severity == "warning"
            )

    if transcript_error is not None:
        issues.append(_issue(transcript_error))

    try:
        require_deck_assets(deck, source_path)
    except DeckError as error:
        issues.append(_issue(error))

    issues.extend(
        ValidationIssue(
            code=issue.code,
            message=issue.message,
            path=issue.path,
            severity="error",
        )
        for issue in check_flat(deck)
    )

    return ValidationResult(
        issues=tuple(issues),
        warnings=tuple(warnings),
        diagnostics=diagnostics,
        transcript_file=transcript_file,
    )


def require_valid_deck(
    deck: DeckIR,
    source: str | Path,
    *,
    theme: str | None = None,
) -> ValidationResult:
    """Kembalikan hasil validasi atau lempar issue error pertama sebagai DeckError."""
    result = validate_deck_inputs(deck, source, theme=theme)
    for issue in result.issues:
        if issue.severity == "error":
            raise DeckError(
                issue.code,
                issue.message,
                path=issue.path if issue.path is not None else str(source),
            )
    return result


def _issue(error: DeckError) -> ValidationIssue:
    """Ubah DeckError domain menjadi issue validasi."""
    return ValidationIssue(
        code=error.code,
        message=error.message,
        path=error.path,
        severity="error",
    )


__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "require_valid_deck",
    "validate_deck_inputs",
]
