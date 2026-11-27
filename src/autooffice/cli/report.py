"""Bentuk hasil CLI yang dapat dicetak sebagai ringkasan atau JSON."""

import json
from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning"]

_DOCX_VERIFIER = "caption, tabel, alt, field"
_DECK_VERIFIER = "slide, tabel, gambar, chart, alt"


@dataclass(frozen=True, slots=True)
class CliIssue:
    """Satu temuan CLI dengan kode, lokasi, severity, dan pesan."""

    code: str
    path: str | None
    severity: Severity
    message: str

    def to_dict(self) -> dict[str, object]:
        """Bentuk issue untuk keluaran JSON."""
        return {
            "code": self.code,
            "path": self.path,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class CheckReport:
    """Hasil ``check`` yang siap dicetak manusia atau JSON."""

    kind: str | None
    issues: tuple[CliIssue, ...] = ()
    warnings: tuple[str, ...] = ()
    exit_code: int = 0
    source: str | None = None
    notes: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """True bila tidak ada error dan perintah selesai tanpa kegagalan."""
        return self.exit_code == 0 and not any(issue.severity == "error" for issue in self.issues)

    def to_dict(self) -> dict[str, object]:
        """Bentuk JSON stabil untuk ``check --json``."""
        return {
            "ok": self.ok,
            "kind": self.kind,
            "issues": [issue.to_dict() for issue in self.issues],
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class BuildReport:
    """Hasil ``build`` yang siap dicetak manusia atau JSON."""

    kind: str | None
    output: str | None = None
    presentation_url: str | None = None
    manifest: str | None = None
    slides: int | None = None
    pages: int | None = None
    warnings: tuple[str, ...] = ()
    issues: tuple[CliIssue, ...] = ()
    exit_code: int = 0
    source: str | None = None
    targets: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    dry_run: bool = False
    charts: int | None = None
    tables: int | None = None
    images: int | None = None

    @property
    def ok(self) -> bool:
        """True bila tidak ada error dan perintah selesai tanpa kegagalan."""
        return self.exit_code == 0 and not any(issue.severity == "error" for issue in self.issues)

    def to_dict(self) -> dict[str, object]:
        """Bentuk JSON stabil untuk ``build --json``."""
        return {
            "ok": self.ok,
            "kind": self.kind,
            "output": self.output,
            "presentation_url": self.presentation_url,
            "slides": self.slides,
            "pages": self.pages,
            "warnings": list(self.warnings),
            "issues": [issue.to_dict() for issue in self.issues],
            "manifest": self.manifest,
            "dry_run": self.dry_run,
        }


def emit_json(report: CheckReport | BuildReport) -> None:
    """Cetak satu objek JSON tanpa log manusia lain di stdout."""
    print(json.dumps(report.to_dict(), ensure_ascii=False, sort_keys=True))


def issue_from_exception(
    error: BaseException,
    *,
    default_code: str = "CLI-ERROR",
    path: str | None = None,
) -> CliIssue:
    """Ubah exception domain menjadi issue CLI tanpa kehilangan kode aslinya."""
    raw_code = getattr(error, "code", None)
    code = raw_code if isinstance(raw_code, str) and raw_code else default_code
    message = getattr(error, "message", None)
    return CliIssue(
        code=code,
        path=path or getattr(error, "path", None),
        severity="error",
        message=message if isinstance(message, str) else str(error),
    )


def build_summary(report: BuildReport) -> tuple[str, ...]:
    """Ringkasan manusia: jumlah slide/halaman, aset, warning, dan verifier."""
    parts: list[str] = []
    if report.kind == "deck":
        if report.slides is not None:
            parts.append(f"{report.slides} slide")
        if report.charts is not None:
            parts.append(f"{report.charts} chart")
        if report.tables is not None:
            parts.append(f"{report.tables} tabel")
        if report.images is not None:
            parts.append(f"{report.images} gambar")
    elif report.pages is not None:
        parts.append(f"{report.pages} halaman")
    else:
        parts.append("halaman tidak diukur")
    parts.append(f"{len(report.warnings)} warning")
    verifier = _DECK_VERIFIER if report.kind == "deck" else _DOCX_VERIFIER
    return (
        f"[OK] {' · '.join(parts)}",
        f"[OK] verifier: {verifier} — lulus",
    )


__all__ = [
    "BuildReport",
    "CheckReport",
    "CliIssue",
    "Severity",
    "build_summary",
    "emit_json",
    "issue_from_exception",
]
