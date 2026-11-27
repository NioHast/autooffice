"""Perintah ``check``: validasi Markdown/DOCX tanpa menulis output."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from .targets import InputKind

_PLANTUML_MESSAGE = (
    "fence plantuml tidak didukung; render diagram ke PNG lalu rujuk "
    "sebagai gambar, mis. ![Diagram](gambar/diagram.png)."
)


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
    """Validasi front matter, caption, alt text, heading, dan fence diagram."""
    from autooffice.docx.config.schema import validate_front_matter
    from autooffice.docx.errors import DocxNextError
    from autooffice.docx.validate import validate_markdown

    try:
        document = load_markdown_document(source)
        config = validate_front_matter(document.front_matter)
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
    findings.extend(
        _caption_prefix_findings(
            document.body,
            _caption_labels(
                config.captions.table_label,
                config.captions.figure_label,
                config.captions.equation_label,
            ),
            config.captions.enabled,
            source,
            line_offset,
        )
    )
    findings.extend(_plantuml_findings(document.body, source, line_offset))
    return CheckResult(
        source=source,
        kind=InputKind.MARKDOWN,
        targets=targets,
        findings=tuple(findings),
    )


def _caption_prefix_findings(
    body: str,
    labels: tuple[str, ...],
    captions_enabled: bool,
    source: Path,
    line_offset: int,
) -> tuple[Finding, ...]:
    """Tolak prefix label dan nomor pada caption yang benar-benar diproses build.

    Caption tabel hanya yang menempel pada tabel, sedangkan alt gambar hanya
    di luar sel tabel. Pemeriksaan dimulai dari Heading 1 bernomor pertama,
    sama seperti :func:`autooffice.docx.validate.validate_markdown`.
    """
    from autooffice.docx.caption_prefix import ENGLISH_LABELS, find_prefix
    from autooffice.docx.validate.captions import source_captions

    recognized = (*labels, *ENGLISH_LABELS)
    code = "CAPTION-TEXT-PREFIX" if captions_enabled else "PACKAGE-VERIFY"
    findings: list[Finding] = []
    for caption in source_captions(body):
        prefix = find_prefix(caption.text, recognized)
        if prefix is None:
            continue
        findings.append(
            _prefix_finding(
                caption.kind,
                caption.text,
                prefix,
                code,
                source,
                caption.line,
                line_offset,
            )
        )
    return tuple(findings)


def _caption_labels(
    table_label: str | None,
    figure_label: str | None,
    equation_label: str | None,
) -> tuple[str, ...]:
    """Label caption aktif dari front matter tanpa label kosong."""
    return tuple(label for label in (table_label, figure_label, equation_label) if label)


def _prefix_finding(
    kind: str,
    text: str,
    prefix: str,
    code: str,
    source: Path,
    index: int,
    line_offset: int,
) -> Finding:
    """Bangun temuan prefix caption dengan kode yang sama seperti build."""
    return Finding(
        severity="error",
        message=(
            f"caption {kind} '{text}' memuat prefix '{prefix}'; "
            "tulis judul saja tanpa label dan nomor"
        ),
        rule=code,
        file=str(source),
        line=index + 1 + line_offset,
    )


def _plantuml_findings(body: str, source: Path, line_offset: int) -> tuple[Finding, ...]:
    """Tolak fence PlantUML statis memakai deteksi yang sama dengan build."""
    from autooffice.docx.validate.assets import ASSET_CODE, _plantuml_fence_lines

    return tuple(
        Finding(
            severity="error",
            message=_PLANTUML_MESSAGE,
            rule=ASSET_CODE,
            file=str(source),
            line=line + line_offset,
        )
        for line in _plantuml_fence_lines(body)
    )


__all__ = [
    "CheckResult",
    "Finding",
    "check_markdown",
    "load_markdown_document",
]
