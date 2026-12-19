# reviewbot

A reviewer agent built on `agentcall`. You give it code, a report about that code, and your own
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
