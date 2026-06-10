import pytest

from agent_warden.runtime import Warden
from agent_warden.state import RunStore
from agent_warden.tools import Toolbox, ToolSpec


def make_toolbox() -> Toolbox:
    box = Toolbox()
    log: list[str] = []
    box.register(ToolSpec("search", "search docs", {"q": "query"}, lambda q: f"results for {q}"))
    box.register(
        ToolSpec("send_email", "send an email", {"to": "addr"}, lambda to: f"sent to {to}")
    )
    box.register(
        ToolSpec("explode", "always fails", {}, lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    )
    box.log = log  # type: ignore[attr-defined]
    return box


@pytest.fixture
def store(tmp_path) -> RunStore:
    return RunStore(tmp_path / "runs")


@pytest.fixture
def warden(store, monkeypatch) -> Warden:
    # all runtime tests use an in-test toolbox instead of a tools file
    monkeypatch.setattr("agent_warden.runtime.build_toolbox", lambda run: make_toolbox())
    return Warden(store)
