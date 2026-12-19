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
