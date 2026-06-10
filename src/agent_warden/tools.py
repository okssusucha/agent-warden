"""Tool definitions: plain Python functions with a decorator.

Tools are the agent's hands — and therefore exactly what the warden guards.
"""

from __future__ import annotations

import ast
import importlib.util
import operator
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ToolSpec:
    name: str
    description: str
    params: dict[str, str]  # param name -> human description
    fn: Callable[..., Any]


@dataclass
class Toolbox:
    tools: dict[str, ToolSpec] = field(default_factory=dict)

    def register(self, spec: ToolSpec) -> None:
        self.tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        try:
            return self.tools[name]
        except KeyError:
            known = ", ".join(sorted(self.tools))
            raise KeyError(f"unknown tool {name!r} (known: {known})") from None

    def describe(self) -> list[dict[str, Any]]:
        """Provider-agnostic schema list."""
        return [
            {"name": t.name, "description": t.description, "params": t.params}
            for t in self.tools.values()
        ]


DEFAULT_TOOLBOX = Toolbox()


def tool(
    name: str | None = None,
    description: str = "",
    params: dict[str, str] | None = None,
    toolbox: Toolbox | None = None,
):
    """Register a function as an agent tool.

    @tool(description="Add two numbers", params={"a": "first", "b": "second"})
    def add(a: int, b: int) -> int: ...
    """

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        spec = ToolSpec(
            name=name or fn.__name__,
            description=description or (fn.__doc__ or "").strip(),
            params=params or {},
            fn=fn,
        )
        (toolbox or DEFAULT_TOOLBOX).register(spec)
        return fn

    return decorator


def load_tools_file(path: str | Path) -> Toolbox:
    """Import a Python file; its @tool decorators populate a fresh toolbox."""
    box = Toolbox()
    global DEFAULT_TOOLBOX
    previous = DEFAULT_TOOLBOX
    DEFAULT_TOOLBOX = box
    try:
        spec = importlib.util.spec_from_file_location("warden_user_tools", str(path))
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot import tools file: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        DEFAULT_TOOLBOX = previous
    return box


# --- builtin demo tool -------------------------------------------------------

_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_safe_eval(node.operand)
    raise ValueError("only basic arithmetic is allowed")


def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression (numbers and + - * / ** % only)."""
    return str(_safe_eval(ast.parse(expression, mode="eval")))


def builtin_toolbox() -> Toolbox:
    box = Toolbox()
    box.register(
        ToolSpec(
            name="calculator",
            description="Evaluate a basic arithmetic expression",
            params={"expression": "e.g. '2 * (3 + 4)' — numbers and + - * / ** % only"},
            fn=calculator,
        )
    )
    return box
