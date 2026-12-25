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
# (stdout is the protocol wire once the server exists). The read step (D97) is called by the reading
# step alone, and the reading step (D98) by nothing in the product yet. That step is also the one
# module here that may talk to a model, and only through the client's interface, its models and the
# schema projector: never through the llm package itself, which re-exports the factory.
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
READING_STEP = "reading_step"
TOOLS = "src/listinglens/tools/"
LLM = "listinglens.llm"
MODEL_MODULES = {f"{LLM}.{name}" for name in ("client", "models", "projector")}


def find_print_calls(text: str) -> list[int]:
    """The line numbers of every call to the builtin print."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def names_module(text: str, module: str) -> bool:
    """Whether the source names the tools module in an import, by its path or from tools."""
    parts: list[str] = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            parts += [part for alias in node.names for part in alias.name.split(".")]
        elif isinstance(node, ast.ImportFrom):
            parts += [*(node.module or "").split("."), *(alias.name for alias in node.names)]
    return module in parts


def llm_modules(text: str) -> set[str]:
    """The modules of the llm package that a file in tools/ imports, each by its full name, and the
    bare package when a name is taken from it. A relative import is read from tools/."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            above = ("", "listinglens.tools", "listinglens")[min(node.level, 2)]
            module = ".".join(part for part in (above, node.module) if part)
            inside = module == "listinglens"
            names |= {f"{module}.{alias.name}" for alias in node.names} if inside else {module}
    return {name for name in names if name == LLM or name.startswith(f"{LLM}.")}


def _importers(module: str) -> list[str]:
    """The product's files that import the tools module, which is there."""
    root = _repo_root()
    files = [p for p in _tracked_files() if p.suffix == ".py" and _rel(p, root).startswith("src/")]
    assert f"{TOOLS}{module}.py" in {_rel(p, root) for p in files}
    return [_rel(p, root) for p in files if names_module(p.read_text("utf-8"), module)]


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


def test_only_the_reading_step_imports_the_read_step_and_nothing_imports_the_reading_step() -> None:
    assert _importers(READ_STEP) == [f"{TOOLS}{READING_STEP}.py"]
    assert _importers(READING_STEP) == []
    for module in (READ_STEP, READING_STEP):
        for text in (
            f"from listinglens.tools.{module} import {module}\n",
            f"from listinglens.tools import service, {module} as reader\n",
            f"import listinglens.tools.{module}\n",
            f"def late() -> None:\n    from .{module} import StatementRead\n",
        ):
            assert names_module(text, module), text
        for sibling in ("settle_step", f"{module}2", f"a_{module}"):
            assert not names_module(f"from listinglens.tools import {sibling}\n", module)


def test_only_the_reading_step_talks_to_a_model_and_never_through_the_bare_package() -> None:
    root = _repo_root()
    files = [p for p in _tracked_files() if p.suffix == ".py" and _rel(p, root).startswith(TOOLS)]
    found = {_rel(p, root): llm_modules(p.read_text("utf-8")) for p in files}
    assert {name: mods for name, mods in found.items() if mods} == {
        f"{TOOLS}{READING_STEP}.py": MODEL_MODULES
    }
    for text, module in {
        "from listinglens.llm import open_model_client\n": LLM,
        "from listinglens import domain, llm\n": LLM,
        "import listinglens.llm\n": LLM,
        "from .. import llm\n": LLM,
        "from ..llm.factory import open_model_client\n": f"{LLM}.factory",
        "from listinglens.llm.anthropic_client import x\n": f"{LLM}.anthropic_client",
        "def late() -> None:\n    import listinglens.llm.budget as b\n": f"{LLM}.budget",
    }.items():
        assert llm_modules(text) == {module}, text
        assert not llm_modules(text) <= MODEL_MODULES
    for text in ("import listinglens.llms\n", "from .llm import x\n", "import listinglens\n"):
        assert llm_modules(text) == set(), text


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
