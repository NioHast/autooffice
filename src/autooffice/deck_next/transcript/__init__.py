"""Parser dan model ``transcripts.md`` opsional untuk deck v2."""

from .model import TranscriptIR, TranscriptProse, TranscriptSection
from .parser import (
    TranscriptError,
    load_transcript,
    parse_transcript,
    parse_transcript_file,
    transcript_path,
)
from .writer import write_transcript_copy

__all__ = [
    "TranscriptError",
    "TranscriptIR",
    "TranscriptProse",
    "TranscriptSection",
    "load_transcript",
    "parse_transcript",
    "parse_transcript_file",
    "transcript_path",
    "write_transcript_copy",
]
