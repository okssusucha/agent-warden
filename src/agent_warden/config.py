"""Policy specification: what an agent may do, and what needs a human.

The vocabulary is deliberately shared with llm-canary's trace policies, so
the same rules you enforce at runtime here can be re-checked offline in CI.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class PolicySpec(BaseModel):
    max_steps: int | None = 20
    max_cost_usd: float | None = None
    allowed_tools: list[str] | None = None
    forbidden_tools: list[str] = Field(default_factory=list)
    require_approval: list[str] = Field(default_factory=list)
    max_tool_repeats: int | None = None


def load_policy(path: str | Path) -> PolicySpec:
    data = yaml.safe_load(Path(path).read_text()) or {}
    return PolicySpec.model_validate(data)
