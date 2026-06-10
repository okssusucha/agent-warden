"""The agent loop with the warden in the middle.

decide → policy gate → (execute | deny | pause for human) → repeat

Denials are fed back to the model as observations so it can adapt; budget
violations stop the run; approval-gated calls persist the run and wait.
"""

from __future__ import annotations

import json
from typing import Any

from agent_warden.config import PolicySpec
from agent_warden.policy import ALLOW, DENY, NEEDS_APPROVAL, evaluate
from agent_warden.providers import (
    AnthropicProvider,
    OpenAIProvider,
    Provider,
    ScriptedProvider,
    ToolCall,
)
from agent_warden.state import (
    COMPLETED,
    FAILED,
    PAUSED,
    RUNNING,
    STOPPED_MAX_COST,
    STOPPED_MAX_STEPS,
    Run,
    RunStore,
)
from agent_warden.tools import Toolbox, builtin_toolbox, load_tools_file

MAX_RESULT_CHARS = 500


def build_provider(cfg: dict[str, Any]) -> Provider:
    kind = cfg.get("type", "scripted")
    if kind == "scripted":
        provider = ScriptedProvider(cfg.get("script", []))
        provider._cursor = int(cfg.get("cursor", 0))
        return provider
    if kind == "openai":
        return OpenAIProvider(model=cfg.get("model", "gpt-4o-mini"), base_url=cfg.get("base_url"))
    if kind == "anthropic":
        return AnthropicProvider(
            model=cfg.get("model", "claude-haiku-4-5"), base_url=cfg.get("base_url")
        )
    raise ValueError(f"unknown provider type {kind!r}")


def build_toolbox(run: Run) -> Toolbox:
    return load_tools_file(run.tools_file) if run.tools_file else builtin_toolbox()


class Warden:
    def __init__(self, store: RunStore | None = None):
        self.store = store or RunStore()

    def start(
        self,
        task: str,
        provider: dict[str, Any],
        policy: PolicySpec | None = None,
        tools_file: str | None = None,
    ) -> Run:
        run = Run(
            task=task,
            provider=provider,
            policy=(policy or PolicySpec()).model_dump(),
            tools_file=tools_file,
        )
        return self._drive(run)

    def resume(self, run_id: str, approve: bool) -> Run:
        run = self.store.load(run_id)
        if run.status != PAUSED or run.pending is None:
            raise ValueError(f"run {run_id} is not waiting for approval (status={run.status})")
        call = ToolCall(tool=run.pending["tool"], args=run.pending.get("args", {}))
        run.pending = None
        run.status = RUNNING
        toolbox = build_toolbox(run)
        if approve:
            run.record({"type": "approval", "tool": call.tool, "decision": "approved"})
            self._execute(run, toolbox, call)
        else:
            run.record({"type": "approval", "tool": call.tool, "decision": "denied"})
            run.transcript.append(
                f"Tool call {call.tool}({json.dumps(call.args)}) was DENIED by a human reviewer."
            )
        return self._drive(run)

    # -- internals -----------------------------------------------------------

    def _drive(self, run: Run) -> Run:
        try:
            provider = build_provider(run.provider)
            toolbox = build_toolbox(run)
            policy = PolicySpec.model_validate(run.policy)
            self._loop(run, provider, toolbox, policy)
        except Exception as exc:  # noqa: BLE001 - never lose the audit trail
            run.status = FAILED
            run.record({"type": "error", "message": str(exc)})
        self.store.save(run)
        return run

    def _loop(self, run: Run, provider: Provider, toolbox: Toolbox, policy: PolicySpec) -> None:
        while True:
            if policy.max_steps is not None and run.steps >= policy.max_steps:
                run.status = STOPPED_MAX_STEPS
                run.record({"type": "policy", "rule": "max_steps", "limit": policy.max_steps})
                return

            decision = provider.decide(run.task, run.transcript, toolbox.describe())
            run.steps += 1
            run.cost_usd += decision.cost_usd
            if isinstance(provider, ScriptedProvider):
                run.provider["cursor"] = provider._cursor

            if policy.max_cost_usd is not None and run.cost_usd > policy.max_cost_usd:
                run.status = STOPPED_MAX_COST
                run.record(
                    {"type": "policy", "rule": "max_cost_usd", "limit": policy.max_cost_usd}
                )
                return

            if decision.final is not None:
                run.status = COMPLETED
                run.final = decision.final
                run.record(
                    {"type": "message", "role": "assistant", "content": decision.final,
                     "cost_usd": decision.cost_usd}
                )
                return

            call = decision.tool_call
            assert call is not None
            verdict = evaluate(call, policy, run)

            if verdict.action == DENY:
                run.record({"type": "policy", "rule": "deny", "tool": call.tool,
                            "reason": verdict.reason})
                run.transcript.append(f"Tool call {call.tool} denied by policy: {verdict.reason}")
                continue

            if verdict.action == NEEDS_APPROVAL:
                run.pending = {"tool": call.tool, "args": call.args}
                run.status = PAUSED
                run.record({"type": "policy", "rule": "require_approval", "tool": call.tool})
                return

            assert verdict.action == ALLOW
            self._execute(run, toolbox, call, cost_usd=decision.cost_usd)

    def _execute(
        self, run: Run, toolbox: Toolbox, call: ToolCall, cost_usd: float = 0.0
    ) -> None:
        try:
            result = str(toolbox.get(call.tool).fn(**call.args))[:MAX_RESULT_CHARS]
        except Exception as exc:  # noqa: BLE001 - tool errors are observations
            result = f"ERROR: {exc}"
        run.record(
            {"type": "tool_call", "tool": call.tool, "args": call.args,
             "result": result, "cost_usd": cost_usd}
        )
        run.transcript.append(f"Called {call.tool}({json.dumps(call.args)}) -> {result}")
