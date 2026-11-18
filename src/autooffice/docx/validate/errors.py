"""Error validasi Markdown untuk engine DOCX generasi baru."""

from collections.abc import Sequence
from pathlib import Path

from ..errors import DocxNextError

__all__ = ["BODY_ORDER_CODE", "CAPTION_CODE", "ValidationError"]

BODY_ORDER_CODE = "CFG-BODY-ORDER"
CAPTION_CODE = "VAL-CAPTION"


def _render_report(report: object) -> str:
    """Render temuan memakai ``render`` bila tersedia, atau ``str``."""

    render = getattr(report, "render", None)
    if callable(render):
        return str(render())
    return str(report)


def _report_code(report: object) -> str:
    """Kode error temuan; caption menjadi default untuk temuan lama."""

    code = getattr(report, "code", None)
    return code if isinstance(code, str) else CAPTION_CODE


def _caption_message(location: str, details: str) -> str:
    return (
        f"{location}caption Markdown tidak valid:\n{details}\n"
        "Tambahkan ': Judul tabel' pada tabel (atau marker tabel transparan/"
        "tanpa caption) dan alt text pada gambar."
    )


def _body_order_message(location: str, details: str) -> str:
    return (
        f"{location}urutan heading body tidak valid:\n{details}\n"
        "Mulai body dengan Heading 1 sebelum Heading 2/3."
    )


class ValidationError(DocxNextError):
    """Markdown tidak memenuhi aturan caption atau urutan heading body."""

    def __init__(
        self,
        path: Path | None,
        reports: Sequence[object],
        *,
        line_offset: int = 0,
    ) -> None:
        self.path = path
        self.reports = tuple(reports)
        self.line_offset = line_offset
        details = "\n".join(f"- {_render_report(report)}" for report in self.reports)
        location = f"{path}: " if path is not None else ""
        code = (
            BODY_ORDER_CODE
            if any(_report_code(report) == BODY_ORDER_CODE for report in self.reports)
            else CAPTION_CODE
        )
        if code == BODY_ORDER_CODE:
            message = _body_order_message(location, details)
        else:
            message = _caption_message(location, details)
        super().__init__(code, message)
