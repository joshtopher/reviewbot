from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from agentcall import AgentCallError, call_agent

APPROVE = "none"


@dataclass(frozen=True)
class Verdict:
    approved: bool
    reason: str | None
    notes: str
    cost_usd: float | None = None


def verdict_schema(reasons: Mapping[str, str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "approved": {"type": "boolean"},
            "reason": {"type": "string", "enum": [*reasons, APPROVE]},
            "notes": {"type": "string", "maxLength": 600},
        },
        "required": ["approved", "reason", "notes"],
        "additionalProperties": False,
    }


def build_prompt(code: str, report: str, reasons: Mapping[str, str], instructions: str) -> str:
    reason_lines = "\n".join(f"- {key}: {desc}" for key, desc in reasons.items())
    return (
        f"{instructions}\n\n"
        "Review the code and report below. Approve only if none of the rejection reasons apply.\n"
        f"If you reject, pick the single best reason code. If you approve, use '{APPROVE}'.\n"
        "Keep notes to two or three sentences that would help the author fix the problem.\n\n"
        f"Rejection reasons:\n{reason_lines}\n\n"
        f"<code>\n{code}\n</code>\n\n<report>\n{report}\n</report>\n"
    )


def review(
    code: str,
    report: str,
    *,
    reasons: Mapping[str, str],
    instructions: str = "You are a careful senior code reviewer.",
    call: Callable[..., Any] = call_agent,
    **agent_kwargs: Any,
) -> Verdict:
    if not reasons:
        raise ValueError("reasons must name at least one rejection reason")
    agent_kwargs.setdefault("tools", [])
    agent_kwargs.setdefault("label", "reviewbot")
    result = call(
        build_prompt(code, report, reasons, instructions),
        schema=verdict_schema(reasons),
        **agent_kwargs,
    )
    data = result.data
    approved = bool(data.get("approved"))
    reason = data.get("reason")
    if approved and reason not in (APPROVE, None):
        raise AgentCallError(f"reviewer approved but gave reason {reason!r}")
    if not approved and reason not in reasons:
        raise AgentCallError(f"reviewer rejected with unknown reason {reason!r}")
    return Verdict(
        approved=approved,
        reason=None if approved else reason,
        notes=str(data.get("notes", "")),
        cost_usd=result.cost_usd,
    )
