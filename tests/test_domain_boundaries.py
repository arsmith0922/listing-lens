"""The boundary of the domain package (D88, the ruling of commit 3R): it imports the standard
library, pydantic, listinglens.core and listinglens.domain itself, and nothing else, so the engine,
the memo and every other layer can share its rules (D49's earlier-fiscal-year test among them)
without a cycle. A module is matched by its dotted path parts, never by a string prefix, so
listinglens.domain_x, listinglens.core_tools and pydantic_settings are not allowed."""

from __future__ import annotations

import ast
import sys
from typing import Final

from tests.test_repo_constraints import _rel, _repo_root

ALLOWED_THIRD_PARTY: Final = (("pydantic",),)
ALLOWED_LISTINGLENS: Final = (("listinglens", "core"), ("listinglens", "domain"))


def _allowed(name: str) -> bool:
    parts = tuple(name.split("."))
    if parts[0] == "listinglens":
        return any(parts[: len(ok)] == ok for ok in ALLOWED_LISTINGLENS)
    return parts[0] in sys.stdlib_module_names or any(
        parts[: len(ok)] == ok for ok in ALLOWED_THIRD_PARTY
    )


def find_unapproved_imports(text: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names if not _allowed(alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                found.add("." * node.level + (node.module or ""))
            elif not _allowed(node.module or ""):
                found.add(node.module or "")
    return found


def _domain_files() -> list[tuple[str, str]]:
    root = _repo_root()
    found = [
        (_rel(path, root), path.read_text(encoding="utf-8"))
        for path in sorted((root / "src" / "listinglens" / "domain").rglob("*.py"))
    ]
    assert len(found) > 10, "domain package not found"
    return found


def test_the_domain_imports_only_the_standard_library_pydantic_core_and_itself() -> None:
    offenders = {name: sorted(find_unapproved_imports(text)) for name, text in _domain_files()}
    assert {name: mods for name, mods in offenders.items() if mods} == {}


def test_the_guard_matches_by_module_path_parts_and_never_by_a_prefix() -> None:
    for allowed in (
        "import json",
        "from datetime import date",
        "from collections.abc import Mapping",
        "from pydantic import BaseModel",
        "from pydantic.functional_validators import AfterValidator",
        "from listinglens.core.errors import FactInvalid",
        "import listinglens.core",
        "from listinglens.domain.financials import TargetConcept",
    ):
        assert find_unapproved_imports(allowed) == set(), allowed
    for refused, name in (
        ("from listinglens.domain_x import y", "listinglens.domain_x"),
        ("from listinglens.domains.x import y", "listinglens.domains.x"),
        ("import listinglens.core_tools", "listinglens.core_tools"),
        ("import pydantic_settings", "pydantic_settings"),
        ("from listinglens import domain", "listinglens"),
        ("from listinglens.margin.windows import stale_problem", "listinglens.margin.windows"),
        ("from listinglens.memo.vocab import Lead", "listinglens.memo.vocab"),
        ("from listinglens.tools.echo import TOOL_CONFIG", "listinglens.tools.echo"),
        ("import httpx", "httpx"),
        ("from . import financials", "."),
    ):
        assert find_unapproved_imports(refused) == {name}, refused
