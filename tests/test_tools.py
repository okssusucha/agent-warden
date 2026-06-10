import pytest

from agent_warden.tools import Toolbox, builtin_toolbox, calculator, load_tools_file, tool


def test_decorator_registers_into_custom_toolbox():
    box = Toolbox()

    @tool(description="adds", params={"a": "x", "b": "y"}, toolbox=box)
    def add(a, b):
        return int(a) + int(b)

    spec = box.get("add")
    assert spec.fn("1", "2") == 3
    assert box.describe()[0]["name"] == "add"


def test_unknown_tool_error_lists_known():
    box = builtin_toolbox()
    with pytest.raises(KeyError, match="calculator"):
        box.get("nope")


def test_calculator_basic_arithmetic():
    assert calculator("2 * (3 + 4)") == "14.0"
    assert calculator("-5 + 2") == "-3.0"


def test_calculator_rejects_code_execution():
    with pytest.raises(ValueError):
        calculator("__import__('os').system('id')")
    with pytest.raises(ValueError):
        calculator("'a' * 9999")


def test_load_tools_file(tmp_path):
    path = tmp_path / "mytools.py"
    path.write_text(
        "from agent_warden.tools import tool\n"
        "@tool(description='hi', params={'name': 'who'})\n"
        "def greet(name):\n"
        "    return f'hello {name}'\n"
    )
    box = load_tools_file(path)
    assert box.get("greet").fn("yui") == "hello yui"


def test_bundled_example_tools_load():
    from pathlib import Path

    examples = Path(__file__).parent.parent / "examples" / "tools.py"
    box = load_tools_file(examples)
    assert {"query_sales", "total", "send_report", "delete_records"} <= set(box.tools)
