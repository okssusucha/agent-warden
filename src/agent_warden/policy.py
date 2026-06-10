"""The runtime policy gate: every tool call passes through here BEFORE it runs."""

from __future__ import annotations

from dataclasses import dataclass

from agent_warden.config import PolicySpec
from agent_warden.providers.base import ToolCall
from agent_warden.state import Run

ALLOW = "allow"
DENY = "deny"
NEEDS_APPROVAL = "needs_approval"


@dataclass
class Verdict:
    action: str  # ALLOW | DENY | NEEDS_APPROVAL
    reason: str = ""


def evaluate(call: ToolCall, policy: PolicySpec, run: Run) -> Verdict:
    if policy.allowed_tools is not None and call.tool not in policy.allowed_tools:
        return Verdict(DENY, f"tool {call.tool!r} is not in allowed_tools")
    if call.tool in policy.forbidden_tools:
        return Verdict(DENY, f"tool {call.tool!r} is forbidden by policy")
    if policy.max_tool_repeats is not None:
        count = run.executed_count(call.tool)
        if count >= policy.max_tool_repeats:
            return Verdict(
                DENY,
                f"tool {call.tool!r} already called {count}x"
                f" (limit {policy.max_tool_repeats}, possible loop)",
            )
    if call.tool in policy.require_approval:
        return Verdict(NEEDS_APPROVAL, f"tool {call.tool!r} requires human approval")
    return Verdict(ALLOW)
