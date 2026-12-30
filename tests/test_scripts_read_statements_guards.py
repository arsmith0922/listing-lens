"""Guards for the gated reading script (D98), as D62's and D68's are for the two others: its test
seams are named nowhere else and are not reachable from the command line, it imports no provider or
HTTP code and no sibling script, it loads the tests' scenario only inside the function that needs
it, it compares nothing with an oracle, and no workflow or test runs it with the gate set."""

from __future__ import annotations

import ast

from tests.read_statements_support import SCRIPT_PATH, load_script
from tests.test_repo_constraints import _rel, _repo_root, _tracked_files, find_forbidden_imports
from tests.test_scripts_draft_memos_guards import GATE_VALUE, files_naming, top_level_imports
from tests.test_scripts_live_llm_guards import main_block_calls

SCRIPT = "scripts/read_statements.py"
SEAMS = ("bounded_client", "answers_dir")
TEXT = SCRIPT_PATH.read_text(encoding="utf-8")


def imported_inside(text: str) -> set[str]:
    """The modules imported inside a function."""
    return {
        node.module or ""
        for fn in ast.walk(ast.parse(text))
        if isinstance(fn, ast.FunctionDef)
        for node in ast.walk(fn)
        if isinstance(node, ast.ImportFrom)
    }


def loops_and_calls(text: str) -> dict[str, list[str]]:
    """Each function that asks a client to complete a request, with the loops it holds."""
    found: dict[str, list[str]] = {}
    for fn in ast.walk(ast.parse(text)):
        if isinstance(fn, ast.FunctionDef):
            nodes = list(ast.walk(fn))
            if any(isinstance(n, ast.Attribute) and n.attr == "complete" for n in nodes):
                loops = [type(n).__name__ for n in nodes if isinstance(n, ast.For | ast.While)]
                found[fn.name] = loops
    return found


def test_the_seams_are_named_in_no_other_product_or_script_file() -> None:
    root = _repo_root()
    texts = {
        _rel(path, root): path.read_text(encoding="utf-8")
        for path in _tracked_files()
        if path.suffix == ".py" and _rel(path, root).startswith(("src/", "scripts/"))
    }
    texts[SCRIPT] = TEXT  # tracked or not yet
    assert files_naming(SEAMS, texts) == {SCRIPT}


def test_the_command_line_entry_passes_only_the_arguments() -> None:
    assert main_block_calls(TEXT) == ["main(sys.argv[1:])"]


def test_the_script_imports_no_provider_or_http_code_and_no_sibling_script() -> None:
    banned = ("anthropic", "httpx", "httpx2", "httpcore2", "requests", "socket", "ssl", "mcp")
    assert find_forbidden_imports(TEXT, banned) == set()
    siblings = {path.stem for path in SCRIPT_PATH.parent.glob("*.py")} - {SCRIPT_PATH.stem}
    assert siblings and not find_forbidden_imports(TEXT, tuple(siblings))


def test_the_tests_are_imported_only_inside_the_scenario_and_no_oracle_at_all() -> None:
    assert not [name for name in top_level_imports(TEXT) if name.split(".")[0] == "tests"]
    assert imported_inside(TEXT) == {"tests.reading_scenario", "tests.summary_scenario"}
    assert "oracle" not in TEXT and "from tests.reading_scenario import numbers\n" in TEXT
    assert "from tests.summary_scenario import documents\n" in TEXT


def test_no_request_is_made_in_a_loop_so_there_is_no_retry() -> None:
    assert loops_and_calls(TEXT) == {"complete": []}
    again = "def ask(c):\n    for _ in range(2):\n        c.complete(1)\n"
    assert loops_and_calls(again) == {"ask": ["For"]}
    assert imported_inside("def f():\n    from tests.x import y\n") == {"tests.x"}


def test_the_gate_is_the_one_of_the_live_script_and_no_workflow_names_the_script() -> None:
    assert load_script().GATE == GATE_VALUE and f'GATE = "{GATE_VALUE}"' in TEXT
    root = _repo_root()
    workflows = [p for p in _tracked_files() if _rel(p, root).startswith(".github/")]
    assert workflows, "the CI workflow is tracked"
    named = [_rel(p, root) for p in workflows if "read_statements" in p.read_text(encoding="utf-8")]
    assert named == []


def test_the_next_run_has_a_folder_of_its_own_behind_the_runs_that_exist() -> None:
    script = load_script()
    folder = ("tests", "fixtures", "llm", "live_reading", "run-2")
    assert script.RUN == "run-2" and _repo_root().joinpath(*folder) == script.FOLDER
    assert [path.name for path in script.FOLDER.parent.iterdir()] == ["run-1"]
