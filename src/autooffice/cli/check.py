"""Perintah ``check``: validasi Markdown/DOCX tanpa menulis output."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .targets import InputKind


@dataclass(frozen=True, slots=True)
class Finding:
    """Satu temuan check yang siap dicetak CLI."""

    severity: Literal["error", "warning"]
    message: str
    rule: str = "check"
    key: str | None = None
    file: str | None = None
    line: int | None = None
    hint: str | None = None

    def format(self) -> str:
        """Format satu baris dengan lokasi, key, dan hint bila tersedia."""
        location = self.file or "<input>"
        if self.line is not None:
            location = f"{location}:{self.line}"
        key = f" [{self.key}]" if self.key is not None else ""
        hint = f" Hint: {self.hint}" if self.hint is not None else ""
        return f"{location}: {self.severity}: {self.message} [{self.rule}]{key}{hint}"


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Hasil check satu input beserta target yang diminta."""

    source: Path
    kind: InputKind
    targets: tuple[str, ...]
    findings: tuple[Finding, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """True bila tidak ada temuan berperingkat error (warning tidak memblokir)."""
        return self.error_count == 0

    @property
    def error_count(self) -> int:
        """Jumlah temuan berperingkat error."""
        return sum(1 for finding in self.findings if finding.severity == "error")


def load_markdown_document(source: Path) -> Any:
    """Baca dan validasi ``document.md`` memakai API domain DOCX.

    Fungsi ini tidak menjalankan Pandoc. Front matter divalidasi oleh skema
    engine, sedangkan isi Markdown divalidasi terpisah oleh
    :func:`autooffice.docx.validate.validate_markdown`.
    """
    from autooffice.docx.config.schema import validate_front_matter
    from autooffice.docx.document import read_document

    document = read_document(source)
    validate_front_matter(document.front_matter)
    return document


def check_markdown(
    source: Path,
    targets: tuple[str, ...],
) -> CheckResult:
    """Validasi front matter, caption, alt text, dan urutan heading body."""
    from autooffice.docx.errors import DocxNextError
    from autooffice.docx.validate import validate_markdown

    try:
        document = load_markdown_document(source)
    except DocxNextError as exc:
        return CheckResult(
            source=source,
            kind=InputKind.MARKDOWN,
            targets=targets,
            findings=(
                Finding(
                    severity="error",
                    message=exc.message,
                    rule=exc.code,
                    file=str(source),
                ),
            ),
        )

    line_offset = document.source.count("\n", 0, document.body_start)
    issues = validate_markdown(document.body, path=source, line_offset=line_offset)
    findings = [
        Finding(
            severity="error",
            message=f"{issue.kind} {issue.message}",
            rule=issue.code,
            file=str(source),
            line=issue.line,
        )
        for issue in issues
    ]
    return CheckResult(
        source=source,
        kind=InputKind.MARKDOWN,
        targets=targets,
        findings=tuple(findings),
    )


__all__ = [
    "CheckResult",
    "Finding",
    "check_markdown",
    "load_markdown_document",
]
