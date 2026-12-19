import pytest
from agentcall import AgentCallError, AgentResult

from reviewbot import build_prompt, review, verdict_schema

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
