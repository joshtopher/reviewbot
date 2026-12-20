import pytest
from agentcall import AgentCallError, AgentResult

from reviewbot import (
    EVIDENCE_FAILED,
    NO_EVIDENCE,
    Evidence,
    build_prompt,
    review,
    verdict_schema,
)

REASONS = {"lookahead_bias": "uses the future", "messy_code": "hard to read"}


def fake_call(data):
    seen = {}

    def call(prompt, **kwargs):
        seen["prompt"], seen["kwargs"] = prompt, kwargs
        return AgentResult(data=data, cost_usd=0.02, duration_s=1.0, attempts=1)

    call.seen = seen
    return call


def test_schema_enum_includes_reasons_and_none():
    assert verdict_schema(REASONS)["properties"]["reason"]["enum"] == [
        "lookahead_bias",
        "messy_code",
        "none",
    ]


def test_prompt_contains_inputs():
    prompt = build_prompt("x = 1", "report text", REASONS, "Be strict.")
    assert "x = 1" in prompt and "report text" in prompt and "lookahead_bias" in prompt


def test_reject_with_reason():
    call = fake_call({"approved": False, "reason": "lookahead_bias", "notes": "shift(-1)"})
    verdict = review("code", "report", reasons=REASONS, call=call)
    assert not verdict.approved and verdict.reason == "lookahead_bias"
    assert call.seen["kwargs"]["tools"] == []


def test_approve():
    verdict = review(
        "c",
        "r",
        reasons=REASONS,
        call=fake_call({"approved": True, "reason": "none", "notes": "ok"}),
    )
    assert verdict.approved and verdict.reason is None


def test_bad_reason_raises():
    with pytest.raises(AgentCallError):
        review(
            "c",
            "r",
            reasons=REASONS,
            call=fake_call({"approved": False, "reason": "vibes", "notes": ""}),
        )


def test_failed_evidence_rejects_without_agent_call():
    def call(prompt, **kwargs):
        raise AssertionError("no agent call expected")

    verdict = review(
        "c",
        "r",
        reasons=REASONS,
        evidence=[Evidence("tests pass", True), Evidence("scanner clean", False, "2 left")],
        call=call,
    )
    assert not verdict.approved and verdict.reason == EVIDENCE_FAILED
    assert "scanner clean: 2 left" in verdict.notes


def test_require_evidence():
    verdict = review("c", "r", reasons=REASONS, require_evidence=True, call=None)
    assert verdict.reason == NO_EVIDENCE


def test_passing_evidence_goes_in_prompt():
    call = fake_call({"approved": True, "reason": "none", "notes": "ok"})
    verdict = review("c", "r", reasons=REASONS, evidence=[Evidence("tests pass", True)], call=call)
    assert verdict.approved
    assert "[PASS] tests pass" in call.seen["prompt"] and "<evidence>" in call.seen["prompt"]


def test_no_evidence_prompt_unchanged():
    assert "<evidence>" not in build_prompt("c", "r", REASONS, "x")


def test_second_opinion_can_veto():
    answers = [
        {"approved": True, "reason": "none", "notes": "fine"},
        {"approved": False, "reason": "messy_code", "notes": "breaks X"},
    ]
    labels = []

    def call(prompt, **kwargs):
        labels.append(kwargs["label"])
        return AgentResult(data=answers.pop(0), cost_usd=0.01, duration_s=1, attempts=1)

    verdict = review("c", "r", reasons=REASONS, second_opinion=True, call=call)
    assert not verdict.approved and verdict.reason == "messy_code"
    assert verdict.notes.startswith("Second reviewer") and labels == [
        "reviewbot",
        "reviewbot-second",
    ]


def test_second_opinion_skipped_on_reject():
    call = fake_call({"approved": False, "reason": "messy_code", "notes": "no"})
    verdict = review("c", "r", reasons=REASONS, second_opinion=True, call=call)
    assert verdict.reason == "messy_code"


def test_sorted_findings_off_by_default():
    assert "findings" not in verdict_schema(REASONS)["properties"]
    assert "must_fix" not in build_prompt("c", "r", REASONS, "x")


def test_sorted_findings():
    call = fake_call(
        {
            "approved": False,
            "reason": "messy_code",
            "notes": "rename",
            "findings": [
                {"severity": "must_fix", "issue": "x is misleading"},
                {"severity": "minor", "issue": "long line"},
            ],
        }
    )
    verdict = review("c", "r", reasons=REASONS, sorted_findings=True, call=call)
    assert [f.issue for f in verdict.must_fix] == ["x is misleading"]
    assert len(verdict.findings) == 2
    assert "must_fix" in call.seen["prompt"]
    assert "findings" in call.seen["kwargs"]["schema"]["required"]


def test_approve_with_must_fix_raises():
    call = fake_call(
        {
            "approved": True,
            "reason": "none",
            "notes": "ok",
            "findings": [{"severity": "must_fix", "issue": "bug"}],
        }
    )
    with pytest.raises(AgentCallError):
        review("c", "r", reasons=REASONS, sorted_findings=True, call=call)
