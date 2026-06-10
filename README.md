# agent-warden

[![CI](https://github.com/okssusucha/agent-warden/actions/workflows/ci.yml/badge.svg)](https://github.com/okssusucha/agent-warden/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](pyproject.toml)

**A minimal AI agent runtime where the approval boundary is first-class.**
Every tool call passes through a policy gate *before* it runs: forbidden
tools are blocked, budgets are enforced, runaway loops are caught — and
calls you mark as sensitive **pause the run and wait for a human**, with
full interrupt/resume persistence. Offline-first: the demo and all tests
run with **zero API keys**.

**承認境界を一級市民にした最小のAIエージェントランタイム。**
すべてのツール呼び出しは実行**前**にポリシーゲートを通ります。禁止ツールは
ブロック、予算は強制、暴走ループは検知。そして指定したツールは**実行を
一時停止して人間の承認を待ちます**(中断/再開は完全に永続化)。オフライン
ファースト設計で、デモもテストも **APIキーなし** で動きます。

---

## Why / なぜ必要か

**EN** — Agent frameworks optimize for what agents can *do*; almost none of
them treat what agents *may* do as a first-class concern. For anything that
touches real systems, the framework choice is really a choice about **where
the approval boundary lives** — per tool call, per task, or never. "Never"
is how an agent ends up emailing the wrong 52 people. agent-warden makes the
boundary explicit, declarative, and auditable:

- **Runtime gates, not vibes** — `forbidden_tools`, allowlists, `max_steps`,
  `max_cost_usd`, `max_tool_repeats` enforced *during* execution.
- **Human-in-the-loop as a primitive** — `require_approval: [send_email]`
  pauses the run, persists it to disk, and resumes days later with
  `warden approve <id>`. Denial is fed back to the model so it can adapt.
- **Audit by default** — every step (including denials and approvals) is a
  JSONL trace, directly checkable in CI by
  [llm-canary](https://github.com/okssusucha/llm-canary)'s `trace` command.

**JA** — エージェントフレームワークは「何が**できる**か」を競っていますが、
「何を**してよい**か」を一級機能として扱うものはほぼありません。実システムに
触れる用途では、フレームワーク選定の本質は**承認境界をどこに置くか**(ツール
呼び出しごと / タスクごと / なし)です。「なし」を選んだエージェントが、
間違った52人にメールを送ります。agent-wardenは境界を宣言的・監査可能に
します: 実行時ゲート、一級機能としての人間承認(停止→永続化→数日後でも
`warden approve` で再開、却下はモデルへフィードバック)、そして全ステップの
JSONL監査トレース([llm-canary](https://github.com/okssusucha/llm-canary)
でCI検査可能)。

---

## Quickstart / クイックスタート

```bash
pip install agent-warden      # or: uv tool install agent-warden

# fully offline demo — a scripted "model" gathers data, tries something
# forbidden (blocked), then hits the approval boundary (paused):
git clone https://github.com/okssusucha/agent-warden && cd agent-warden
warden run "summarize sales and send the report" \
  --script examples/script.yaml \
  --tools  examples/tools.py \
  --policy examples/policy.yaml
# => run a1b2c3d4: paused
#    waiting for approval: send_report({"text": "Mon+Tue sales total: $2650"})

warden approve a1b2c3d4      # human signs off -> run resumes and completes
warden trace a1b2c3d4        # audit JSONL (llm-canary compatible)
```

With a real model / 実モデルでは:

```bash
export OPENAI_API_KEY=sk-...   # or ANTHROPIC_API_KEY with --provider anthropic
warden run "summarize this week's sales and post the report" \
  --provider openai --model gpt-4o-mini \
  --tools my_tools.py --policy policy.yaml
```

## Policies / ポリシー

```yaml
max_steps: 10               # hard stop on step count
max_cost_usd: 0.10          # hard stop on spend
forbidden_tools:            # never executed, model gets told why
  - delete_records
require_approval:           # pause + wait for a human
  - send_report
max_tool_repeats: 3         # runaway-loop detection at runtime
# allowed_tools: [...]      # optional strict allowlist
```

The same vocabulary works in [llm-canary](https://github.com/okssusucha/llm-canary)
trace policies — **enforce at runtime here, re-check offline in CI there.** /
同じ語彙が llm-canary のトレースポリシーでも使えます。**実行時はここで強制、
CIでは事後に再検査。**

## Tools / ツール定義

```python
from agent_warden.tools import tool

@tool(description="Send the report to the team channel", params={"text": "report body"})
def send_report(text: str) -> str:
    ...
```

Pass the file with `--tools my_tools.py`, or use the library API:

```python
from agent_warden.runtime import Warden
from agent_warden.config import PolicySpec

run = Warden().start(
    "summarize sales",
    provider={"type": "openai", "model": "gpt-4o-mini"},
    policy=PolicySpec(require_approval=["send_report"]),
    tools_file="my_tools.py",
)
if run.status == "paused":
    ...  # notify a human; later: Warden().resume(run.id, approve=True)
```

## How a run flows / 実行フロー

```
task ──▶ model decides ──▶ POLICY GATE ──▶ allow ──▶ execute tool ──▶ loop
                              │
                              ├─ deny  ──▶ reason fed back to model ──▶ loop
                              ├─ budget exceeded ──▶ stop (audited)
                              └─ require_approval ──▶ PAUSE (persisted to disk)
                                                        │
                              human: warden approve/deny ──▶ resume loop
```

Runs live in `.warden/runs/*.json` — every run fully reconstructs the agent
(provider state, policy, transcript, audit trace), which is what makes
multi-day approval workflows possible. / 実行状態は `.warden/runs/` のJSONに
完全永続化され、数日またぎの承認フローが成立します。

## Architecture / アーキテクチャ

- `config.py` — policy spec (shared vocabulary with llm-canary)
- `policy.py` — the gate: allow / deny / needs-approval verdicts
- `runtime.py` — the loop: decide → gate → execute/pause, with persistence
- `state.py` — runs as JSON files; interrupt/resume across processes
- `tools.py` — `@tool` decorator, toolbox, safe builtin calculator
- `providers/` — `scripted` (offline, deterministic), `openai`, `anthropic`

## Development / 開発

```bash
uv sync
uv run pytest          # entire suite is offline — no keys, no network
uv run ruff check .
```

## License

MIT
