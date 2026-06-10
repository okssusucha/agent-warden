"""Run state and persistence.

Pausing for human approval only works if a run can outlive the process, so
every run is a JSON file that fully reconstructs the agent: provider config
(including the scripted provider's cursor), policy, transcript, and trace.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

DEFAULT_DIR = Path(".warden/runs")

# terminal and non-terminal statuses
RUNNING = "running"
PAUSED = "paused"  # waiting for human approval
COMPLETED = "completed"
STOPPED_MAX_STEPS = "stopped:max_steps"
STOPPED_MAX_COST = "stopped:max_cost_usd"
FAILED = "failed"


class Run(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    created_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds")
    )
    task: str
    status: str = RUNNING
    provider: dict[str, Any]
    tools_file: str | None = None
    policy: dict[str, Any] = Field(default_factory=dict)
    transcript: list[str] = Field(default_factory=list)
    trace: list[dict[str, Any]] = Field(default_factory=list)
    pending: dict[str, Any] | None = None
    steps: int = 0
    cost_usd: float = 0.0
    final: str | None = None

    def record(self, event: dict[str, Any]) -> None:
        self.trace.append(event)

    def executed_count(self, tool: str) -> int:
        return sum(
            1 for e in self.trace if e.get("type") == "tool_call" and e.get("tool") == tool
        )


class RunStore:
    def __init__(self, root: str | Path = DEFAULT_DIR):
        self.root = Path(root)

    def _path(self, run_id: str) -> Path:
        return self.root / f"{run_id}.json"

    def save(self, run: Run) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self._path(run.id).write_text(run.model_dump_json(indent=2))

    def load(self, run_id: str) -> Run:
        path = self._path(run_id)
        if not path.exists():
            raise FileNotFoundError(f"no run {run_id!r} in {self.root}")
        return Run.model_validate(json.loads(path.read_text()))

    def list(self) -> list[Run]:
        if not self.root.exists():
            return []
        runs = [Run.model_validate(json.loads(p.read_text())) for p in self.root.glob("*.json")]
        return sorted(runs, key=lambda r: r.created_at, reverse=True)
