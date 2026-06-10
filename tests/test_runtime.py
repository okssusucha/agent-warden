from agent_warden.config import PolicySpec
from agent_warden.state import (
    COMPLETED,
    FAILED,
    PAUSED,
    STOPPED_MAX_COST,
    STOPPED_MAX_STEPS,
)


def scripted(*steps):
    return {"type": "scripted", "script": list(steps)}


def test_simple_run_completes(warden):
    run = warden.start(
        "find docs",
        provider=scripted({"tool": "search", "args": {"q": "x"}}, {"final": "done"}),
    )
    assert run.status == COMPLETED
    assert run.final == "done"
    assert run.executed_count("search") == 1
    assert "results for x" in run.transcript[0]


def test_forbidden_tool_denied_and_agent_adapts(warden):
    run = warden.start(
        "task",
        provider=scripted({"tool": "send_email", "args": {"to": "a@b"}}, {"final": "ok"}),
        policy=PolicySpec(forbidden_tools=["send_email"]),
    )
    assert run.status == COMPLETED
    assert run.executed_count("send_email") == 0  # never executed
    assert any(e["type"] == "policy" and e["rule"] == "deny" for e in run.trace)
    assert "denied by policy" in run.transcript[0]


def test_approval_pauses_then_approve_executes(warden):
    run = warden.start(
        "task",
        provider=scripted({"tool": "send_email", "args": {"to": "a@b"}}, {"final": "sent"}),
        policy=PolicySpec(require_approval=["send_email"]),
    )
    assert run.status == PAUSED
    assert run.pending == {"tool": "send_email", "args": {"to": "a@b"}}
    assert run.executed_count("send_email") == 0

    resumed = warden.resume(run.id, approve=True)
    assert resumed.status == COMPLETED
    assert resumed.executed_count("send_email") == 1
    assert resumed.final == "sent"
    assert any(e["type"] == "approval" and e["decision"] == "approved" for e in resumed.trace)


def test_approval_deny_feeds_back_and_continues(warden):
    run = warden.start(
        "task",
        provider=scripted({"tool": "send_email", "args": {"to": "a@b"}}, {"final": "gave up"}),
        policy=PolicySpec(require_approval=["send_email"]),
    )
    resumed = warden.resume(run.id, approve=False)
    assert resumed.status == COMPLETED
    assert resumed.executed_count("send_email") == 0
    assert any("DENIED by a human" in line for line in resumed.transcript)


def test_resume_continues_script_from_saved_cursor(warden):
    run = warden.start(
        "task",
        provider=scripted(
            {"tool": "search", "args": {"q": "1"}},
            {"tool": "send_email", "args": {"to": "a@b"}},
            {"tool": "search", "args": {"q": "2"}},
            {"final": "all done"},
        ),
        policy=PolicySpec(require_approval=["send_email"]),
    )
    assert run.status == PAUSED
    resumed = warden.resume(run.id, approve=True)
    assert resumed.status == COMPLETED
    assert resumed.executed_count("search") == 2  # step 3 ran exactly once after resume


def test_max_steps_stops_run(warden):
    run = warden.start(
        "task",
        provider=scripted(*[{"tool": "search", "args": {"q": "x"}}] * 5),
        policy=PolicySpec(max_steps=3),
    )
    assert run.status == STOPPED_MAX_STEPS
    assert run.steps == 3


def test_max_cost_stops_run(warden):
    run = warden.start(
        "task",
        provider=scripted(
            {"tool": "search", "args": {"q": "x"}, "cost_usd": 0.06},
            {"tool": "search", "args": {"q": "y"}, "cost_usd": 0.06},
            {"final": "done"},
        ),
        policy=PolicySpec(max_cost_usd=0.10),
    )
    assert run.status == STOPPED_MAX_COST
    assert run.cost_usd > 0.10


def test_tool_error_becomes_observation_not_crash(warden):
    run = warden.start(
        "task",
        provider=scripted({"tool": "explode"}, {"final": "recovered"}),
    )
    assert run.status == COMPLETED
    assert "ERROR: boom" in run.trace[0]["result"]


def test_unknown_provider_fails_safely(warden):
    run = warden.start("task", provider={"type": "nope"})
    assert run.status == FAILED
    assert any(e["type"] == "error" for e in run.trace)


def test_run_persisted_at_every_terminal_state(warden, store):
    run = warden.start("task", provider=scripted({"final": "x"}))
    loaded = store.load(run.id)
    assert loaded.status == COMPLETED
    assert loaded.task == "task"
