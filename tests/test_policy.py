from agent_warden.config import PolicySpec
from agent_warden.policy import ALLOW, DENY, NEEDS_APPROVAL, evaluate
from agent_warden.providers.base import ToolCall
from agent_warden.state import Run


def run_with_trace(events=()) -> Run:
    run = Run(task="t", provider={"type": "scripted"})
    for e in events:
        run.record(e)
    return run


def test_allow_by_default():
    verdict = evaluate(ToolCall("search"), PolicySpec(), run_with_trace())
    assert verdict.action == ALLOW


def test_forbidden_tool_denied():
    policy = PolicySpec(forbidden_tools=["delete_db"])
    verdict = evaluate(ToolCall("delete_db"), policy, run_with_trace())
    assert verdict.action == DENY
    assert "forbidden" in verdict.reason


def test_allowlist_denies_everything_else():
    policy = PolicySpec(allowed_tools=["search"])
    assert evaluate(ToolCall("search"), policy, run_with_trace()).action == ALLOW
    assert evaluate(ToolCall("send_email"), policy, run_with_trace()).action == DENY


def test_repeat_limit_counts_executions():
    policy = PolicySpec(max_tool_repeats=2)
    events = [{"type": "tool_call", "tool": "search"}] * 2
    verdict = evaluate(ToolCall("search"), policy, run_with_trace(events))
    assert verdict.action == DENY
    assert "loop" in verdict.reason


def test_approval_required():
    policy = PolicySpec(require_approval=["send_email"])
    verdict = evaluate(ToolCall("send_email"), policy, run_with_trace())
    assert verdict.action == NEEDS_APPROVAL


def test_forbidden_wins_over_approval():
    policy = PolicySpec(forbidden_tools=["send_email"], require_approval=["send_email"])
    assert evaluate(ToolCall("send_email"), policy, run_with_trace()).action == DENY
