# reviewbot

A reviewer agent built on [`agentcall`](https://github.com/joshtopher/agent-toolkit/tree/main/packages/agentcall) from agent-toolkit. You give it code, a report about that code, and your own
list of rejection reasons. It returns a `Verdict`: approved, or rejected with exactly one of
your reason codes and a short note. The agent gets no tools, so it can only read what you pass.

```python
from reviewbot import review

verdict = review(
    code=open("candidate.py").read(),
    report="Held-out Sharpe 0.9 vs 0.7 for buy-and-hold, 34 trades.",
    reasons={
        "lookahead_bias": "uses information from the future",
        "messy_code": "hard to read or maintain",
    },
    instructions="You review trading strategies before they reach a paper account.",
    cost_log="runs/agent_costs.jsonl",
)
print(verdict.approved, verdict.reason, verdict.notes)
```

Any extra keyword arguments go straight to `agentcall.call_agent` (for example `daily_cap`).

## Prove it works

Borrowed from [pstack](https://github.com/cursor/plugins)'s rule that "done" needs proof, not the
author's word. Pass what you measured on the change as `evidence`:

```python
from reviewbot import Evidence, review

verdict = review(
    code=diff,
    report="Removes two unused functions.",
    reasons={"still_used": "removed something that is still used"},
    evidence=[
        Evidence("tests pass", True, "41 passed"),
        Evidence("dead-code check re-run", True, "2 of 2 findings gone, 0 new"),
    ],
    require_evidence=True,
    second_opinion=True,
)
```

- Any failed check: rejected with reason `evidence_failed`, and no agent call is spent.
- `require_evidence=True` and no evidence: rejected with reason `no_evidence`.
- Passing checks go into the prompt as measured facts. The reviewer still judges the code.
- `second_opinion=True`: after an approval, a second reviewer tries to break the change, and
  both must approve. One extra call, only on approvals.

- `sorted_findings=True`: the verdict also lists every problem it saw as `must_fix`,
  `worth_a_look` or `minor` (`verdict.findings`, `verdict.must_fix`), so a fixer can skip the
  small stuff. Same single call. An approval with a `must_fix` finding is refused as invalid.

All of these are off by default, so existing callers behave exactly as before.

## Install

```toml
[project]
dependencies = ["jf-reviewbot"]

[tool.uv.sources]
jf-reviewbot = { git = "https://github.com/joshtopher/reviewbot", rev = "<commit>" }
```

It needs Claude Code installed and signed in, because each review is one `claude -p` call.

## Used by

- [agent-trading-desk](https://github.com/joshtopher/agent-trading-desk): reviews each AI-written
  trading strategy before it can be approved.

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
```
