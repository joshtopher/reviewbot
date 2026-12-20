"""Reviewer agent with caller-defined reason codes."""

from reviewbot.core import (
    EVIDENCE_FAILED,
    NO_EVIDENCE,
    Evidence,
    Verdict,
    build_prompt,
    review,
    verdict_schema,
)

__all__ = [
    "EVIDENCE_FAILED",
    "NO_EVIDENCE",
    "Evidence",
    "Verdict",
    "build_prompt",
    "review",
    "verdict_schema",
]
__version__ = "0.2.0"
