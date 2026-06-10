"""Real model providers (OpenAI / Anthropic) with native tool calling."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx

from agent_warden.providers.base import Decision, Provider, ToolCall

TIMEOUT = 120.0

SYSTEM = """\
You are an agent that completes the user's task by calling tools.
Call one tool at a time. When the task is complete, answer in plain text.
If a tool call is denied by policy, adapt or finish with what you have."""

# rough USD per 1M tokens (input, output) for cost accounting
PRICES = {"gpt-4o-mini": (0.15, 0.60), "gpt-4o": (2.5, 10.0), "claude-haiku": (0.8, 4.0)}


def _price(model: str, tokens_in: int, tokens_out: int) -> float:
    for prefix, (p_in, p_out) in PRICES.items():
        if model.startswith(prefix):
            return (tokens_in * p_in + tokens_out * p_out) / 1_000_000
    return (tokens_in * 1.0 + tokens_out * 2.0) / 1_000_000


def _messages(task: str, transcript: list[str]) -> list[dict[str, str]]:
    content = f"Task: {task}"
    if transcript:
        content += "\n\nProgress so far:\n" + "\n".join(transcript)
        content += "\n\nDecide the next step."
    return [{"role": "user", "content": content}]


class OpenAIProvider(Provider):
    def __init__(self, model: str = "gpt-4o-mini", base_url: str | None = None):
        self.model = model
        self.base_url = base_url or "https://api.openai.com/v1"

    def decide(
        self, task: str, transcript: list[str], tools: list[dict[str, Any]]
    ) -> Decision:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set (use --script for offline runs)")
        tool_defs = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": {
                        "type": "object",
                        "properties": {
                            k: {"type": "string", "description": v}
                            for k, v in t["params"].items()
                        },
                        "required": list(t["params"]),
                    },
                },
            }
            for t in tools
        ]
        resp = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": self.model,
                "messages": [{"role": "system", "content": SYSTEM}]
                + _messages(task, transcript),
                "tools": tool_defs,
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        usage = data.get("usage", {})
        cost = _price(
            self.model, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        )
        message = data["choices"][0]["message"]
        calls = message.get("tool_calls") or []
        if calls:
            fn = calls[0]["function"]
            return Decision(
                tool_call=ToolCall(tool=fn["name"], args=json.loads(fn["arguments"] or "{}")),
                cost_usd=cost,
            )
        return Decision(final=message.get("content") or "", cost_usd=cost)


class AnthropicProvider(Provider):
    def __init__(self, model: str = "claude-haiku-4-5", base_url: str | None = None):
        self.model = model
        self.base_url = base_url or "https://api.anthropic.com"

    def decide(
        self, task: str, transcript: list[str], tools: list[dict[str, Any]]
    ) -> Decision:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set (use --script for offline runs)")
        tool_defs = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": {
                    "type": "object",
                    "properties": {
                        k: {"type": "string", "description": v} for k, v in t["params"].items()
                    },
                    "required": list(t["params"]),
                },
            }
            for t in tools
        ]
        resp = httpx.post(
            f"{self.base_url}/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            json={
                "model": self.model,
                "max_tokens": 1024,
                "system": SYSTEM,
                "messages": _messages(task, transcript),
                "tools": tool_defs,
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        usage = data.get("usage", {})
        cost = _price(self.model, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
        for block in data.get("content", []):
            if block.get("type") == "tool_use":
                return Decision(
                    tool_call=ToolCall(tool=block["name"], args=block.get("input", {})),
                    cost_usd=cost,
                )
        text = "".join(b.get("text", "") for b in data.get("content", []))
        return Decision(final=text, cost_usd=cost)
