"""The boundary of flags/ (D82). It is pure: it imports the standard library (never a network
module), pydantic, listinglens.core, listinglens.domain, listinglens.issuer, four modules of the
route layer (events, forms, models and removals) and itself, reads no clock, randomness or
environment, and prints nothing. It reads no text: it never imports reader/ or ingestion/, and of
a Form 25 reading it reads only the accession, the effect and the box, never a quote or a class,
and of a 6-K notice reading (D84) only the company, the accession and the outcome;
the one exception is the searches' tie-break (D84, D87), which reads a search hit's document name
in flags/notice_search.py and flags/warning_search.py alone, matched on their exact path parts.
Its form, item and box literals, and the phrases of the 6-K notice search (D84) and of the
auditor-change and going-concern searches (D87), sit in flags/forms.py alone, matched on the exact
path parts, and
no other module of it holds one of the route layer's. Outside flags/ only the tool service and
the flags projection (D82) and the 6-K notice step (D84) import it, each matched on its exact path
parts with sibling self-tests."""

from __future__ import annotations

import ast
import sys
from pathlib import PurePosixPath

from tests.test_issuer_boundaries import _imported, _sources
from tests.test_memo_boundaries import find_clock_use
from tests.test_routes_boundaries import route_literals
from tests.test_server_boundaries import find_environment_reads
from tests.test_tools_boundaries import find_print_calls

ALLOWED = (
    "pydantic",
    "listinglens.core",
    "listinglens.domain",
    "listinglens.issuer",
    "listinglens.routes",
    "listinglens.flags",
)
ROUTE_MODULES = frozenset(
    {
        "listinglens.routes.events",
        "listinglens.routes.forms",
        "listinglens.routes.models",
        "listinglens.routes.removals",
    }
)
BANNED_STDLIB = ("socket", "urllib", "http", "ssl", "xml")
TEXT = frozenset(  # a reading's text, and since D83 the classes it could not read
    {
        "quote",
        "anchor_text",
        "classes",
        "unread",
        "document_name",
        "text_rules",
        "char_start",
        "char_end",
        "reading_rules",  # a 6-K notice reading's (D84), beside its quote and not_read
        "not_read",
    }
)
HELD = frozenset(
    {
        "3.01", "4.02", "1.03", "4.01", "2.04", "5.02", "NT 10-K", "NT 10-Q", "NT 20-F",
        "10-K/A", "10-Q/A", "20-F/A", "40-F/A", "10KSB/A", "10QSB/A", "UPLOAD", "CORRESP",
        "10-K", "10-K405", "10KSB", "20-F", "10-KT", "40-F", "6-K", "12d2-2(b)", "12d2-2(a)(1)",
        "12d2-2(a)(2)", "12d2-2(a)(3)", "12d2-2(a)(4)", "EX-99",
        # the 6-K notice search's phrases (D84)
        "minimum bid price", "Listing Qualifications", "Market Value of Publicly Held Shares",
        "Staff Determination", "delisting determination", "Hearings Panel",
        "continued listing requirement", "continued listing standard",
        "continued listing standards", "regained compliance", "Section 802.01B",
        "Section 802.01C", "Section 802.01E", "Section 1003", "Section 1007", "Section 1009",
        # the auditor-change and going-concern searches' phrases and the letter's type (D87)
        "accounting principles or practices", "reportable event", "reportable events",
        "change of auditor", "change of auditors", "change in auditor", "change in auditors",
        "change in certifying accountant", "certifying accountant",
        "change of independent registered public accounting firm",
        "change in independent registered public accounting firm",
        "new independent registered public accounting firm", "declined to stand",
        "decline to stand", "we agree with the statements", "EX-16", "substantial doubt",
        "going concern",
        # the auditor note's record facts (D87 commit 3)
        "F4", "K3", "Non-accelerated filer",
    }
)  # fmt: skip
PACKAGE = ("src", "listinglens", "flags")
FORMS_FILE = (*PACKAGE, "forms.py")
NAME_FILES = (  # the tie-breaks read a hit's document name (D84, D87)
    (*PACKAGE, "notice_search.py"),
    (*PACKAGE, "warning_search.py"),
)
IMPORTERS = (
    ("src", "listinglens", "tools", "service.py"),
    ("src", "listinglens", "tools", "project_flags.py"),
    ("src", "listinglens", "tools", "notices_step.py"),
    ("src", "listinglens", "tools", "warnings_step.py"),  # D87
)


def find_unapproved_imports(text: str) -> set[str]:
    def allowed(name: str) -> bool:
        if any(name == ok or name.startswith(f"{ok}.") for ok in ALLOWED):
            return True
        top = name.split(".")[0]
        return (
            not name.startswith("listinglens")
            and top in sys.stdlib_module_names
            and top not in BANNED_STDLIB
        )

    return {name for name in _imported(text) if not allowed(name)}


def route_modules(text: str) -> set[str]:
    """Every module of routes/ the source imports, a module named in a from-import included."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ImportFrom) and node.module == "listinglens.routes":
            found.update(f"listinglens.routes.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "listinglens.routes."
        ):
            found.add(node.module or "")
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith("listinglens.routes"))
    return found


def text_reads(text: str) -> set[str]:
    """Every attribute read in the source that is a part of a quote or a class."""
    return {
        node.attr
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Attribute) and node.attr in TEXT
    }


def held(text: str) -> set[str]:
    found = {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant)}
    return {value for value in found if isinstance(value, str) and value in HELD}


def may_read_names(rel: str) -> bool:
    return PurePosixPath(rel).parts in NAME_FILES


def may_hold_forms(rel: str) -> bool:
    return PurePosixPath(rel).parts == FORMS_FILE


def may_import_flags(rel: str) -> bool:
    return PurePosixPath(rel).parts in IMPORTERS


def imports_flags(text: str) -> bool:
    return any(
        n == "listinglens.flags" or n.startswith("listinglens.flags.") for n in _imported(text)
    )


def test_flags_imports_only_what_the_boundary_allows() -> None:
    files = _sources(*PACKAGE)
    assert {rel: find_unapproved_imports(t) for rel, t in files if find_unapproved_imports(t)} == {}
    assert find_unapproved_imports(
        "from listinglens.reader.form25 import read_form25\nimport socket\nimport httpx\n"
        "from listinglens.ingestion import endpoints\nfrom listinglens.tools import echo\n"
    ) == {
        "listinglens.reader.form25",
        "socket",
        "httpx",
        "listinglens.ingestion",
        "listinglens.tools",
    }
    assert find_unapproved_imports("from listinglens.issuer.models import X\nimport re\n") == set()


def test_flags_imports_four_route_modules_and_no_other() -> None:
    used = set().union(*(route_modules(text) for _, text in _sources(*PACKAGE)))
    assert used == ROUTE_MODULES
    sample = (
        "from listinglens.routes import events as ev, classify\n"
        "from listinglens.routes.result import ends\nimport listinglens.routes.spac\n"
    )
    assert route_modules(sample) - ROUTE_MODULES == {
        "listinglens.routes.classify",
        "listinglens.routes.result",
        "listinglens.routes.spac",
    }


def test_flags_reads_no_clock_no_randomness_no_environment_and_prints_nothing() -> None:
    files = _sources(*PACKAGE)
    assert {rel: find_clock_use(text) for rel, text in files if find_clock_use(text)} == {}
    assert {
        rel: find_environment_reads(text) for rel, text in files if find_environment_reads(text)
    } == {}
    assert {rel: find_print_calls(text) for rel, text in files if find_print_calls(text)} == {}


def test_flags_reads_no_text() -> None:
    reads = {rel: text_reads(t) for rel, t in _sources(*PACKAGE) if text_reads(t)}
    assert reads == {
        "src/listinglens/flags/notice_search.py": {"document_name"},
        "src/listinglens/flags/warning_search.py": {"document_name"},
    }
    assert all(may_read_names(rel) for rel in reads)
    for sibling in (
        "src/listinglens/flags/build.py",
        "src/listinglens/flags/notice_search2.py",
        "src/listinglens/flags/warning_search2.py",
        "src/listinglens/flags/sub/warning_search.py",
        "src/listinglens/flag/notice_search.py",
        "src/listinglens/flags/sub/notice_search.py",
    ):
        assert not may_read_names(sibling), sibling
    sample = "x = reading.classes[0].quote.anchor_text\ny = reading.provision.provision\n"
    assert text_reads(sample) == {"classes", "quote", "anchor_text"}
    assert text_reads("z = reading.unread\n") == {"unread"}
    notice = "a = n.reading_rules\nb = n.not_read\nc = (n.cik, n.accession_no, n.outcome)\n"
    assert text_reads(notice) == {"reading_rules", "not_read"}


def test_the_literals_sit_only_in_flags_forms() -> None:
    files = _sources(*PACKAGE)
    found = {rel: held(text) | route_literals(text) for rel, text in files}
    assert {rel: lits for rel, lits in found.items() if lits and not may_hold_forms(rel)} == {}
    assert held(dict(files)["src/listinglens/flags/forms.py"]) == HELD
    assert may_hold_forms("src/listinglens/flags/forms.py")
    for sibling in (
        "src/listinglens/flags/items.py",
        "src/listinglens/flags/forms_extra.py",
        "src/listinglens/flag/forms.py",
        "src/listinglens/flags/sub/forms.py",
        "src/listinglens/routes/forms.py",
    ):
        assert not may_hold_forms(sibling), sibling


def test_only_the_tool_service_the_flags_projection_and_the_two_steps_import_it() -> None:
    outside = [
        (rel, text) for rel, text in _sources("src") if not rel.startswith("src/listinglens/flags/")
    ]
    importers = {rel for rel, text in outside if imports_flags(text)}
    assert importers == {
        "src/listinglens/tools/service.py",
        "src/listinglens/tools/project_flags.py",
        "src/listinglens/tools/notices_step.py",
        "src/listinglens/tools/warnings_step.py",
    }
    assert all(may_import_flags(rel) for rel in importers)
    for sibling in (
        "src/listinglens/tools/project_flags2.py",
        "src/listinglens/tools/models_flags.py",
        "src/listinglens/tools/notices_step2.py",
        "src/listinglens/tools/project_notices.py",
        "src/listinglens/tools/sub/notices_step.py",
        "src/listinglens/tools/warnings_step2.py",
        "src/listinglens/tools/sub/warnings_step.py",
        "src/listinglens/tools/project_warnings.py",
        "src/listinglens/tools/models_warnings.py",
        "src/listinglens/tools/project_route.py",
        "src/listinglens/memo/service.py",
        "src/listinglens/tools/sub/service.py",
    ):
        assert not may_import_flags(sibling), sibling
    assert imports_flags("from listinglens.flags.build import red_flags\n")
    assert imports_flags("import listinglens.flags\n")
    assert not imports_flags("from listinglens.flagsx import x\nimport listinglens.flag\n")
