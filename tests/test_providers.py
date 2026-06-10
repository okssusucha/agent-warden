import json

import pytest
import respx
from httpx import Response

from agent_warden.providers.offline import ScriptedProvider
from agent_warden.providers.remote import AnthropicProvider, OpenAIProvider

TOOLS = [{"name": "search", "description": "search", "params": {"q": "query"}}]


def test_scripted_provider_walks_script_and_exhausts():
    provider = ScriptedProvider([{"tool": "search", "args": {"q": "x"}}, {"final": "done"}])
    first = provider.decide("t", [], TOOLS)
    assert first.tool_call.tool == "search"
    assert provider.decide("t", [], TOOLS).final == "done"
    assert "exhausted" in provider.decide("t", [], TOOLS).final


def test_remote_providers_require_keys(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAIProvider().decide("t", [], TOOLS)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        AnthropicProvider().decide("t", [], TOOLS)


@respx.mock
def test_openai_tool_call_parsed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {"function": {"name": "search", "arguments": '{"q": "cats"}'}}
                            ]
                        }
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10},
            },
        )
    )
    decision = OpenAIProvider().decide("find cats", ["step one done"], TOOLS)
    assert decision.tool_call.tool == "search"
    assert decision.tool_call.args == {"q": "cats"}
    assert decision.cost_usd > 0
    sent = json.loads(route.calls.last.request.content)
    assert sent["tools"][0]["function"]["name"] == "search"
    assert "step one done" in sent["messages"][-1]["content"]


@respx.mock
def test_openai_final_answer_parsed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=Response(
            200, json={"choices": [{"message": {"content": "all done"}}], "usage": {}}
        )
    )
    assert OpenAIProvider().decide("t", [], TOOLS).final == "all done"


@respx.mock
def test_anthropic_tool_use_parsed(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    route = respx.post("https://api.anthropic.com/v1/messages").mock(
        return_value=Response(
            200,
            json={
                "content": [{"type": "tool_use", "name": "search", "input": {"q": "dogs"}}],
                "usage": {"input_tokens": 50, "output_tokens": 5},
            },
        )
    )
    decision = AnthropicProvider().decide("find dogs", [], TOOLS)
    assert decision.tool_call.tool == "search"
    assert decision.tool_call.args == {"q": "dogs"}
    sent = json.loads(route.calls.last.request.content)
    assert sent["tools"][0]["name"] == "search"
