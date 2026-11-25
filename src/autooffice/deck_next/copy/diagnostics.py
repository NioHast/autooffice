"""Model diagnostic copy checker deck v2.

Diagnostic v2 memakai locator slide dan block, bukan key sinkronisasi seperti
engine lama. ``block_id`` kosong untuk teks yang tidak terikat satu block,
misalnya notes atau transkrip.
"""

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning"]


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """Satu temuan copy checker dengan locator slide dan block opsional."""

    rule: str
    severity: Severity
    slide_id: str
    block_id: str | None = None
    message: str = ""

    @property
    def locator(self) -> str:
        """Locator stabil untuk keluaran manusia dan allowlist."""
        if self.block_id is None:
            return self.slide_id
        return f"{self.slide_id}.{self.block_id}"

    def format(self) -> str:
        """Format satu baris untuk CLI dan pesan build."""
        return f"{self.locator} [{self.rule}]: {self.message}"


__all__ = ["Diagnostic", "Severity"]
