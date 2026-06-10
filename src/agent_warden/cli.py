"""agent-warden command-line interface."""

from __future__ import annotations

import argparse
import json
import sys

from agent_warden import __version__
from agent_warden.config import PolicySpec, load_policy
from agent_warden.providers.offline import ScriptedProvider
from agent_warden.runtime import Warden
from agent_warden.state import PAUSED, RunStore


def _warden(args: argparse.Namespace) -> Warden:
    return Warden(RunStore(args.dir))


def _print_run(run, verbose: bool = False) -> None:
    print(f"run {run.id}: {run.status}  (steps={run.steps}, cost=${run.cost_usd:.6f})")
    if run.status == PAUSED and run.pending:
        print(f"  waiting for approval: {run.pending['tool']}({json.dumps(run.pending['args'])})")
        print(f"  approve with: warden approve {run.id}   |   deny with: warden deny {run.id}")
    if run.final:
        print(f"  final: {run.final}")
    if verbose:
        for line in run.transcript:
            print(f"  | {line}")


def cmd_run(args: argparse.Namespace) -> int:
    if args.script:
        provider: dict = {
            "type": "scripted",
            "script": ScriptedProvider.from_file(args.script).script,
        }
    else:
        provider = {"type": args.provider, "model": args.model} if args.model else {
            "type": args.provider
        }
    policy = load_policy(args.policy) if args.policy else PolicySpec()
    run = _warden(args).start(
        args.task, provider=provider, policy=policy, tools_file=args.tools
    )
    _print_run(run, verbose=args.verbose)
    return 0 if run.status in ("completed", PAUSED) else 1


def cmd_runs(args: argparse.Namespace) -> int:
    for run in _warden(args).store.list():
        print(f"{run.id}  {run.created_at}  {run.status:<22} {run.task[:60]}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    run = _warden(args).store.load(args.run_id)
    _print_run(run, verbose=True)
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    run = _warden(args).resume(args.run_id, approve=True)
    _print_run(run)
    return 0 if run.status in ("completed", PAUSED) else 1


def cmd_deny(args: argparse.Namespace) -> int:
    run = _warden(args).resume(args.run_id, approve=False)
    _print_run(run)
    return 0 if run.status in ("completed", PAUSED) else 1


def cmd_trace(args: argparse.Namespace) -> int:
    run = _warden(args).store.load(args.run_id)
    for event in run.trace:
        print(json.dumps(event, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="warden",
        description="Minimal agent runtime with a first-class approval boundary.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--dir", default=".warden/runs", help="run state directory")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="start an agent run")
    p_run.add_argument("task")
    p_run.add_argument("--policy", help="policy YAML (budgets, forbidden/approval tools)")
    p_run.add_argument("--tools", help="Python file with @tool definitions")
    p_run.add_argument("--script", help="offline scripted provider YAML (no API key)")
    p_run.add_argument("--provider", default="openai", choices=["openai", "anthropic"])
    p_run.add_argument("--model", help="model name for the remote provider")
    p_run.add_argument("-v", "--verbose", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_runs = sub.add_parser("runs", help="list runs")
    p_runs.set_defaults(func=cmd_runs)

    p_show = sub.add_parser("show", help="show one run with its transcript")
    p_show.add_argument("run_id")
    p_show.set_defaults(func=cmd_show)

    p_approve = sub.add_parser("approve", help="approve the pending tool call and continue")
    p_approve.add_argument("run_id")
    p_approve.set_defaults(func=cmd_approve)

    p_deny = sub.add_parser("deny", help="deny the pending tool call and continue")
    p_deny.add_argument("run_id")
    p_deny.set_defaults(func=cmd_deny)

    p_trace = sub.add_parser("trace", help="print the audit trace as JSONL (llm-canary ready)")
    p_trace.add_argument("run_id")
    p_trace.set_defaults(func=cmd_trace)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
