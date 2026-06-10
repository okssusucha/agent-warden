"""Provider protocol: given the task so far, decide the next action."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class Decision:
    """Either a tool call to make, or a final answer."""

    tool_call: ToolCall | None = None
    final: str | None = None
    cost_usd: float = 0.0


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class Provider(ABC):
    @abstractmethod
    def decide(
        self, task: str, transcript: list[str], tools: list[dict[str, Any]]
    ) -> Decision: ...
