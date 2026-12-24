from __future__ import annotations

import ast

from tests.test_repo_constraints import (
    _layer_violations,
    _rel,
    _repo_root,
    _tracked_files,
    find_forbidden_imports,
)

# The boundaries of the tool layer (D45). tools/ sits above every other layer and below the
# server: nothing underneath may import it, it imports no MCP code, nothing in the product
# imports the second HTTP stack that arrives with the SDK, and nothing under tools/ prints
# (stdout is the protocol wire once the server exists). The read step (D97) is called by nothing in
# the product yet, so no tool, server or memo module imports it.
LOWER_LAYERS = (
    "core",
    "domain",
    "ingestion",
    "extraction",
    "standards",
    "margin",
    "issuer",
    "routes",
    "reader",
    "flags",
)
UPWARD = ("listinglens.tools", "listinglens.server")
SECOND_HTTP_STACK = ("httpx2", "httpcore2")
READ_STEP = "statement_step"


def find_print_calls(text: str) -> list[int]:
    """The line numbers of every call to the builtin print."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def imports_the_read_step(text: str) -> bool:
    """Whether the source names the read step's module in an import, by its path or from tools."""
    parts: list[str] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            parts += [part for alias in node.names for part in alias.name.split(".")]
        elif isinstance(node, ast.ImportFrom):
            parts += [*(node.module or "").split("."), *(alias.name for alias in node.names)]
    return READ_STEP in parts


def test_the_lower_layers_import_neither_tools_nor_server() -> None:
    for layer in LOWER_LAYERS:
        assert _layer_violations(layer, UPWARD) == {}, layer


def test_tools_imports_no_mcp_and_no_server() -> None:
    assert _layer_violations("tools", ("mcp", "mcp_types", "listinglens.server")) == {}


def test_nothing_in_the_product_imports_the_second_http_stack() -> None:
    root = _repo_root()
    found = {
        _rel(path, root): sorted(
            find_forbidden_imports(path.read_text(encoding="utf-8"), SECOND_HTTP_STACK)
        )
        for path in _tracked_files()
        if path.suffix == ".py" and _rel(path, root).startswith("src/")
    }
    assert {name: mods for name, mods in found.items() if mods} == {}


def test_nothing_under_tools_calls_print() -> None:
    root = _repo_root()
    files = [
        p
        for p in _tracked_files()
        if p.suffix == ".py" and _rel(p, root).startswith("src/listinglens/tools/")
    ]
    assert files, "tools layer not found"
    calls = {_rel(p, root): find_print_calls(p.read_text(encoding="utf-8")) for p in files}
    assert {name: lines for name, lines in calls.items() if lines} == {}


def test_no_tool_server_or_memo_module_imports_the_read_step() -> None:
    root = _repo_root()
    files = [p for p in _tracked_files() if p.suffix == ".py" and _rel(p, root).startswith("src/")]
    assert f"src/listinglens/tools/{READ_STEP}.py" in {_rel(p, root) for p in files}
    assert [_rel(p, root) for p in files if imports_the_read_step(p.read_text("utf-8"))] == []
    for text in (
        "from listinglens.tools.statement_step import statement_step\n",
        "from listinglens.tools import service, statement_step as reader\n",
        "import listinglens.tools.statement_step\n",
        "def late() -> None:\n    from .statement_step import StatementRead\n",
    ):
        assert imports_the_read_step(text), text
    assert not imports_the_read_step("from listinglens.tools import settle_step\n")


def test_the_guards_see_what_they_are_meant_to() -> None:
    assert find_forbidden_imports("import httpx2", SECOND_HTTP_STACK) == {"httpx2"}
    assert find_forbidden_imports("from httpcore2 import x", SECOND_HTTP_STACK) == {"httpcore2"}
    assert find_forbidden_imports("import httpx", SECOND_HTTP_STACK) == set()
    assert find_forbidden_imports("from listinglens.tools import x", UPWARD) == {
        "listinglens.tools"
    }
    assert find_forbidden_imports("import listinglens.server.app", UPWARD) == {
        "listinglens.server.app"
    }
    assert find_forbidden_imports("from mcp.server import MCPServer", ("mcp",)) == {"mcp.server"}
    assert find_forbidden_imports("import mcpx", ("mcp",)) == set()
    assert find_print_calls("print('x')\nvalue = 1\n") == [1]
    assert find_print_calls("def f():\n    print(1)\n") == [2]
    assert find_print_calls("text = 'print(1)'\nlogger.print(1)\n") == []
