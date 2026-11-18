"""Error render PlantUML untuk engine DOCX generasi baru."""

from ..errors import DocxNextError

__all__ = ["PlantUmlError"]


class PlantUmlError(DocxNextError):
    """Kesalahan input atau render PlantUML yang aman ditampilkan ke pengguna."""

    def __init__(self, message: str, *, code: str = "PLANTUML") -> None:
        super().__init__(code, message)
