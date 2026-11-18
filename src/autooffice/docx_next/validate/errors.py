"""Error validasi caption untuk engine DOCX generasi baru."""

from collections.abc import Sequence
from pathlib import Path

from ..errors import DocxNextError

__all__ = ["ValidationError"]


def _render_report(report: object) -> str:
    """Render temuan memakai ``render`` bila tersedia, atau ``str``."""

    render = getattr(report, "render", None)
    if callable(render):
        return str(render())
    return str(report)


class ValidationError(DocxNextError):
    """Caption tabel atau alt text gambar tidak memenuhi aturan Markdown."""

    def __init__(
        self,
        path: Path | None,
        reports: Sequence[object],
        *,
        line_offset: int = 0,
    ) -> None:
        details = "\n".join(f"- {_render_report(report)}" for report in reports)
        location = f"{path}: " if path is not None else ""
        message = (
            f"{location}caption Markdown tidak valid:\n{details}\n"
            "Tambahkan ': Judul tabel' pada tabel (atau marker tabel transparan/"
            "tanpa caption) dan alt text pada gambar."
        )
        super().__init__("VAL-CAPTION", message)
        self.path = path
        self.reports = tuple(reports)
        self.line_offset = line_offset
