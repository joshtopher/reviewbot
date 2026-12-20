from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agentcall import AgentCallError, call_agent

APPROVE = "none"
# Built-in reasons used only when you pass evidence. "Prove it works before calling it done":
# a change whose own checks failed, or that brings no proof when proof is required, is
# rejected without spending an agent call.
EVIDENCE_FAILED = "evidence_failed"
NO_EVIDENCE = "no_evidence"


@dataclass(frozen=True)
class Evidence:
    """One thing the caller measured about the change, such as "tests pass" or "the scanner
    no longer reports it". It comes from running something, never from the author's word."""

    name: str
    passed: bool
    detail: str = ""

    def line(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        return f"- [{mark}] {self.name}" + (f": {self.detail}" if self.detail else "")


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


def build_prompt(
    code: str,
    report: str,
    reasons: Mapping[str, str],
    instructions: str,
    evidence: Sequence[Evidence] = (),
) -> str:
    reason_lines = "\n".join(f"- {key}: {desc}" for key, desc in reasons.items())
    prompt = (
        f"{instructions}\n\n"
        "Review the code and report below. Approve only if none of the rejection reasons apply.\n"
        f"If you reject, pick the single best reason code. If you approve, use '{APPROVE}'.\n"
        "Keep notes to two or three sentences that would help the author fix the problem.\n\n"
        f"Rejection reasons:\n{reason_lines}\n\n"
        f"<code>\n{code}\n</code>\n\n<report>\n{report}\n</report>\n"
    )
    if evidence:
        lines = "\n".join(e.line() for e in evidence)
        prompt += (
            "\n<evidence>\nThese checks were run on the change by the caller, not claimed by "
            "the author. They all passed. Use them, but judge the code yourself: passing checks "
            f"don't prove the change is right.\n{lines}\n</evidence>\n"
        )
    return prompt


SECOND_OPINION = (
    "You are a second reviewer. Another reviewer approved this change. Try hard to find a "
    "concrete way it is wrong, unsafe or breaks something. Approve only if you can't."
)


def review(
    code: str,
    report: str,
    *,
    reasons: Mapping[str, str],
    instructions: str = "You are a careful senior code reviewer.",
    evidence: Sequence[Evidence] | None = None,
    require_evidence: bool = False,
    second_opinion: bool = False,
    call: Callable[..., Any] = call_agent,
    **agent_kwargs: Any,
) -> Verdict:
    """Review code against your rejection reasons.

    evidence: checks you ran on the change. If any failed, the verdict is a rejection with
        reason "evidence_failed" and no agent is called.
    require_evidence: reject with reason "no_evidence" (no agent call) when evidence is empty.
    second_opinion: after an approval, a second reviewer tries to break the change; both must
        approve. One extra call, only on approvals. Worth it where mistakes are costly.
    """
    if not reasons:
        raise ValueError("reasons must name at least one rejection reason")
    evidence = list(evidence or [])
    failed = [e for e in evidence if not e.passed]
    if failed:
        return Verdict(
            approved=False,
            reason=EVIDENCE_FAILED,
            notes="Not proven: " + "; ".join(e.line()[2:] for e in failed),
        )
    if require_evidence and not evidence:
        return Verdict(
            approved=False,
            reason=NO_EVIDENCE,
            notes="No checks were run on this change, so it isn't proven to work.",
        )
    agent_kwargs.setdefault("tools", [])
    label = agent_kwargs.pop("label", "reviewbot")
    verdict = _one_review(code, report, reasons, instructions, evidence, call, label, agent_kwargs)
    if verdict.approved and second_opinion:
        second = _one_review(
            code,
            report,
            reasons,
            SECOND_OPINION,
            evidence,
            call,
            f"{label}-second",
            agent_kwargs,
        )
        cost = (verdict.cost_usd or 0) + (second.cost_usd or 0)
        if not second.approved:
            return Verdict(False, second.reason, "Second reviewer: " + second.notes, cost)
        return Verdict(True, None, verdict.notes, cost)
    return verdict


def _one_review(
    code: str,
    report: str,
    reasons: Mapping[str, str],
    instructions: str,
    evidence: Sequence[Evidence],
    call: Callable[..., Any],
    label: str,
    agent_kwargs: dict[str, Any],
) -> Verdict:
    result = call(
        build_prompt(code, report, reasons, instructions, evidence),
        schema=verdict_schema(reasons),
        label=label,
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
