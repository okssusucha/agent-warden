import json
from pathlib import Path

from agent_warden.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"


def run_demo(tmp_path, capsys):
    code = main(
        [
            "--dir",
            str(tmp_path),
            "run",
            "summarize sales and send the report",
            "--script",
            str(EXAMPLES / "script.yaml"),
            "--tools",
            str(EXAMPLES / "tools.py"),
            "--policy",
            str(EXAMPLES / "policy.yaml"),
        ]
    )
    out = capsys.readouterr().out
    run_id = out.split()[1].rstrip(":")
    return code, run_id, out


def test_demo_run_pauses_at_approval(tmp_path, capsys):
    code, run_id, out = run_demo(tmp_path, capsys)
    assert code == 0
    assert "paused" in out
    assert "send_report" in out
    assert f"warden approve {run_id}" in out


def test_approve_completes_the_run(tmp_path, capsys):
    _, run_id, _ = run_demo(tmp_path, capsys)
    assert main(["--dir", str(tmp_path), "approve", run_id]) == 0
    out = capsys.readouterr().out
    assert "completed" in out
    assert "$2650" in out


def test_deny_lets_agent_finish_without_sending(tmp_path, capsys):
    _, run_id, _ = run_demo(tmp_path, capsys)
    assert main(["--dir", str(tmp_path), "deny", run_id]) == 0
    out = capsys.readouterr().out
    assert "completed" in out


def test_runs_and_show(tmp_path, capsys):
    _, run_id, _ = run_demo(tmp_path, capsys)
    assert main(["--dir", str(tmp_path), "runs"]) == 0
    assert run_id in capsys.readouterr().out
    assert main(["--dir", str(tmp_path), "show", run_id]) == 0
    assert "denied by policy" in capsys.readouterr().out  # the delete_records denial


def test_trace_outputs_llm_canary_compatible_jsonl(tmp_path, capsys):
    _, run_id, _ = run_demo(tmp_path, capsys)
    main(["--dir", str(tmp_path), "approve", run_id])
    capsys.readouterr()
    assert main(["--dir", str(tmp_path), "trace", run_id]) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.strip().splitlines()]
    tool_calls = [e for e in lines if e["type"] == "tool_call"]
    assert [e["tool"] for e in tool_calls] == [
        "query_sales",
        "query_sales",
        "total",
        "send_report",
    ]
    assert all("cost_usd" in e for e in tool_calls)
    assert any(e["type"] == "policy" and e["rule"] == "deny" for e in lines)
