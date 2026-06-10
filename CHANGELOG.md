# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [SemVer](https://semver.org/).

## [0.1.0] - 2026-06-10

### Added
- Agent loop with a runtime policy gate in front of every tool call:
  `forbidden_tools`, `allowed_tools`, `max_steps`, `max_cost_usd`,
  `max_tool_repeats`.
- First-class human-in-the-loop: `require_approval` pauses a run, persists it
  to disk, and `warden approve/deny <id>` resumes it — across processes and
  days. Denials are fed back to the model as observations.
- JSONL audit traces for every step (tool calls, policy denials, approvals),
  compatible with llm-canary's `trace` CI gate.
- Providers: offline deterministic `scripted` (zero API keys), `openai`,
  `anthropic` (native tool calling).
- `@tool` decorator, tools-file loading, safe builtin calculator.
- CLI: `run`, `runs`, `show`, `approve`, `deny`, `trace`.
