"""Hash stabil untuk isi PlantUML, opsi render, dan cache persisten."""

import hashlib
import json
from collections.abc import Mapping

from .constants import CACHE_FORMAT, HASH_LENGTH
from .options import RenderOptions

__all__ = ["normalize_code", "render_hash"]


def normalize_code(code: str) -> str:
    """Samakan line ending, buang baris kosong di ekor, dan akhiri satu newline."""

    normalized = code.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def render_hash(
    code: str,
    options: RenderOptions | None = None,
) -> str:
    """Hash isi PlantUML dan opsi render; stabil untuk isi yang sama."""

    render_options = RenderOptions() if options is None else options
    payload = json.dumps(
        {
            "code": normalize_code(code),
            "options": render_options.as_dict(),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:HASH_LENGTH]


def cache_digest(
    render_digest: str,
    options: RenderOptions,
    fingerprint: Mapping[str, object],
    source_date_epoch: str,
) -> str:
    """Hash cache penuh dari hash render, opsi, fingerprint, dan epoch."""

    payload = {
        "format": CACHE_FORMAT,
        "render_hash": render_digest,
        "options": options.as_dict(),
        "fingerprint": dict(fingerprint),
        "source_date_epoch": source_date_epoch,
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
