"""Offline scripted provider — the zero-API-key default.

A script is a list of steps; each run consumes them in order. This makes
demos and tests fully deterministic and lets you exercise every policy path
(deny, approval, budgets) without a model.

    script:
      - tool: calculator
        args: {expression: "6 * 7"}
      - final: "The answer is 42."
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from agent_warden.providers.base import Decision, Provider, ToolCall


class ScriptedProvider(Provider):
    def __init__(self, script: list[dict[str, Any]]):
        self.script = list(script)
        self._cursor = 0

    @classmethod
    def from_file(cls, path: str | Path) -> ScriptedProvider:
        data = yaml.safe_load(Path(path).read_text()) or {}
        steps = data.get("script", data) if isinstance(data, dict) else data
        return cls(steps)

    def decide(
        self, task: str, transcript: list[str], tools: list[dict[str, Any]]
    ) -> Decision:
        if self._cursor >= len(self.script):
            return Decision(final="(script exhausted)")
        step = self.script[self._cursor]
        self._cursor += 1
        cost = float(step.get("cost_usd", 0.0))
        if "final" in step:
            return Decision(final=str(step["final"]), cost_usd=cost)
        return Decision(
            tool_call=ToolCall(tool=step["tool"], args=step.get("args", {})), cost_usd=cost
        )
